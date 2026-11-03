"""MarginGuard v1: auditable quote economics, stress testing and outcome validation.

No learned probabilities. All payment assumptions are explicit net collectible
amounts supplied by a practice's payer contract model, not inferred from CMS.
"""
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from .arithmetic import money, ndc, number

VERSION = 'marginguard-1.1'


def evaluate(case):
    """Evaluate quotes for one already selected NDC and scheduled treatment.

    Quotes use identical NDC/package UOM and include landed acquisition costs.
    Base and downside are per-billing-unit NET collectible revenue assumptions.
    Results include consumed-inventory contribution and up-front purchase cash.
    """
    decision, service = date.fromisoformat(case['decision_date']), date.fromisoformat(case['service_date'])
    if service < decision:
        raise ValueError('Decision must precede service')
    product = ndc(case['ndc'])
    units = number(case['billable_units'], True)
    consumed = number(case['consumed_units'], True)
    package_units = number(case['units_per_package'], True)
    if units > consumed:
        raise ValueError('Billable units exceed consumed units')
    on_hand = number(case['available_inventory_units'])
    on_hand_cost = number(case['inventory_cost_per_unit'])
    base_rate = number(case['net_collectible_per_unit'])
    downside_rate = number(case['downside_net_collectible_per_unit'])
    if downside_rate > base_rate:
        raise ValueError('Downside rate exceeds base rate')
    minimum = number(case['minimum_contribution'])
    capital_limit = number(case['capital_limit'])
    finance_fields={'annual_cost_of_capital','base_capital_days','downside_capital_days'}
    provided=finance_fields.intersection(case)
    if provided and provided!=finance_fields:
        raise ValueError('Provide all three financing assumptions or none')
    annual=number(case.get('annual_cost_of_capital','0'))
    base_days=number(case.get('base_capital_days','0'))
    downside_days=number(case.get('downside_capital_days','0'))
    if annual>1 or downside_days<base_days:
        raise ValueError('Invalid financing rate or downside capital duration')
    base, downside = money(base_rate*units), money(downside_rate*units)
    used_on_hand = min(on_hand, consumed)
    needed = consumed-used_on_hand
    packages = (needed/package_units).to_integral_value(rounding=ROUND_CEILING)
    # Exact cent-denominated offer ceiling. Use the same rounding and financing
    # as the quote evaluation; an algebraic unrounded threshold can be wrong by a cent.
    def financial_fit(cents):
        candidate=Decimal(cents)/100
        cost=money(used_on_hand*on_hand_cost+needed*candidate/package_units)
        cash=money(packages*candidate)
        finance=money(cash*annual*base_days/Decimal(365))
        stress_finance=money(cash*annual*downside_days/Decimal(365))
        return cash<=capital_limit and base-cost-finance>=minimum and downside-cost-stress_finance>=minimum
    ceiling=None
    if not packages:
        ceiling_status='no_incremental_purchase'
    elif not financial_fit(0):
        ceiling_status='no_price_meets_floors'
    else:
        low=0;high=int((capital_limit*100/packages).to_integral_value(rounding=ROUND_FLOOR))
        while low<high:
            middle=(low+high+1)//2
            if financial_fit(middle):low=middle
            else:high=middle-1
        ceiling=str(money(Decimal(low)/100));ceiling_status='cent_exact_ceiling'
    price_limit={'status':ceiling_status,'max_landed_cost_per_package':ceiling,
        'increment':'0.01','scope':'Financial floors and purchase cash only; availability and unit evidence remain separate checks.',
        'minimum_contribution':str(minimum),'includes_financing':bool(provided)}
    seen, rows = set(), []
    for quote in case['quotes']:
        quote_id = quote['quote_id']
        if not quote_id or quote_id in seen:
            raise ValueError('Quote IDs must be nonempty and unique')
        seen.add(quote_id)
        if ndc(quote['ndc']) != product:
            raise ValueError('Quote product differs from selected NDC')
        quoted = date.fromisoformat(quote['quoted_date'])
        expires = date.fromisoformat(quote['valid_through'])
        available = date.fromisoformat(quote['available_date'])
        if expires < quoted or available < quoted:
            raise ValueError('Invalid quote dates')
        package_cost = number(quote['landed_cost_per_package'])
        cost = money(used_on_hand*on_hand_cost + needed*package_cost/package_units)
        outlay = money(packages*package_cost)
        contribution, stressed = base-cost, downside-cost
        financing=money(outlay*annual*base_days/Decimal(365))
        downside_financing=money(outlay*annual*downside_days/Decimal(365))
        economic=contribution-financing
        downside_economic=stressed-downside_financing
        reasons = []
        if quoted > decision: reasons.append('quote_not_known_at_decision')
        if expires < decision: reasons.append('quote_expired')
        if available > service: reasons.append('arrives_after_service')
        if number(quote['available_packages']) < packages: reasons.append('insufficient_supply')
        if outlay > capital_limit: reasons.append('exceeds_capital_limit')
        if economic < minimum: reasons.append('base_below_minimum')
        if downside_economic < minimum: reasons.append('downside_below_minimum')
        rows.append({'quote_id':quote_id,'supplier':quote['supplier'], 'eligible':not reasons,
                     'reasons':reasons,'price_headroom_per_package':str((Decimal(ceiling)-package_cost).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)) if ceiling is not None else None,'packages_to_buy':str(packages), 'purchase_cash':str(outlay),
                     'consumed_inventory_cost':str(cost), 'base_collectible':str(base),
                     'downside_collectible':str(downside), 'base_contribution':str(contribution),
                     'downside_contribution':str(stressed), 'financing_cost':str(financing),
                     'downside_financing_cost':str(downside_financing),
                     'base_economic_contribution':str(economic),
                     'downside_economic_contribution':str(downside_economic),
                     'unallocated_purchase_units':str(packages*package_units-needed)})
    if not rows:
        raise ValueError('At least one quote required')
    eligible = sorted((r for r in rows if r['eligible']),
                      key=lambda r:(Decimal(r['consumed_inventory_cost'])+Decimal(r['financing_cost']),Decimal(r['purchase_cash']),r['quote_id']))
    obtainable=sorted((r for r in rows if set(r['reasons']) <= {'base_below_minimum','downside_below_minimum'}),
                      key=lambda r:(Decimal(r['consumed_inventory_cost'])+Decimal(r['financing_cost']),Decimal(r['purchase_cash']),r['quote_id']))
    return {'best_obtainable_quote_id':obtainable[0]['quote_id'] if obtainable else None,
            'algorithm_version':VERSION,'purchase_price_limit':price_limit, 'case_id':case['case_id'],
            'decision_date':case['decision_date'],'service_date':case['service_date'],'ndc':product,
            'decision':'eligible_quote' if eligible else 'manual_review',
            'recommended_quote_id':eligible[0]['quote_id'] if eligible else None,
            'quotes':rows, 'assumptions':{'net_collectible_per_unit':str(base_rate),
            'downside_net_collectible_per_unit':str(downside_rate),
            'minimum_contribution':str(minimum), 'capital_limit':str(capital_limit),
            'annual_cost_of_capital':str(annual),'base_capital_days':str(base_days),
            'downside_capital_days':str(downside_days),'financing_explicitly_supplied':bool(provided)}}


def backtest(records):
    """Score point-in-time forecasts for observed supplier choices, not hypothetical savings.

    Each record contains pre-treatment case inputs, observed quote ID, and actual
    consumed cost / collected revenue as of a stated outcome date. Incomplete
    collection outcomes are rejected. Synthetic data validates mechanics only.
    """
    if not records:
        raise ValueError('At least one outcome required')
    rows, seen = [], set()
    for record in records:
        case = record['case']
        if case['case_id'] in seen:
            raise ValueError('Duplicate outcome case')
        seen.add(case['case_id'])
        if record['collections_complete'] is not True:
            raise ValueError('Outcome collections must be complete')
        if date.fromisoformat(record['outcome_date']) < date.fromisoformat(case['service_date']):
            raise ValueError('Outcome precedes treatment')
        forecast = evaluate(case)
        candidates = [q for q in forecast['quotes'] if q['quote_id']==record['observed_quote_id']]
        if len(candidates)!=1:
            raise ValueError('Observed quote missing from decision-time inputs')
        q = candidates[0]
        if 'quote_not_known_at_decision' in q['reasons']:
            raise ValueError('Future quote leaks into backtest')
        actual_cost = money(record['actual_consumed_cost'])
        actual_cash = money(record['actual_collected_revenue'])
        actual = actual_cash-actual_cost
        predicted = Decimal(q['base_contribution'])
        baseline = money(number(record['cms_payment_limit'])*number(case['billable_units']))-Decimal(q['consumed_inventory_cost'])
        rows.append({'case_id':case['case_id'],'predicted_contribution':str(predicted),
                     'actual_contribution':str(actual),'absolute_error':str(abs(predicted-actual)),
                     'cms_baseline_absolute_error':str(abs(baseline-actual)),
                     'predicted_underwater':predicted<0,'actual_underwater':actual<0,
                     'recommendation':forecast['recommended_quote_id'],
                     'observed_quote_id':record['observed_quote_id']})
    count = Decimal(len(rows))
    tp=sum(r['predicted_underwater'] and r['actual_underwater'] for r in rows)
    fp=sum(r['predicted_underwater'] and not r['actual_underwater'] for r in rows)
    fn=sum(not r['predicted_underwater'] and r['actual_underwater'] for r in rows)
    return {'algorithm_version':VERSION,'cases':len(rows),
            'margin_mae':str(money(sum((Decimal(r['absolute_error']) for r in rows),Decimal(0))/count)),
            'cms_baseline_mae':str(money(sum((Decimal(r['cms_baseline_absolute_error']) for r in rows),Decimal(0))/count)),
            'underwater_precision':str(Decimal(tp)/Decimal(tp+fp)) if tp+fp else None,
            'underwater_recall':str(Decimal(tp)/Decimal(tp+fn)) if tp+fn else None,
            'rows':rows}


def evaluate_published_cms(ledger, case):
    """Use the published service-quarter price instead of forecasting known rates.

    Explicit collection fractions remain assumptions, not CMS payment rules.
    Caller supplies verified publication dates for BOTH referenced source files.
    """
    decision=date.fromisoformat(case['decision_date'])
    for field in ('price_published_date','mapping_published_date'):
        if date.fromisoformat(case[field])>decision:
            raise ValueError('CMS source was not published at decision time')
    mapping=ledger.lookup('mappings','ndc',ndc(case['ndc']),case['service_date'],case.get('mapping_source_id'))
    price=ledger.lookup('prices','hcpcs',mapping['hcpcs'],case['service_date'],case.get('price_source_id'))
    if number(case['units_per_package'],True)!=number(mapping['units_per_package'],True):
        raise ValueError('Package conversion disagrees with CMS crosswalk')
    base_fraction=number(case['collection_fraction'])
    downside_fraction=number(case['downside_collection_fraction'])
    if base_fraction>1 or downside_fraction>base_fraction:
        raise ValueError('Collection fractions require 0 <= downside <= base <= 1')
    benchmark=number(price['payment_limit'],True)
    derived={**case,'net_collectible_per_unit':str(benchmark*base_fraction),
             'downside_net_collectible_per_unit':str(benchmark*downside_fraction)}
    report=evaluate(derived)
    report.update(benchmark_basis='published_service_quarter_CMS_limit',hcpcs=mapping['hcpcs'],
                  cms_payment_limit=str(benchmark),
                  source_evidence={'price_source_id':price['source_id'],'price_sha256':price['sha256'],
                      'price_origin':price['origin'],'mapping_source_id':mapping['source_id'],
                      'mapping_sha256':mapping['sha256'],'mapping_origin':mapping['origin'],
                      'price_published_date':case['price_published_date'],
                      'mapping_published_date':case['mapping_published_date'],
                      'publication_dates_supplied_by_operator':True},
                  collection_assumptions={'base_fraction':str(base_fraction),'downside_fraction':str(downside_fraction)})
    return report
