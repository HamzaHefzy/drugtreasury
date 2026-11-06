"""Review-only, source-backed same-day capacity planning; no clinical decisions."""
from datetime import datetime, timedelta
import hashlib
import json

VERSION = 'clinic-capacity-exact-1.1'


def _keys(value, required, optional=()):
    if not isinstance(value, dict) or set(value) - set(required) - set(optional) or set(required) - set(value):
        raise ValueError('Invalid object fields')


def _integer(value, minimum, maximum):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError('Invalid integer')
    return value


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 240:
        raise ValueError('Expected nonempty text')
    return value


def _time(value):
    _text(value)
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError('Invalid timestamp') from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError('Timestamp must be timezone aware')
    return result


def _array(value, minimum, maximum):
    if not isinstance(value, list) or not minimum <= len(value) <= maximum:
        raise ValueError('Invalid array')
    return value


def plan_clinic_operations(payload):
    """Return a feasible review proposal, with honest bounded-search status.

    Staff capacity/load units and priority are clinic-defined, source-backed
    assumptions, not clinical staffing ratios. No schedule is written or approved.
    """
    fields = ('clinic_id', 'decision_at', 'planning_start', 'slot_minutes',
              'slot_count', 'staff_capacity_units', 'capacity_source_reference',
              'priority_policy_reference', 'chairs', 'appointments')
    _keys(payload, fields, ('max_nodes',))
    clinic = _text(payload['clinic_id'])
    decision, start = _time(payload['decision_at']), _time(payload['planning_start'])
    if start < decision:
        raise ValueError('Planning precedes decision')
    minutes = _integer(payload['slot_minutes'], 5, 60)
    slots = _integer(payload['slot_count'], 1, 96)
    max_nodes = _integer(payload.get('max_nodes', 50000), 1, 250000)
    capacity = _array(payload['staff_capacity_units'], slots, slots)
    for unit in capacity:
        _integer(unit, 0, 10**9)
    _text(payload['capacity_source_reference'])
    _text(payload['priority_policy_reference'])
    try:
        times = [(start + timedelta(minutes=i * minutes)).isoformat() for i in range(slots + 1)]
    except OverflowError as exc:
        raise ValueError('Planning horizon exceeds supported dates') from exc
    if (start + timedelta(minutes=slots * minutes)).date() != start.date():
        # An end exactly at midnight is a valid same-day planning boundary.
        end = start + timedelta(minutes=slots * minutes)
        if end.time().isoformat() != '00:00:00' or end.date() != (start + timedelta(days=1)).date():
            raise ValueError('Planning horizon must cover one clinic day')
    chairs = {}
    normalized_chairs = []
    for chair in _array(payload['chairs'], 1, 8):
        _keys(chair, ('chair_id', 'available_slots', 'source_reference'))
        cid = _text(chair['chair_id'])
        if cid in chairs:
            raise ValueError('Duplicate chair ID')
        _text(chair['source_reference'])
        available = _array(chair['available_slots'], 0, slots)
        for slot in available:
            _integer(slot, 0, slots - 1)
        if len(set(available)) != len(available):
            raise ValueError('Duplicate available slot')
        chairs[cid] = set(available)
        normalized_chairs.append(dict(chair, available_slots=sorted(available)))
    ready, excluded, normalized_apps, ids = [], [], [], set()
    for app in _array(payload['appointments'], 0, 12):
        _keys(app, ('appointment_id', 'earliest_start_slot', 'latest_start_slot',
                    'duration_slots', 'allowed_chair_ids', 'staff_load_units',
                    'operational_priority_weight', 'source_reference', 'readiness'))
        aid = _text(app['appointment_id'])
        if aid in ids:
            raise ValueError('Duplicate appointment ID')
        ids.add(aid)
        _text(app['source_reference'])
        early = _integer(app['earliest_start_slot'], 0, slots - 1)
        late = _integer(app['latest_start_slot'], early, slots - 1)
        duration = _integer(app['duration_slots'], 1, slots)
        if late + duration > slots:
            raise ValueError('Appointment window extends beyond horizon')
        allowed = _array(app['allowed_chair_ids'], 1, len(chairs))
        for cid in allowed:
            _text(cid)
            if cid not in chairs:
                raise ValueError('Unknown chair')
        if len(set(allowed)) != len(allowed):
            raise ValueError('Duplicate allowed chair')
        loads = _array(app['staff_load_units'], duration, duration)
        for load in loads:
            _integer(load, 0, 10**9)
        _integer(app['operational_priority_weight'], 0, 10**9)
        prereqs = ('clinical_release', 'drug_availability', 'authorization', 'coverage')
        _keys(app['readiness'], prereqs)
        reasons = []
        for key in prereqs:
            entry = app['readiness'][key]
            _keys(entry, ('status', 'known_at', 'source_reference'))
            _text(entry['source_reference'])
            if _time(entry['known_at']) > decision:
                raise ValueError('Readiness evidence is future known')
            status = entry['status']
            if status not in ('ready', 'not_required', 'pending', 'blocked'):
                raise ValueError('Invalid readiness status')
            if status not in ('ready', 'not_required') or (key == 'clinical_release' and status != 'ready'):
                reasons.append(key + ':' + status)
        normalized = dict(app, allowed_chair_ids=sorted(allowed))
        normalized_apps.append(normalized)
        if reasons:
            excluded.append({'appointment_id': aid, 'reasons': reasons})
        else:
            ready.append(normalized)
    ready.sort(key=lambda a: a['appointment_id'])
    normalized = dict(payload, max_nodes=max_nodes,
                      chairs=sorted(normalized_chairs, key=lambda a: a['chair_id']),
                      appointments=sorted(normalized_apps, key=lambda a: a['appointment_id']))
    input_hash = hashlib.sha256(json.dumps(normalized, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
    occupied = {cid: set() for cid in chairs}
    used = [0] * slots
    best, best_score = [], (0, 0, 0)
    nodes, limited = 0, False
    # Candidate ordering and appointment ordering are independent of source row order.
    options = []
    for app in ready:
        options.append([(s, cid) for s in range(app['earliest_start_slot'], app['latest_start_slot'] + 1)
                        for cid in sorted(app['allowed_chair_ids'])
                        if all(t in chairs[cid] for t in range(s, s + app['duration_slots']))])
    remaining_weight = [0] * (len(ready) + 1)
    for i in range(len(ready)-1, -1, -1):
        remaining_weight[i] = remaining_weight[i+1] + ready[i]['operational_priority_weight']
    chair_availability = {cid: frozenset(values) for cid, values in chairs.items()}

    def search(index, selected, weight, delay):
        nonlocal nodes, limited, best, best_score
        # An optimistic lexicographic bound: every remaining appointment fits,
        # receives its nonnegative weight and incurs zero additional delay.
        # Check before charging the node budget: a proven dominated branch does
        # not make the solution incomplete merely because the budget is full.
        upper = (len(selected) + len(ready) - index,
                 weight + remaining_weight[index], -delay)
        if upper <= best_score:
            return
        if nodes >= max_nodes:
            limited = True
            return
        nodes += 1
        score = (len(selected), weight, -delay)
        if score > best_score:
            best, best_score = list(selected), score
        if index == len(ready) or len(selected) + len(ready) - index < best_score[0]:
            return
        app = ready[index]
        duration = app['duration_slots']
        equivalent = set()
        for s, cid in options[index]:
            interval = range(s, s + duration)
            if any(t in occupied[cid] or used[t] + app['staff_load_units'][t-s] > capacity[t] for t in interval):
                continue
            # Chairs are interchangeable only when availability, current use,
            # and eligibility for EVERY remaining appointment are identical.
            # Retaining future eligibility prevents losing an A-only case by
            # assigning this flexible appointment to chair A instead of B.
            signature = (s, chair_availability[cid], frozenset(occupied[cid]),
                         tuple(cid in future['allowed_chair_ids'] for future in ready[index+1:]))
            if signature in equivalent:
                continue
            equivalent.add(signature)
            for t in interval:
                occupied[cid].add(t)
                used[t] += app['staff_load_units'][t-s]
            selected.append((index, s, cid))
            search(index + 1, selected, weight + app['operational_priority_weight'], delay + s - app['earliest_start_slot'])
            selected.pop()
            for t in interval:
                occupied[cid].remove(t)
                used[t] -= app['staff_load_units'][t-s]
            if limited:
                return
        search(index + 1, selected, weight, delay)

    search(0, [], 0, 0)
    assignments, scheduled = [], set()
    used = [0] * slots
    occupied = {cid: set() for cid in chairs}
    for index, s, cid in best:
        app = ready[index]
        aid, end = app['appointment_id'], s + app['duration_slots']
        scheduled.add(aid)
        assignments.append({'appointment_id': aid, 'chair_id': cid, 'start_slot': s,
                            'end_slot_exclusive': end, 'start_at': times[s], 'end_at': times[end]})
        for t in range(s, end):
            used[t] += app['staff_load_units'][t-s]
            occupied[cid].add(t)
    utilization = [{'slot': t, 'start_at': times[t], 'staff_used_units': used[t],
                    'staff_capacity_units': capacity[t], 'available_chairs': sum(t in x for x in chairs.values()),
                    'occupied_chairs': sum(t in x for x in occupied.values())} for t in range(slots)]
    sources = {payload['capacity_source_reference'], payload['priority_policy_reference']}
    sources.update(c['source_reference'] for c in normalized_chairs)
    for app in normalized_apps:
        sources.add(app['source_reference'])
        sources.update(e['source_reference'] for e in app['readiness'].values())
    return {'model_version': VERSION, 'clinic_id': clinic,
            'decision_at': decision.isoformat(), 'planning_start': start.isoformat(),
            'slot_minutes': minutes, 'slot_count': slots, 'review_only': True, 'operational_approval': False,
            'optimal': not limited, 'status': 'search_limit_reached' if limited else 'optimal',
            'nodes_visited': nodes, 'max_nodes': max_nodes, 'input_sha256': input_hash,
            'source_references': sorted(sources),
            'assumptions': 'Clinic-defined staff/load units and priority; not clinical staffing ratios or approval.',
            'objective': {'completed_ready_appointments': best_score[0], 'operational_priority_weight': best_score[1],
                          'delay_slots': -best_score[2]},
            'assignments': assignments,
            'excluded': sorted(excluded, key=lambda x: x['appointment_id']),
            'unscheduled': [{'appointment_id': a['appointment_id'], 'reason':
                             'not_selected_in_bounded_search' if limited else
                             ('no_available_chair_window' if not options[i] else 'capacity_or_objective_constraint')}
                            for i, a in enumerate(ready) if a['appointment_id'] not in scheduled],
            'per_slot_utilization': utilization,
            'idle_capacity': {'staff_unit_slots': sum(capacity) - sum(used),
                              'chair_slots': sum(len(v) for v in chairs.values()) - sum(len(v) for v in occupied.values())}}
