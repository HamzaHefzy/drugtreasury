"""Portable per-cycle pilot evidence scorecard. No external verification is performed."""
from datetime import datetime
from decimal import Decimal, InvalidOperation, localcontext, ROUND_HALF_UP, Context
import hashlib
import re
import json
import sys


def _money(value):
    if not isinstance(value, str) or not re.fullmatch(r'-?[0-9]{1,13}(?:\.[0-9]{1,6})?', value):
        raise ValueError('Expected bounded decimal string, at most 13 integer and 6 fractional digits')
    result = Decimal(value)
    if abs(result) > Decimal('1000000000000'):
        raise ValueError('Decimal exceeds supported bound')
    return result


def _amount(value):
    return _nonnegative(value).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def _nonnegative(value):
    value = _money(value)
    if value < 0:
        raise ValueError('Costs, minutes, spend and thresholds must be nonnegative')
    return value


def _time(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('Timestamps must include timezone')
    return result


def _score_pilot(request):
    """Return JSON-compatible deterministic report; invalid accounting inputs raise ValueError."""
    cycle_start, cycle_end = _time(request['cycle_started_at']), _time(request['cycle_ended_at'])
    if cycle_end < cycle_start:
        raise ValueError('Cycle end precedes cycle start')
    acceptance = request['acceptance']
    agreed = _time(acceptance['agreed_at']) < _time(request['cycle_started_at'])
    minimum_net = _amount(acceptance['minimum_net_value'])
    minimum_coverage = _nonnegative(acceptance['minimum_execution_coverage'])
    if minimum_coverage > 1:
        raise ValueError('Coverage threshold must be between zero and one')
    count_value = _money(acceptance['minimum_evidenced_executions'])
    minimum_count = int(count_value)
    if count_value != minimum_count or minimum_count < 1:
        raise ValueError('At least one evidenced execution is required')
    costs = request['program_costs']
    staff = sum((_nonnegative(row['minutes']) * _nonnegative(row['loaded_hourly_rate']) / 60
                 for row in costs['staff']), Decimal(0)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    minutes = sum((_nonnegative(row['minutes']) for row in costs['staff']), Decimal(0))
    burden = staff + _amount(costs['incremental_fees']) + _amount(costs['setup_allocation'])
    events = request.get('purchases', [])
    # Duplicates invalidate every occurrence, avoiding order-dependent selection.
    ids = [row['event_id'] for row in events]
    duplicate_ids = {key for key in ids if ids.count(key) > 1}
    references = [row.get('purchase_reference') for row in events]
    duplicate_references = {key for key in references if key and references.count(key) > 1}
    def purchase_credits(row):
        return set(row.get('purchase_credit_ids', [])) | {rebate['reference']
            for side in ('counterfactual', 'actual')
            for rebate in row.get(side, {}).get('rebates', [])
            if rebate.get('unconditional') is True and rebate.get('reference')}
    claimed = [credit for row in events for credit in purchase_credits(row)]
    duplicate_purchase_credits = {key for key in claimed if claimed.count(key) > 1}
    evidence, missing = [], []
    difference = Decimal(0)
    comparable_spend = Decimal(0)
    synthetic = bool(request.get('synthetic', False)) or any(row.get('synthetic', False) for row in request.get('estimated_opportunities', []))
    for row in events:
        reasons = []
        synthetic = synthetic or bool(row.get('synthetic', False))
        if not row['event_id'] or row['event_id'] in duplicate_ids:
            reasons.append('duplicate_or_empty_event_id')
        if row.get('purchase_reference') in duplicate_references:
            reasons.append('duplicate_purchase_reference')
        if any(c in duplicate_purchase_credits for c in purchase_credits(row)):
            reasons.append('duplicate_purchase_credit')
        if row.get('status') != 'executed' or not row.get('purchase_reference'):
            reasons.append('missing_executed_purchase_reference')
        before, actual = row.get('counterfactual', {}), row.get('actual', {})
        rebate_refs = [rebate['reference'] for side in (before, actual)
                       for rebate in side.get('rebates', []) if rebate.get('reference')]
        if len(rebate_refs) != len(set(rebate_refs)):
            reasons.append('duplicate_rebate_reference')
        if actual.get('eligible') is not True or not actual.get('eligibility_source'):
            reasons.append('missing_purchase_eligibility_evidence')
        if not actual.get('eligibility_effective_at') or not actual.get('eligibility_expires_at'):
            reasons.append('missing_eligibility_timing')
        elif row.get('executed_at') and not (_time(actual['eligibility_effective_at']) <= _time(row['executed_at']) <= _time(actual['eligibility_expires_at'])):
            reasons.append('purchase_outside_eligibility_window')
        if row.get('executed_at') and not (cycle_start <= _time(row['executed_at']) <= cycle_end):
            reasons.append('purchase_outside_cycle')
        if not row.get('executed_at') or not row.get('advice_at'):
            reasons.append('missing_execution_timing')
        elif not cycle_start <= _time(row['advice_at']) <= cycle_end:
            reasons.append('advice_outside_cycle')
        elif _time(row['executed_at']) < _time(row['advice_at']):
            reasons.append('execution_before_advice')
        if not before.get('source') or not before.get('recorded_at') or not row.get('advice_at'):
            reasons.append('missing_before_advice_counterfactual')
        elif _time(before['recorded_at']) >= _time(row['advice_at']):
            reasons.append('counterfactual_not_before_advice')
        if not all(before.get(k) and before.get(k) == actual.get(k) for k in ('ndc', 'package', 'quantity', 'units_per_package', 'uom', 'currency')):
            reasons.append('not_same_ndc_package_quantity')
        for side in (before, actual):
            if not isinstance(side.get('ndc'), str) or not re.fullmatch(r'[0-9]{11}', side['ndc']):
                reasons.append('invalid_normalized_ndc')
            if side.get('currency') != 'USD':
                reasons.append('unsupported_currency')
            for field in ('quantity', 'units_per_package'):
                if field not in side:
                    reasons.append('missing_' + field)
                    continue
                number = _money(side[field])
                if number <= 0 or (field == 'quantity' and number != number.to_integral_value()):
                    reasons.append('invalid_' + field)
        if not all(x.get('all_in_complete') is True and 'all_in_cost' in x for x in (before, actual)):
            reasons.append('missing_comparable_all_in_cost')
        if reasons:
            missing.append({'event_id': row['event_id'], 'reasons': reasons})
            continue
        # Enter gross costs before rebates; only documented, unconditional rebates reduce them.
        totals = []
        for side in (before, actual):
            total = _amount(side['all_in_cost'])
            for rebate in side.get('rebates', []):
                amount = _amount(rebate['amount'])
                if rebate.get('unconditional') is True and rebate.get('reference'):
                    total -= amount
            if total < 0:
                raise ValueError('Rebates exceed gross all-in cost')
            totals.append(total)
        delta = totals[0] - totals[1]
        difference += delta
        comparable_spend += totals[0]
        evidence.append({'event_id': row['event_id'], 'cost_difference': delta})
    credits = request.get('recovered_credits', [])
    credit_ids = [row['credit_id'] for row in credits]
    credit_references = [row.get('reference') for row in credits]
    recovered = Decimal(0)
    credit_issues = []
    for row in credits:
        synthetic = synthetic or bool(row.get('synthetic', False))
        key = row['credit_id']
        if (not key or credit_ids.count(key) > 1 or key in claimed
                or (row.get('reference') and credit_references.count(row['reference']) > 1)
                or row.get('reference') in claimed):
            credit_issues.append({'credit_id': key, 'reason': 'duplicate_or_already_in_purchase'})
        elif (row.get('status') != 'posted' or not row.get('reference')
              or not row.get('purchase_reference') or not row.get('purchase_at') or not row.get('posted_at')):
            credit_issues.append({'credit_id': key, 'reason': 'missing_posted_credit_evidence'})
        elif not (cycle_start <= _time(row['posted_at']) <= cycle_end) or _time(row['purchase_at']) > _time(row['posted_at']):
            credit_issues.append({'credit_id': key, 'reason': 'credit_outside_cycle_or_before_purchase'})
        else:
            recovered += _amount(row['amount'])
    coverage = Decimal(len(evidence)) / len(events) if events else Decimal(0)
    net = difference + recovered - burden
    changed_spend = _amount(request['changed_spend'])
    rate = difference / comparable_spend if comparable_spend else None
    break_even_spend = max(Decimal(0), burden - recovered) / rate if rate and rate > 0 else None
    passes = (net >= minimum_net and coverage >= minimum_coverage and len(evidence) >= minimum_count)
    if net < 0:
        decision = 'negative_pilot'
    elif not agreed or synthetic or missing or credit_issues or not passes:
        decision = 'needs_evidence'
    else:
        decision = 'continue'
    result = dict(
        input_sha256=hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False).encode()).hexdigest(),
        cycle_id=request['cycle_id'], evidence_status='entered evidence; not externally verified',
        synthetic=synthetic, market_validation=False, decision=decision,
        acceptance_pre_agreed=agreed, acceptance_thresholds=acceptance,
        estimated_opportunities=[{'event_id': row['event_id'], 'estimated_value': _money(row['estimated_value'])}
                                 for row in request.get('estimated_opportunities', [])],
        evidenced_executions=evidence, missing_purchase_evidence=missing,
        credit_issues=credit_issues, execution_coverage=coverage,
        evidenced_executed_cost_difference=difference, entered_recovered_credits=recovered,
        recorded_staff_minutes=minutes, staff_cost=staff, total_incremental_burden=burden,
        net_value=net, changed_spend=changed_spend,
        net_value_per_changed_spend=net / changed_spend if changed_spend else None,
        break_even_changed_spend=break_even_spend,
        break_even_assumption='Same evidenced purchase cost-difference rate and fixed cycle burden/credits; not a forecast.',
        cash_released=_amount(request.get('cash_released', '0')),
        cash_released_treatment='Working capital release excluded from net value and profit.',
        profit_treatment='Net cost value only; does not establish accounting profit or causal attribution.')
    monetary = {'estimated_value', 'cost_difference', 'evidenced_executed_cost_difference',
                'entered_recovered_credits', 'staff_cost', 'total_incremental_burden',
                'net_value', 'changed_spend', 'break_even_changed_spend', 'cash_released'}
    def serialize(value, key=None):
        if isinstance(value, Decimal):
            if key in monetary:
                value = value.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
            return format(value, 'f')
        if isinstance(value, dict):
            return {k: serialize(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [serialize(v) for v in value]
        return value
    return serialize(result)


def score_pilot(request):
    """Evaluate with private decimal context, independent of caller precision/rounding."""
    with localcontext(Context(prec=60, rounding=ROUND_HALF_UP)) as context:
        context.prec = 60
        context.rounding = ROUND_HALF_UP
        return _score_pilot(request)


if __name__ == '__main__':
    print(json.dumps(score_pilot(json.load(sys.stdin)), indent=2))
