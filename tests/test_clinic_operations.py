import copy
import itertools
import json
from pathlib import Path
import random
import unittest

from drugtreasury.clinic_operations import plan_clinic_operations


def request():
    readiness = {k: {'status': 'ready', 'known_at': '2026-11-05T07:00:00-05:00',
                     'source_reference': 'fictional-readiness'}
                 for k in ('clinical_release', 'drug_availability', 'authorization', 'coverage')}
    return {'clinic_id': 'fictional-clinic', 'decision_at': '2026-11-05T08:00:00-05:00',
            'planning_start': '2026-11-05T09:00:00-05:00', 'slot_minutes': 15,
            'slot_count': 4, 'staff_capacity_units': [2, 2, 2, 2],
            'capacity_source_reference': 'fictional-capacity-start-workload-bottleneck',
            'priority_policy_reference': 'fictional-operational-priority-only',
            'chairs': [{'chair_id': c, 'available_slots': [0, 1, 2, 3],
                        'source_reference': 'fictional-chair'} for c in ('A', 'B')],
            'appointments': [{'appointment_id': a, 'earliest_start_slot': 0,
                              'latest_start_slot': 2, 'duration_slots': 2,
                              'allowed_chair_ids': ['A', 'B'], 'staff_load_units': [2, 1],
                              'operational_priority_weight': 1, 'source_reference': 'fictional-order',
                              'readiness': copy.deepcopy(readiness)} for a in ('one', 'two')]}


def oracle(p):
    """Independent Cartesian-product enumerator, with no planner search helpers."""
    choices = []
    for a in p['appointments']:
        choices.append([None] + [(s, c) for s in range(a['earliest_start_slot'], a['latest_start_slot']+1)
                                for c in a['allowed_chair_ids']])
    best = (0, 0, 0)
    available = {c['chair_id']: c['available_slots'] for c in p['chairs']}
    for combination in itertools.product(*choices):
        seats, staff, count, weight, delay, valid = set(), [0]*p['slot_count'], 0, 0, 0, True
        for a, choice in zip(p['appointments'], combination):
            if choice is None:
                continue
            s, chair = choice
            for offset, load in enumerate(a['staff_load_units']):
                t = s + offset
                if t not in available[chair] or (chair, t) in seats:
                    valid = False
                    break
                seats.add((chair, t))
                staff[t] += load
                if staff[t] > p['staff_capacity_units'][t]:
                    valid = False
            count += 1
            weight += a['operational_priority_weight']
            delay += s - a['earliest_start_slot']
        if valid:
            best = max(best, (count, weight, -delay))
    return best


class ClinicOperationsTests(unittest.TestCase):
    def test_congestion_and_per_slot_invariants(self):
        p = request()
        result = plan_clinic_operations(p)
        self.assertTrue(result['optimal'])
        self.assertEqual(2, len(result['assignments']))
        self.assertEqual([0, 2], sorted(a['start_slot'] for a in result['assignments']))
        self.assertTrue(result['review_only'])
        self.assertFalse(result['operational_approval'])
        for row in result['per_slot_utilization']:
            self.assertLessEqual(row['staff_used_units'], row['staff_capacity_units'])
            self.assertLessEqual(row['occupied_chairs'], row['available_chairs'])
        self.assertEqual(2, result['idle_capacity']['staff_unit_slots'])
        self.assertEqual(4, result['idle_capacity']['chair_slots'])

    def test_oracle_small_cases(self):
        rng = random.Random(112)
        for _ in range(50):
            p = request()
            p['appointments'].append(copy.deepcopy(p['appointments'][0]))
            p['appointments'][2]['appointment_id'] = 'three'
            p['staff_capacity_units'] = [rng.randrange(4) for _ in range(4)]
            for a in p['appointments']:
                a['earliest_start_slot'] = rng.randrange(3)
                a['latest_start_slot'] = rng.randrange(a['earliest_start_slot'], 3)
                a['allowed_chair_ids'] = rng.choice([['A'], ['B'], ['A', 'B']])
                a['operational_priority_weight'] = rng.randrange(5)
                a['staff_load_units'] = [rng.randrange(3), rng.randrange(3)]
            for c in p['chairs']:
                c['available_slots'] = [i for i in range(4) if rng.randrange(4)]
            result = plan_clinic_operations(p)
            o = result['objective']
            self.assertTrue(result['optimal'])
            self.assertEqual(oracle(p), (o['completed_ready_appointments'], o['operational_priority_weight'], -o['delay_slots']))

    def test_readiness(self):
        for key in request()['appointments'][0]['readiness']:
            for status in ('pending', 'blocked', 'not_required'):
                p = request()
                p['appointments'][0]['readiness'][key]['status'] = status
                result = plan_clinic_operations(p)
                excluded = status != 'not_required' or key == 'clinical_release'
                self.assertEqual(int(excluded), len(result['excluded']))
                if excluded:
                    self.assertNotIn('one', [a['appointment_id'] for a in result['assignments']])

    def test_chair_type_and_bounds(self):
        p = request()
        p['appointments'] = p['appointments'][:1]
        p['appointments'][0].update(earliest_start_slot=1, latest_start_slot=2, allowed_chair_ids=['B'])
        p['chairs'][1]['available_slots'] = [2, 3]
        a = plan_clinic_operations(p)['assignments'][0]
        self.assertEqual(('B', 2, 4), (a['chair_id'], a['start_slot'], a['end_slot_exclusive']))
        self.assertEqual('2026-11-05T10:00:00-05:00', a['end_at'])
        p['chairs'][1]['available_slots'] = [0, 1]
        self.assertEqual('no_available_chair_window', plan_clinic_operations(p)['unscheduled'][0]['reason'])

    def test_limit_retains_feasible_plan(self):
        p = request()
        p['max_nodes'] = 2
        result = plan_clinic_operations(p)
        self.assertFalse(result['optimal'])
        self.assertEqual('search_limit_reached', result['status'])
        self.assertEqual(2, result['nodes_visited'])
        self.assertEqual(1, len(result['assignments']))
        p['max_nodes'] = 1
        self.assertEqual([], plan_clinic_operations(p)['assignments'])

    def test_deterministic_order_and_no_mutation(self):
        p = request()
        original = copy.deepcopy(p)
        first = plan_clinic_operations(p)
        self.assertEqual(original, p)
        p['appointments'].reverse()
        p['chairs'].reverse()
        for c in p['chairs']:
            c['available_slots'].reverse()
        for a in p['appointments']:
            a['allowed_chair_ids'].reverse()
        self.assertEqual(first, plan_clinic_operations(p))

    def test_invalid_inputs(self):
        mutations = [lambda p: p.update(slot_minutes=True), lambda p: p.update(slot_count=97),
                     lambda p: p.update(max_nodes=250001), lambda p: p.update(chairs=[]),
                     lambda p: p.update(staff_capacity_units=[1]), lambda p: p.update(extra='x'),
                     lambda p: p.update(planning_start='2026-11-05T07:00:00-05:00'),
                     lambda p: p.update(decision_at='2026-11-05T08:00:00'),
                     lambda p: p['chairs'][0].update(available_slots=[0, 0]),
                     lambda p: p['chairs'][0].update(available_slots=[False]),
                     lambda p: p['chairs'][1].update(chair_id='A'),
                     lambda p: p['appointments'][1].update(appointment_id='one'),
                     lambda p: p['appointments'][0].update(allowed_chair_ids=['A', 'A']),
                     lambda p: p['appointments'][0].update(allowed_chair_ids=['unknown']),
                     lambda p: p['appointments'][0].update(staff_load_units=[1, True]),
                     lambda p: p['appointments'][0].update(operational_priority_weight=-1),
                     lambda p: p['appointments'][0].update(source_reference=' '),
                     lambda p: p['appointments'][0].update(latest_start_slot=3),
                     lambda p: p['appointments'][0]['readiness']['coverage'].update(known_at='2026-11-05T09:00:00-05:00'),
                     lambda p: p['appointments'][0]['readiness']['coverage'].update(status='assumed'),
                     lambda p: p['appointments'][0]['readiness'].pop('coverage')]
        for mutation in mutations:
            p = request()
            mutation(p)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                plan_clinic_operations(p)

    def test_fixture(self):
        p = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/clinic_operations.json').read_text())
        self.assertEqual(2, plan_clinic_operations(p)['objective']['completed_ready_appointments'])

    def test_global_bound_certifies_full_zero_delay_plan_with_small_budget(self):
        p=request();p['max_nodes']=13;p['staff_capacity_units']=[12]*4
        p['chairs']=[dict(chair_id=str(i),available_slots=list(range(4)),source_reference='fictional') for i in range(8)]
        base=p['appointments'][0];p['appointments']=[]
        for i in range(12):
            a=copy.deepcopy(base)
            a.update(appointment_id=f'{i:02}',earliest_start_slot=0 if i<8 else 1,
                latest_start_slot=3,duration_slots=1,staff_load_units=[1],
                allowed_chair_ids=[str(j) for j in range(8)])
            p['appointments'].append(a)
        result=plan_clinic_operations(p)
        self.assertTrue(result['optimal'])
        self.assertEqual(result['nodes_visited'],13)
        self.assertEqual(result['objective'],dict(completed_ready_appointments=12,
            operational_priority_weight=12,delay_slots=0))

    def test_chair_symmetry_preserves_future_restrictions(self):
        p=request();p['staff_capacity_units']=[4]*4
        for a in p['appointments']:a['latest_start_slot']=0
        p['appointments'][1]['allowed_chair_ids']=['A']
        result=plan_clinic_operations(p)
        self.assertEqual(result['objective']['completed_ready_appointments'],2)
        self.assertEqual({a['appointment_id']:a['chair_id'] for a in result['assignments']},
                         {'one':'B','two':'A'})
        self.assertEqual(oracle(p),(2,2,0))


if __name__ == '__main__':
    unittest.main()
