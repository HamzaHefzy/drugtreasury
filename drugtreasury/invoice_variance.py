"""Evidence-linked, single-line quote/order versus invoice audit (no external I/O)."""
from datetime import date, datetime, timezone
from decimal import Decimal, localcontext
import re
import json
import hashlib
from .arithmetic import number, ndc

CONTEXT = ('ndc', 'package_size', 'package_unit', 'currency', 'supplier', 'contract', 'site')


def _check_invoice(request):
    """Return JSON-safe audit. Missing/invalid evidence blocks monetary conclusions.

    See INVOICE_VARIANCE.md and fixtures/variance_demo.json for the input contract.
    Source references are caller assertions, never independently verified here.
    """
    issues = []
    def issue(path, message):
        issues.append({'field': path, 'message': message})
    def required(obj, key, path):
        value = obj.get(key)
        if not isinstance(value, str) or not value.strip():
            issue(path + '.' + key, 'Required nonempty string')
            return None
        return value
    def day(obj, key, path):
        value = required(obj, key, path)
        try:
            if value is None or date.fromisoformat(value).isoformat() != value:
                raise ValueError()
            return date.fromisoformat(value)
        except ValueError:
            issue(path + '.' + key, 'Expected ISO date YYYY-MM-DD')
    def cash(obj, key, path):
        value = obj.get(key)
        try:
            if not isinstance(value, str) or not re.fullmatch(r'[0-9]{1,12}(?:\.[0-9]{1,2})?', value):
                raise ValueError()
            return number(value)
        except ValueError:
            issue(path + '.' + key, 'Expected nonnegative money string: up to 12 integer digits and two decimals')
            return Decimal(0)
    def count(obj, key, path):
        value = obj.get(key)
        if type(value) is not int or not 1 <= value <= 1000000000:
            issue(path + '.' + key, 'Expected 1 to 1000000000 integer whole packages')
            return None
        return value
    if not isinstance(request, dict):
        raise ValueError('Expected JSON object')
    allowed = {'evidence_type', 'selected_reference', 'purchase_eligibility', 'selected', 'invoice', 'credits'}
    for key in request.keys() - allowed:
        issue(str(key), 'Unknown top-level field')
    evidence_type = request.get('evidence_type')
    if evidence_type not in ('synthetic', 'clinic_entered'):
        issue('evidence_type', 'Required synthetic or clinic_entered marker')
    docs = {}
    for name in ('selected', 'invoice'):
        obj = request.get(name)
        if not isinstance(obj, dict):
            issue(name, 'Required object'); obj = {}
        docs[name] = obj
    selected, invoice = docs['selected'], docs['invoice']
    for name, obj in docs.items():
        required(obj, 'source_reference', name)
        for field in CONTEXT:
            value = required(obj, field, name)
            if field == 'ndc' and value:
                try:
                    if ndc(value) != value: raise ValueError()
                except ValueError:
                    issue(name + '.ndc', 'Use exact normalized 11-digit NDC')
            if field == 'package_size' and value:
                try:
                    if not re.fullmatch(r'[0-9]{1,9}(?:\.[0-9]{1,6})?', value): raise ValueError()
                    number(value, positive=True)
                except ValueError:
                    issue(name + '.package_size', 'Expected positive decimal string, up to 9 integer and 6 fractional digits')
            if field == 'currency' and value and not re.fullmatch('[A-Z]{3}', value):
                issue(name + '.currency', 'Expected three uppercase currency letters')
    for field in CONTEXT:
        if selected.get(field) != invoice.get(field):
            issue(field, 'Selected evidence and invoice do not match exactly')
    kind = selected.get('kind')
    if kind not in ('firm_quote', 'order'):
        issue('selected.kind', 'Select an intended firm_quote or order explicitly')
    if request.get('selected_reference') != selected.get('source_reference') or not request.get('selected_reference'):
        issue('selected_reference', 'Must explicitly identify the selected evidence source')
    eligibility = request.get('purchase_eligibility', {})
    if not isinstance(eligibility, dict): eligibility = {}
    if eligibility.get('eligible') is not True:
        issue('purchase_eligibility.eligible', 'Explicit eligible=true evidence required')
    required(eligibility, 'source_reference', 'purchase_eligibility')
    required(eligibility, 'basis', 'purchase_eligibility')
    quantities = {name: count(obj, 'packages', name) for name, obj in docs.items()}
    if quantities['selected'] != quantities['invoice']:
        issue('packages', 'Partial or different quantities require separate selected evidence')
    purchase = day(invoice, 'purchase_date', 'invoice')
    issued = day(invoice, 'invoice_date', 'invoice')
    quote_known = day(selected, 'issued_on', 'selected')
    recorded = required(eligibility, 'recorded_at', 'purchase_eligibility')
    eligibility_known = None
    try:
        recorded_time = datetime.fromisoformat(recorded.replace('Z', '+00:00')) if recorded else None
        if recorded_time is None or recorded_time.utcoffset() is None: raise ValueError()
        eligibility_known = recorded_time.astimezone(timezone.utc).date()
    except ValueError:
        issue('purchase_eligibility.recorded_at', 'Expected ISO timestamp with timezone')
    eligible_from = day(eligibility, 'effective_from', 'purchase_eligibility')
    eligible_through = day(eligibility, 'effective_through', 'purchase_eligibility')
    if purchase and quote_known and quote_known > purchase:
        issue('selected.issued_on', 'Selected terms were not known on purchase date')
    if purchase and eligibility_known and eligibility_known > purchase:
        issue('purchase_eligibility.recorded_at', 'Eligibility evidence was not known on purchase date')
    if eligible_from and eligible_through and eligible_from > eligible_through:
        issue('purchase_eligibility', 'Invalid eligibility effective interval')
    if purchase and eligible_from and eligible_through and not eligible_from <= purchase <= eligible_through:
        issue('purchase_eligibility', 'Purchase outside eligibility effective interval')
    start = day(selected, 'effective_from', 'selected')
    end = day(selected, 'effective_through', 'selected')
    low = count(selected, 'tier_min_packages', 'selected')
    high = count(selected, 'tier_max_packages', 'selected')
    if start and end and start > end: issue('selected', 'Invalid effective date interval')
    if purchase and start and end and not start <= purchase <= end:
        issue('invoice.purchase_date', 'Purchase outside selected effective interval')
    if purchase and issued and issued < purchase:
        issue('invoice.invoice_date', 'Invoice precedes purchase')
    if low and high and (low > high or (quantities['invoice'] and not low <= quantities['invoice'] <= high)):
        issue('selected', 'Quantity outside selected tier or invalid tier')
    totals = {}
    contingent = {}
    for name, obj in docs.items():
        amounts = {key: cash(obj, key, name) for key in ('unit_price', 'freight', 'fees', 'unconditional_discount', 'contingent_rebate')}
        total = amounts['unit_price'] * (quantities[name] or 0) + amounts['freight'] + amounts['fees'] - amounts['unconditional_discount']
        if total < 0: issue(name, 'Unconditional discount exceeds gross cost')
        totals[name] = total
        contingent[name] = format(amounts['contingent_rebate'], '.2f')
    credit_total = Decimal(0)
    credits = request.get('credits', [])
    if not isinstance(credits, list):
        issue('credits', 'Expected list'); credits = []
    seen = set()
    for idx, credit in enumerate(credits):
        path = 'credits.' + str(idx)
        if not isinstance(credit, dict): issue(path, 'Expected object'); continue
        ref = required(credit, 'source_reference', path)
        if ref in seen: issue(path, 'Duplicate credit reference')
        seen.add(ref)
        credit_date = day(credit, 'date', path)
        if credit_date and issued and credit_date < issued: issue(path, 'Credit precedes invoice')
        if credit.get('invoice_reference') != invoice.get('source_reference'):
            issue(path, 'Credit must reference audited invoice')
        if credit.get('currency') != invoice.get('currency'):
            issue(path, 'Credit currency mismatch')
        if credit.get('status') != 'issued': issue(path, 'Only documented issued credits count')
        credit_total += cash(credit, 'amount', path)
    if credit_total > totals['invoice']:
        issue('credits', 'Credits exceed invoice all-in cost; investigate attribution')
    try:
        fingerprint = hashlib.sha256(json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')).hexdigest()
    except (TypeError, ValueError):
        fingerprint = None
        issue('request', 'Expected JSON-compatible values')
    result = {'evidence_type': evidence_type, 'input_sha256': fingerprint, 'source_verification': 'caller_supplied_unverified', 'version': 'invoice-variance-1', 'status': 'needs_review' if issues else 'checked',
              'issues': issues, 'selected_reference': request.get('selected_reference'),
              'invoice_reference': invoice.get('source_reference'), 'currency': invoice.get('currency'),
              'contingent_rebates_excluded': contingent,
              'expected_all_in_cost': None, 'invoiced_all_in_cost': None,
              'signed_invoice_minus_expected': None, 'potential_overcharge': None,
              'documented_issued_credit': None, 'remaining_potential_overcharge': None,
              'credit_exceeding_potential_overcharge': None,
              'limitations': ['Source evidence is supplied by the caller; not independently verified.',
                              'Potential discrepancies are not savings or entitlement to recovery.',
                              'Issued credits are not proof of cash receipt or bank verification.',
                              'No lower-purchase savings are calculated or added to credits.']}
    if not issues:
        delta = totals['invoice'] - totals['selected']
        over = max(Decimal(0), delta)
        for key, value in [('expected_all_in_cost', totals['selected']), ('invoiced_all_in_cost', totals['invoice']),
                           ('signed_invoice_minus_expected', delta), ('potential_overcharge', over),
                           ('documented_issued_credit', credit_total), ('remaining_potential_overcharge', max(Decimal(0), over-credit_total)),
                           ('credit_exceeding_potential_overcharge', max(Decimal(0), credit_total-over))]:
            result[key] = format(value, '.2f')
    return result


def check_invoice(request):
    """Audit a JSON-compatible single-line request under fixed Decimal precision."""
    with localcontext() as context:
        context.prec = 50
        return _check_invoice(request)
