"""One actionable, non-overlapping purchase opportunity per fixed treatment.

Amounts are quote differences, not realized savings, profit or causal attribution.
This layer deliberately does not use a future-price prediction.
"""
import hashlib
import json
from decimal import Decimal
from .algorithm import evaluate
from .arithmetic import money


def review_purchase(case, baseline_quote_id):
    report = evaluate(case)
    quotes = {q['quote_id']: q for q in report['quotes']}
    if baseline_quote_id not in quotes:
        raise ValueError('An explicit existing baseline quote is required')
    baseline = quotes[baseline_quote_id]
    availability_failures = set(baseline['reasons']) - {'base_below_minimum', 'downside_below_minimum'}
    best = quotes.get(report['recommended_quote_id'])
    difference = Decimal('0')
    if availability_failures:
        action = 'refresh_baseline'
    elif best is None:
        action = 'negotiate'
    elif Decimal(best['purchase_cash']) < Decimal(baseline['purchase_cash']):
        action = 'compare_quote'
        difference = Decimal(baseline['purchase_cash']) - Decimal(best['purchase_cash'])
    else:
        action = 'keep_current'
    return {'version': 'purchase-review-1.0', 'case_id': case['case_id'],
        'input_sha256': hashlib.sha256(json.dumps({'case':case,'baseline_quote_id':baseline_quote_id}, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
        'baseline_quote_id': baseline_quote_id, 'action': action,
        'candidate_quote_id': best['quote_id'] if best and not availability_failures else None,
        'modeled_purchase_cash_difference': str(money(difference)),
        'verified_realized_savings': '0.00',
        'baseline_purchase_cash': baseline['purchase_cash'],
        'candidate_purchase_cash': best['purchase_cash'] if best and not availability_failures else None,
        'max_landed_cost_per_package': report['purchase_price_limit']['max_landed_cost_per_package'],
        'report': report,
        'value_basis': 'One baseline and at most one eligible same-NDC alternative; whole packages; landed purchase cash only.',
        'verification_requirement': 'Execution and matched invoice evidence required before any purchase difference can be verified; collections are separate.'}


def review_batch(request):
    rows, seen = [], set()
    for item in request['items']:
        identity = item['case']['case_id']
        if identity in seen:
            raise ValueError('Duplicate case would double count the opportunity')
        seen.add(identity)
        rows.append(review_purchase(item['case'], item['baseline_quote_id']))
    if not rows:
        raise ValueError('At least one purchase is required')
    return {'version': 'purchase-review-1.0', 'items': rows,
        'modeled_purchase_cash_difference': str(money(sum((Decimal(r['modeled_purchase_cash_difference']) for r in rows), Decimal(0)))),
        'verified_realized_savings': '0.00',
        'quote_comparisons': sum(r['action'] == 'compare_quote' for r in rows),
        'needs_new_quote': sum(r['action'] in {'negotiate', 'refresh_baseline'} for r in rows),
        'scope': 'Independent case reviews; shared inventory, supplier capacity and dated funding require the portfolio solver.'}
