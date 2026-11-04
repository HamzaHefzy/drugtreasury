"""Evidence-gated rebate administration queue; no filing or cash/price posting."""
from collections import Counter
from datetime import date
from decimal import Context, Decimal, ROUND_HALF_UP, localcontext
import hashlib
import json
import re

CONTEXT = ('site', 'supplier', 'contract_id', 'ndc', 'units_per_package', 'package_unit', 'currency')
PROGRAM = set(CONTEXT) | {'rebate_id', 'period_start', 'period_end', 'contract_source',
    'eligibility_source', 'eligibility_confirmed', 'eligibility_from', 'eligibility_through',
    'terms_complete', 'aggregate_commitment', 'minimum_paid_packages', 'tiers', 'deadline',
    'deadline_source', 'expected_credit_by', 'purchases', 'claim', 'credits', 'receipts'}
PURCHASE = set(CONTEXT) | {'purchase_id', 'source_reference', 'purchased_on', 'paid_on',
    'paid_packages', 'eligible_spend', 'payment_source', 'eligibility_source', 'eligible', 'net_of_returns'}
CLAIM = {'claim_id', 'source_reference', 'submitted_on', 'amount'}
CREDIT = {'credit_id', 'claim_id', 'source_reference', 'issued_on', 'amount'}
RECEIPT = {'receipt_id', 'credit_id', 'source_reference', 'received_on', 'amount'}


def _object(value, fields, path):
    if not isinstance(value, dict) or set(value) != fields:
        raise ValueError(f'{path}: expected exactly these fields: {sorted(fields)}')


def _text(value, path, blank=False):
    if not isinstance(value, str) or len(value) > 500 or (not blank and not value.strip()):
        raise ValueError(f'{path}: expected {"possibly empty " if blank else "nonempty "}string, maximum 500 characters')
    if value != value.strip():
        raise ValueError(f'{path}: surrounding whitespace is not permitted')
    return value


def _day(value, path):
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError()
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f'{path}: expected exact ISO date YYYY-MM-DD') from exc


def _number(value, path, money=False, whole=False, positive=False):
    places = 2 if money else 6
    if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,' + str(places) + r'})?', value):
        raise ValueError(f'{path}: expected nonnegative decimal string, up to 12 integer digits and {places} fractional digits')
    result = Decimal(value)
    if (positive and result <= 0) or (whole and result != result.to_integral_value()):
        raise ValueError(f'{path}: expected {"positive " if positive else ""}{"whole " if whole else ""}number')
    return result


def _boolean(value, path, uncertain=False):
    if type(value) is not bool and not (uncertain and value is None):
        raise ValueError(f'{path}: expected boolean' + (' or null' if uncertain else ''))


def _array(value, path, limit=200):
    if not isinstance(value, list) or len(value) > limit:
        raise ValueError(f'{path}: expected array of at most {limit} records')


def _context(value, path):
    for field in CONTEXT:
        if field == 'units_per_package':
            _number(value[field], path + '.' + field, positive=True)
        else:
            _text(value[field], path + '.' + field)
    if not re.fullmatch(r'[0-9]{11}', value['ndc']):
        raise ValueError(path + '.ndc: exact normalized 11-digit NDC required')
    if value['currency'] != 'USD':
        raise ValueError(path + '.currency: only USD supported; no currency conversion')


def _validate(request):
    _object(request, {'as_of_date', 'evidence_type', 'warning_days', 'programs'}, 'request')
    _day(request['as_of_date'], 'as_of_date')
    if request['evidence_type'] not in ('synthetic', 'operator_entered'):
        raise ValueError('evidence_type must be synthetic or operator_entered')
    if type(request['warning_days']) is not int or not 0 <= request['warning_days'] <= 90:
        raise ValueError('warning_days must be an integer from 0 to 90')
    _array(request['programs'], 'programs')
    for index, program in enumerate(request['programs']):
        path = f'programs.{index}'
        _object(program, PROGRAM, path)
        _context(program, path)
        _text(program['rebate_id'], path + '.rebate_id')
        for field in ('period_start', 'period_end', 'eligibility_from', 'eligibility_through', 'deadline', 'expected_credit_by'):
            _day(program[field], path + '.' + field)
        for field in ('contract_source', 'eligibility_source', 'deadline_source'):
            _text(program[field], path + '.' + field, blank=True)
        _boolean(program['eligibility_confirmed'], path + '.eligibility_confirmed', uncertain=True)
        _boolean(program['terms_complete'], path + '.terms_complete')
        if program['aggregate_commitment'] not in ('none', 'market_share', 'portfolio_volume', 'other'):
            raise ValueError(path + '.aggregate_commitment: unsupported value')
        _number(program['minimum_paid_packages'], path + '.minimum_paid_packages', whole=True)
        _array(program['tiers'], path + '.tiers', 30)
        for tier in program['tiers']:
            _object(tier, {'min_packages', 'max_packages', 'method', 'rate'}, path + '.tiers')
            low = _number(tier['min_packages'], path + '.tiers.min_packages', whole=True)
            high = _number(tier['max_packages'], path + '.tiers.max_packages', whole=True)
            if high < low:
                raise ValueError(path + '.tiers: maximum precedes minimum')
            if tier['method'] not in ('per_package', 'spend_rate'):
                raise ValueError(path + '.tiers.method: use per_package or spend_rate')
            rate = _number(tier['rate'], path + '.tiers.rate', money=tier['method']=='per_package')
            if tier['method'] == 'spend_rate' and rate > 1:
                raise ValueError(path + '.tiers.rate: spend_rate must be 0 through 1')
        for field in ('purchases', 'credits', 'receipts'):
            _array(program[field], path + '.' + field)
        for purchase in program['purchases']:
            _object(purchase, PURCHASE, path + '.purchases')
            _context(purchase, path + '.purchases')
            for field in ('purchase_id',):
                _text(purchase[field], path + '.purchases.' + field)
            for field in ('source_reference', 'payment_source', 'eligibility_source'):
                _text(purchase[field], path + '.purchases.' + field, blank=True)
            for field in ('purchased_on', 'paid_on'):
                _day(purchase[field], path + '.purchases.' + field)
            _number(purchase['paid_packages'], path + '.purchases.paid_packages', whole=True, positive=True)
            _number(purchase['eligible_spend'], path + '.purchases.eligible_spend', money=True)
            _boolean(purchase['eligible'], path + '.purchases.eligible', uncertain=True)
            _boolean(purchase['net_of_returns'], path + '.purchases.net_of_returns')
        groups = [('claim', [] if program['claim'] is None else [program['claim']], CLAIM, 'claim_id', 'submitted_on'),
                  ('credits', program['credits'], CREDIT, 'credit_id', 'issued_on'),
                  ('receipts', program['receipts'], RECEIPT, 'receipt_id', 'received_on')]
        for name, rows, fields, identity, day in groups:
            for row in rows:
                _object(row, fields, path + '.' + name)
                for field in fields - {'amount', day}:
                    _text(row[field], path + '.' + name + '.' + field, blank=field=='source_reference')
                _day(row[day], path + '.' + name + '.' + day)
                _number(row['amount'], path + '.' + name + '.amount', money=True)


def evaluate_rebates(request):
    """Evaluate the exact schema documented in REBATE_TRACKER.md; never mutate input."""
    with localcontext(Context(prec=60, rounding=ROUND_HALF_UP)):
        return _evaluate(request)


def _evaluate(request):
    try:
        canonical = json.dumps(request, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError('Request must be JSON-safe') from exc
    if len(canonical.encode()) > 1000000:
        raise ValueError('Request must be at most 1 MB')
    _validate(request)
    as_of = _day(request['as_of_date'], 'as_of_date')
    programs = request['programs']
    # Every occurrence is flagged; no order-dependent first-wins allocation.
    identities = {}
    for category, field, identity in [('purchase','purchases','purchase_id'), ('claim','claim','claim_id'),
                                      ('credit','credits','credit_id'), ('receipt','receipts','receipt_id')]:
        rows = [r for p in programs for r in ([p[field]] if field=='claim' and p[field] is not None else [] if field=='claim' else p[field])]
        identities[category] = Counter(r[identity] for r in rows)
        identities[category+'_source'] = Counter(r['source_reference'] for r in rows if r['source_reference'])
    rebate_ids = Counter(p['rebate_id'] for p in programs)
    outputs = []
    def amount(value):
        return None if value is None else format(value.quantize(Decimal('.01')), '.2f')
    for program in programs:
        actions = []
        blockers = []
        def action(code, detail, blocking=False):
            actions.append({'code':code,'detail':detail})
            if blocking:
                blockers.append(code)
        def duplicate(row, category, identity):
            found = identities[category][row[identity]] > 1 or (row['source_reference'] and identities[category+'_source'][row['source_reference']] > 1)
            if found:
                action('duplicate_'+category, 'Repeated '+category+' identity or exact line-level source reference; reconcile all occurrences.', True)
            return found
        start = _day(program['period_start'],'period_start')
        end = _day(program['period_end'],'period_end')
        deadline = _day(program['deadline'],'deadline')
        expected = _day(program['expected_credit_by'],'expected_credit_by')
        if rebate_ids[program['rebate_id']] > 1:
            action('duplicate_rebate_id','Program identifier is repeated.',True)
        if start > end or deadline < end or expected < end:
            action('invalid_contract_dates','Period/deadline/expected credit chronology needs correction.',True)
        for field in ('contract_source','eligibility_source','deadline_source'):
            if not program[field]:
                action('missing_'+field,'Attach the contract-specific '+field.replace('_',' ')+'.',True)
        if not program['terms_complete']:
            action('incomplete_terms','Confirm all rebate conditions before calculating potential.',True)
        if program['eligibility_confirmed'] is not True:
            action('uncertain_eligibility','Human-reviewed eligibility must be confirmed for the exact site and contract.',True)
        if _day(program['eligibility_from'],'eligibility_from') > start or _day(program['eligibility_through'],'eligibility_through') < end:
            action('eligibility_does_not_cover_period','This MVP requires explicit eligibility covering the full rebate period.',True)
        if program['aggregate_commitment'] != 'none':
            action('unsupported_aggregate_commitment','Market-share, portfolio-volume and other aggregate commitments need external reconciliation; potential is withheld.',True)
        if end > as_of:
            action('period_not_complete','Accrual remains contingent until the period closes.',True)
        tiers = sorted(program['tiers'],key=lambda t:Decimal(t['min_packages']))
        if not tiers:
            action('missing_tiers','Enter the exact inclusive contract tier.',True)
        if any(Decimal(a['max_packages']) >= Decimal(b['min_packages']) for a,b in zip(tiers,tiers[1:])):
            action('ambiguous_tiers','Inclusive tier intervals overlap.',True)
        packages, spend = Decimal(0), Decimal(0)
        if not program['purchases']:
            action('missing_paid_purchase_evidence','No paid purchase lines were supplied.',True)
        for purchase in program['purchases']:
            duplicate(purchase,'purchase','purchase_id')
            if any(purchase[k] != program[k] for k in CONTEXT):
                action('purchase_context_mismatch','Purchase '+purchase['purchase_id']+' differs in site/supplier/contract/NDC/package/currency.',True)
            if not all(purchase[k] for k in ('source_reference','payment_source','eligibility_source')):
                action('missing_purchase_proof','Purchase '+purchase['purchase_id']+' needs invoice-line, payment and eligibility proof references.',True)
            if purchase['eligible'] is not True or purchase['net_of_returns'] is not True:
                action('uncertain_purchase_basis','Purchase '+purchase['purchase_id']+' requires confirmed eligibility and net-of-returns reconciliation.',True)
            bought = _day(purchase['purchased_on'],'purchased_on')
            paid = _day(purchase['paid_on'],'paid_on')
            if not start <= bought <= end or not bought <= paid <= as_of:
                action('purchase_date_mismatch','Purchase must be in-period and paid between purchase date and as-of date.',True)
            packages += Decimal(purchase['paid_packages'])
            spend += Decimal(purchase['eligible_spend'])
        potential = None
        qualification = 'contingent'
        selected_tier = None
        if not blockers:
            if packages < Decimal(program['minimum_paid_packages']):
                qualification, potential = 'below_minimum', Decimal(0)
                action('minimum_not_met','No rebate earned under entered minimum paid-package threshold.')
            else:
                matches = [t for t in tiers if Decimal(t['min_packages']) <= packages <= Decimal(t['max_packages'])]
                if len(matches) != 1:
                    action('no_exact_tier','Paid packages do not match exactly one explicit tier.',True)
                else:
                    selected_tier = matches[0]
                    potential = packages * Decimal(selected_tier['rate']) if selected_tier['method']=='per_package' else spend * Decimal(selected_tier['rate'])
                    potential = potential.quantize(Decimal('.01'))
                    if potential > spend:
                        action('rebate_exceeds_spend','Entered rebate exceeds eligible spend; reconcile contract basis.',True)
                        potential = None
                    else:
                        qualification = 'earned_from_entered_terms'
        claim = program['claim']
        claimed = None
        claim_valid = False
        if claim is not None:
            repeated = duplicate(claim,'claim','claim_id')
            submitted = _day(claim['submitted_on'],'submitted_on')
            claim_valid = not repeated and bool(claim['source_reference']) and end <= submitted <= as_of
            if not claim_valid:
                action('incomplete_claim_evidence','Claim requires unique identity, submission proof and a post-period submission by the as-of date.')
            else:
                claimed = Decimal(claim['amount'])
                if submitted > deadline:
                    action('claim_submitted_late','Submitted after entered deadline; earned potential is withheld because late acceptance is not established.',True)
                if potential is not None and claimed != potential:
                    action('claim_amount_mismatch','Claim amount differs from entered earned potential; reconcile before further action.')
        if not claim_valid:
            days = (deadline-as_of).days
            if days < 0:
                action('claim_deadline_overdue','No supported timely submission; earned potential is withheld until acceptance is established outside this MVP.',True)
            elif days <= request['warning_days']:
                action('claim_deadline_approaching',f'{days} days remain until the entered filing deadline.')
        credits_by_id = {}
        issued = Decimal(0)
        for credit in program['credits']:
            repeated = duplicate(credit,'credit','credit_id')
            issued_on = _day(credit['issued_on'],'issued_on')
            if repeated or not claim_valid or credit['claim_id'] != claim['claim_id'] or not credit['source_reference'] or not _day(claim['submitted_on'],'submitted_on') <= issued_on <= as_of:
                action('unmatched_credit','Credit '+credit['credit_id']+' lacks unique proof, matching supported claim or valid issue chronology.')
                continue
            credits_by_id[credit['credit_id']] = credit
            issued += Decimal(credit['amount'])
        if claimed is not None and program['credits'] and issued != claimed:
            action('issued_claim_discrepancy','Supported issued credit total differs from claimed amount; partial or incorrect settlement needs reconciliation.')
        if claim_valid and issued < claimed and as_of > expected:
            action('credit_overdue','Supported credit is below the claim after the explicitly entered expected-credit date.')
        received = Decimal(0)
        per_credit_received = Counter()
        for receipt in program['receipts']:
            repeated = duplicate(receipt,'receipt','receipt_id')
            credit = credits_by_id.get(receipt['credit_id'])
            if repeated or credit is None or not receipt['source_reference'] or not _day(credit['issued_on'],'issued_on') <= _day(receipt['received_on'],'received_on') <= as_of:
                action('unmatched_receipt','Receipt '+receipt['receipt_id']+' lacks unique proof, matched issued credit or valid receipt chronology.')
                continue
            value = Decimal(receipt['amount'])
            received += value
            per_credit_received[receipt['credit_id']] += value
        for credit_id, value in per_credit_received.items():
            if value > Decimal(credits_by_id[credit_id]['amount']):
                action('receipt_exceeds_credit','Entered receipts exceed issued credit '+credit_id+'; reconcile duplication or allocation.')
        if blockers:
            potential = None
            qualification = 'contingent'
        state = 'expired_unclaimed' if not claim_valid and as_of > deadline else 'received_entered' if received > 0 else 'issued_documented' if credits_by_id else 'claimed_documented' if claim_valid else 'earned_unclaimed' if qualification=='earned_from_entered_terms' else qualification
        outputs.append({'rebate_id':program['rebate_id'],'context':{k:program[k] for k in CONTEXT},
            'qualification':qualification,'administrative_state':state,
            'potential_earned_amount':amount(potential),'documented_claimed_amount':amount(claimed),
            'documented_issued_amount':amount(issued),'entered_received_amount':amount(received),
            'qualifying_paid_packages':None if blockers else format(packages,'f'),
            'qualifying_paid_spend':None if blockers else amount(spend),
            'selected_tier':selected_tier,'deadline':program['deadline'],'expected_credit_by':program['expected_credit_by'],
            'actions':actions,'evidence_complete':not blockers})
    return {'version':'rebate-tracker-1','evidence_type':request['evidence_type'],
        'as_of_date':request['as_of_date'],'input_sha256':hashlib.sha256(canonical.encode()).hexdigest(),
        'programs':outputs,'totals':{
            'potential_earned_amount':amount(sum((Decimal(p['potential_earned_amount']) for p in outputs if p['potential_earned_amount'] is not None),Decimal(0))),
            'programs_withheld':sum(p['potential_earned_amount'] is None for p in outputs),
            'documented_claimed_amount':amount(sum((Decimal(p['documented_claimed_amount']) for p in outputs if p['documented_claimed_amount'] is not None),Decimal(0))),
            'documented_issued_amount':amount(sum((Decimal(p['documented_issued_amount']) for p in outputs),Decimal(0))),
            'entered_received_amount':amount(sum((Decimal(p['entered_received_amount']) for p in outputs),Decimal(0)))},
        'boundaries':['All sources and eligibility assertions are caller-entered, not independently verified.',
            'Earned potential is arithmetic on complete entered terms, not a booked accrual, legal entitlement, cash or savings.',
            'Claimed, issued and entered received amounts are lifecycle views; never add them together.',
            'Entered receipts are not bank proof. No price adjustment, filing, ordering or financial advice is performed.',
            'Duplicate detection applies within this request; keep a clinic-controlled historical register across runs.']}
