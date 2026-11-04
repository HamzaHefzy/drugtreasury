"""Portable contract-allowed exception queue; no EDI decoding or collection claims."""
from collections import Counter
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext
import hashlib
import json
import re

VERSION = 'contract-underpayment-review-1'
CONTEXT = ('payer_id', 'plan_id', 'network_id', 'site_id', 'service_code', 'billing_unit', 'units', 'currency')
MAX_LINES = 1000
CONTRACT_FIELDS = set(CONTEXT) | {'modifiers', 'source', 'source_sha256', 'known_on', 'effective_from', 'effective_through', 'expected_allowed', 'terms_complete', 'rate_basis'}
ACTUAL_FIELDS = set(CONTEXT) | {'claim_id', 'line_id', 'source_line_reference', 'modifiers', 'source', 'source_sha256', 'version', 'service_date', 'adjudicated_on', 'known_on', 'status', 'denied', 'reversal', 'recoupment', 'coordination_complete', 'payer_role', 'allowed_amount', 'payer_paid', 'patient_responsibility', 'cas'}
LINE_FIELDS = set(CONTEXT) | {'modifiers', 'claim_id', 'line_id', 'service_date', 'contract', 'adjudication', 'subsequent_adjustments', 'filing_deadline'}


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)


def _hash(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _text(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip() or len(value) > 500:
        raise ValueError('Expected nonempty text up to 500 characters without surrounding whitespace')
    return value


def _day(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError('Expected ISO date YYYY-MM-DD')
    return date.fromisoformat(value)


def _number(value, money=True):
    places = 2 if money else 6
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,' + str(places) + r'})?', value):
        raise ValueError('Expected bounded nonnegative decimal string; money at most two decimals, units six')
    return Decimal(value)


def _source(obj):
    _text(obj.get('source'))
    if not isinstance(obj.get('source_sha256'), str) or not re.fullmatch('[0-9a-f]{64}', obj['source_sha256']):
        raise ValueError('Expected caller-supplied lowercase source SHA-256')


def review_underpayments(request):
    """Review entered line evidence under private Decimal context, with no external I/O."""
    with localcontext(Context(prec=60, rounding=ROUND_HALF_UP)):
        return _review(request)


def _review(request):
    if not isinstance(request, dict) or set(request) != {'as_of', 'evidence_type', 'lines'}:
        raise ValueError('Expected exactly as_of, evidence_type and lines')
    as_of = _day(request['as_of'])
    if request['evidence_type'] not in ('synthetic', 'clinic_entered'):
        raise ValueError('evidence_type must be synthetic or clinic_entered')
    lines = request['lines']
    if not isinstance(lines, list) or len(lines) > MAX_LINES or not all(isinstance(x, dict) for x in lines):
        raise ValueError('Expected at most 1000 line objects')
    digest = _hash(request)
    identities = Counter((str(x.get('claim_id')), str(x.get('line_id'))) for x in lines)
    # Source memo aliases cannot credit two line entries, even with different adjustment IDs.
    adjudication_hash_pointers = Counter((str(x.get('adjudication', {}).get('source_sha256')), str(x.get('adjudication', {}).get('source_line_reference'))) for x in lines if isinstance(x.get('adjudication'), dict))
    adjudication_source_pointers = Counter((str(x.get('adjudication', {}).get('source')), str(x.get('adjudication', {}).get('source_line_reference'))) for x in lines if isinstance(x.get('adjudication'), dict))
    adjustment_ids, adjustment_sources = [], []
    for line in lines:
        rows = line.get('subsequent_adjustments', [])
        if isinstance(rows, list) and len(rows) <= 100:
            for row in rows:
                if isinstance(row, dict):
                    adjustment_ids.append(str(row.get('adjustment_id')))
                    adjustment_sources.append(str(row.get('source')))
    adjustment_ids, adjustment_sources = Counter(adjustment_ids), Counter(adjustment_sources)
    results, total = [], Decimal(0)
    cash, comparable = Decimal(0), 0
    for line in lines:
        reasons = []
        def issue(reason):
            if reason not in reasons:
                reasons.append(reason)
        result = {'claim_id': line.get('claim_id'), 'line_id': line.get('line_id'),
                  'evidence_sha256': _hash(line), 'status': 'manual_review', 'reasons': reasons,
                  'potential_underpayment': None, 'contract_allowed': None, 'adjudicated_allowed': None,
                  'documented_allowed_increase': None, 'payer_reported_paid_bank_unconfirmed': None,
                  'patient_responsibility': None, 'deadline_priority': 'missing', 'filing_deadline': None,
                  'days_until_deadline': None,
                  'source_sha256': {name: obj.get('source_sha256') if isinstance(obj, dict) and isinstance(obj.get('source_sha256'), str) else None
                                    for name, obj in ((name, line.get(name)) for name in ('contract', 'adjudication', 'filing_deadline'))}}
        if set(line) - LINE_FIELDS:
            issue('unknown_line_fields')
        try:
            deadline = line.get('filing_deadline')
            if not isinstance(deadline, dict):
                issue('missing_documented_filing_deadline')
            else:
                if set(deadline) - {'date', 'known_on', 'source', 'source_sha256'}:
                    issue('unknown_deadline_fields')
                _source(deadline)
                due = _day(deadline.get('date'))
                known = _day(deadline.get('known_on'))
                if known > as_of:
                    issue('deadline_evidence_after_as_of')
                elif due < _day(line.get('service_date')):
                    issue('deadline_precedes_service')
                else:
                    days = (due - as_of).days
                    result.update(filing_deadline=due.isoformat(), days_until_deadline=days,
                                  deadline_priority='overdue' if days < 0 else 'near' if days <= 30 else 'routine')
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            issue('invalid_or_missing_deadline: ' + str(exc))
        try:
            _text(line.get('claim_id')); _text(line.get('line_id'))
            if identities[(str(line.get('claim_id')), str(line.get('line_id')))] > 1:
                issue('duplicate_claim_line_or_multiple_versions')
            service_day = _day(line.get('service_date'))
            if service_day > as_of:
                issue('service_after_as_of')
            for key in CONTEXT:
                _text(line.get(key))
            if line['currency'] != 'USD':
                issue('unsupported_currency')
            if _number(line['units'], money=False) <= 0:
                issue('nonpositive_units')
            contract, actual = line.get('contract'), line.get('adjudication')
            if not isinstance(contract, dict) or not isinstance(actual, dict):
                raise ValueError('Missing contract or adjudication object')
            if set(contract) - CONTRACT_FIELDS or set(actual) - ACTUAL_FIELDS:
                issue('unknown_contract_or_adjudication_fields')
            if contract.get('terms_complete') is not True or contract.get('rate_basis') != 'fixed_total_no_adjustments':
                issue('unsupported_or_incomplete_contract_terms')
            for obj in (line, contract, actual):
                modifiers = obj.get('modifiers')
                if (not isinstance(modifiers, list) or not all(isinstance(m, str) and re.fullmatch('[A-Z0-9]{2}', m) for m in modifiers)
                        or modifiers != sorted(set(modifiers))):
                    issue('invalid_or_missing_normalized_modifiers')
            if contract.get('modifiers') != line.get('modifiers') or actual.get('modifiers') != line.get('modifiers'):
                issue('mismatched_modifiers')
            _source(contract); _source(actual)
            _text(actual.get('claim_id')); _text(actual.get('line_id')); _text(actual.get('source_line_reference'))
            if (actual['claim_id'], actual['line_id']) != (line['claim_id'], line['line_id']):
                issue('adjudication_wrong_claim_line')
            if (adjudication_hash_pointers[(str(actual.get('source_sha256')), str(actual['source_line_reference']))] > 1
                    or adjudication_source_pointers[(str(actual.get('source')), str(actual['source_line_reference']))] > 1):
                issue('duplicate_adjudication_source_line')
            _text(actual.get('version'))
            result['adjudication_version'] = actual['version']
            for key in CONTEXT:
                if contract.get(key) != line[key] or actual.get(key) != line[key]:
                    issue('mismatched_' + key)
            if actual.get('service_date') != line['service_date']:
                issue('mismatched_service_date')
            start, end = _day(contract.get('effective_from')), _day(contract.get('effective_through'))
            if not start <= service_day <= end:
                issue('contract_not_effective_for_service')
            contract_known = _day(contract.get('known_on'))
            actual_known = _day(actual.get('known_on'))
            adjudicated = _day(actual.get('adjudicated_on'))
            if max(contract_known, actual_known, adjudicated) > as_of:
                issue('evidence_after_as_of')
            if adjudicated < service_day or actual_known < adjudicated:
                issue('inconsistent_adjudication_dates')
            if actual.get('denied') is not False:
                issue('denial_or_unknown')
            if actual.get('status') != 'final':
                issue('not_final_adjudication')
            if actual.get('reversal') is not False:
                issue('reversal_or_unknown')
            if actual.get('recoupment') is not False:
                issue('recoupment_or_unknown')
            if actual.get('coordination_complete') is not True or actual.get('payer_role') != 'primary':
                issue('coordination_not_supported')
            expected = _number(contract.get('expected_allowed'))
            allowed = _number(actual.get('allowed_amount'))
            if allowed == 0:
                issue('zero_allowed_requires_manual_review')
            paid = _number(actual.get('payer_paid'))
            pr = _number(actual.get('patient_responsibility'))
            cas = actual.get('cas')
            if not isinstance(cas, list) or len(cas) > 100:
                raise ValueError('Expected CAS list with at most 100 entries')
            pr_sum, within_other = Decimal(0), Decimal(0)
            for entry in cas:
                if not isinstance(entry, dict):
                    raise ValueError('Expected CAS entry object')
                if set(entry) - {'group', 'reason', 'amount', 'scope'}:
                    issue('unknown_cas_fields')
                _text(entry.get('reason'))
                amount = _number(entry.get('amount'))
                group, scope = entry.get('group'), entry.get('scope')
                if group not in ('PR', 'CO', 'OA', 'PI') or scope not in ('within_allowed', 'outside_allowed'):
                    issue('unknown_or_reversal_cas')
                elif group == 'PR':
                    if scope != 'within_allowed':
                        issue('patient_responsibility_scope_uncertain')
                    pr_sum += amount
                elif scope == 'within_allowed':
                    within_other += amount
            if pr_sum != pr or paid + pr + within_other != allowed:
                issue('allowed_paid_patient_adjustment_not_reconciled')
            adjustments = line.get('subsequent_adjustments')
            if not isinstance(adjustments, list) or len(adjustments) > 100:
                raise ValueError('Explicit subsequent_adjustments list required; at most 100')
            increases = Decimal(0)
            for row in adjustments:
                if not isinstance(row, dict):
                    raise ValueError('Expected adjustment object')
                if set(row) - {'adjustment_id', 'claim_id', 'line_id', 'adjudication_version', 'status', 'currency', 'source', 'source_sha256', 'effective_on', 'known_on', 'allowed_increase'}:
                    issue('unknown_adjustment_fields')
                _source(row); _text(row.get('adjustment_id'))
                if adjustment_ids[row['adjustment_id']] > 1 or adjustment_sources[row['source']] > 1:
                    issue('duplicate_adjustment_id_or_source')
                if (row.get('claim_id'), row.get('line_id'), row.get('adjudication_version')) != (line['claim_id'], line['line_id'], actual['version']):
                    issue('adjustment_wrong_claim_line_version')
                if row.get('status') != 'final' or row.get('currency') != line['currency']:
                    issue('adjustment_not_final_or_currency_mismatch')
                effective, known = _day(row.get('effective_on')), _day(row.get('known_on'))
                if max(effective, known) > as_of or effective < adjudicated or known < effective:
                    issue('adjustment_timing_not_supported')
                increases += _number(row.get('allowed_increase'))
            if not reasons:
                gap = max(Decimal(0), expected - allowed - increases)
                result.update(status='potential_underpayment' if gap else 'no_allowed_shortfall',
                              potential_underpayment=format(gap, '.2f'), contract_allowed=format(expected, '.2f'),
                              adjudicated_allowed=format(allowed, '.2f'), documented_allowed_increase=format(increases, '.2f'),
                              payer_reported_paid_bank_unconfirmed=format(paid, '.2f'), patient_responsibility=format(pr, '.2f'))
                total += gap
                cash += paid
                comparable += 1
        except (ValueError, TypeError, KeyError, AttributeError) as exc:
            issue('invalid_or_missing_evidence: ' + str(exc))
        results.append(result)
    rank = {'overdue': 0, 'near': 1, 'routine': 2, 'missing': 3}
    results.sort(key=lambda r: (rank[r['deadline_priority']], r['filing_deadline'] or '9999-12-31',
                                str(r['claim_id']), str(r['line_id']), r['evidence_sha256']))
    return {'version': VERSION, 'as_of': as_of.isoformat(), 'evidence_type': request['evidence_type'],
            'input_sha256': digest, 'source_verification': 'caller_supplied_not_externally_verified',
            'currency': 'USD', 'lines': results,
            'exception_queue': [row for row in results if row['status'] != 'no_allowed_shortfall'], 'line_count': len(lines), 'comparable_line_count': comparable,
            'manual_review_count': len(lines) - comparable,
            'potential_underpayment': format(total, '.2f'),
            'payer_reported_paid_bank_unconfirmed': format(cash, '.2f'),
            'verified_collections': '0.00', 'realized_savings': '0.00', 'market_validation': False,
            'limitations': ['Contract allowed totals and exact context are entered evidence, not benchmark-derived entitlement.',
                            'CAS scopes must be supported by the source; no reason-code-to-liability inference is performed.',
                            'Paid amounts are payer reports, not bank deposits; PR is not a payer underpayment.',
                            'Potential allowed shortfalls are review exceptions, not collections, savings or appeal rights.',
                            'Deadlines are entered contract dates; no legal deadline is calculated or extended.',
                            'This stateless report cannot deduplicate evidence across separate requests.']}
