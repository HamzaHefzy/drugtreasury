"""Procedure economics for a physician-selected treatment, not a care decision."""
from datetime import date
from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from .arithmetic import number, ndc
from .supplier import digest, text, integer, forecast

VERSION = 'procedure-economics-1.0'
CENT = Decimal('.01')


def cash(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def estimate(request):
    required = {'procedure_id', 'decision_date', 'service_date', 'ndc', 'units_required',
                'units_per_package', 'on_hand_units', 'on_hand_cost_per_unit', 'stock_evidence',
                'pricing', 'collections', 'costs', 'funding', 'minimum_profit', 'evidence_type'}
    if not isinstance(request, dict) or set(request) != required:
        raise ValueError('Procedure request fields do not match schema')
    identity = text(request['procedure_id']); product = ndc(request['ndc'])
    decision = date.fromisoformat(request['decision_date']); service = date.fromisoformat(request['service_date'])
    if service < decision:
        raise ValueError('Service cannot precede the financial decision')
    if request['evidence_type'] not in ('synthetic', 'real'):
        raise ValueError('Label procedure inputs real or synthetic')
    units = number(request['units_required'], True); size = number(request['units_per_package'], True)
    stock = min(units, number(request['on_hand_units']))
    stock_cost = cash(stock * number(request['on_hand_cost_per_unit']))
    packages = int(((units - stock) / size).to_integral_value(rounding=ROUND_CEILING))
    waste = Decimal(packages) * size - (units - stock)
    stock_evidence=request['stock_evidence']
    if not isinstance(stock_evidence,dict) or set(stock_evidence)!={'counted_on','source_reference'}:
        raise ValueError('Document the usable stock count date and cost source')
    text(stock_evidence['source_reference'])
    if date.fromisoformat(stock_evidence['counted_on'])>decision:
        raise ValueError('Stock count cannot be from after the decision')
    pricing = request['pricing']; source = text(pricing['source_reference'])
    reasons = []; prediction = None; quote_checks_passed = False
    if packages == 0:
        base_price=down_price=Decimal(0)
        source=text(stock_evidence['source_reference'])
        quote_checks_passed=True
    elif pricing['kind'] == 'firm_quote':
        if set(pricing) != {'kind', 'source_reference', 'ndc', 'units_per_package', 'price_per_package', 'quoted_on', 'valid_through', 'delivery_on', 'available_packages'}:
            raise ValueError('Firm quote fields do not match schema')
        base_price = number(pricing['price_per_package'], True)
        down_price = base_price
        if ndc(pricing['ndc']) != product or number(pricing['units_per_package'], True) != size:
            raise ValueError('Firm quote must match the exact NDC and package')
        quoted = date.fromisoformat(pricing['quoted_on']); valid = date.fromisoformat(pricing['valid_through'])
        if valid < quoted:
            raise ValueError('Quote expiry precedes quote date')
        if not quoted <= decision <= valid:
            reasons.append('quote_not_current_on_decision_date')
        delivery=date.fromisoformat(pricing['delivery_on'])
        if delivery < decision:
            reasons.append('promised_delivery_precedes_decision')
        if delivery > service:
            reasons.append('delivery_after_service')
        if integer(pricing['available_packages']) < packages:
            reasons.append('insufficient_quoted_supply')
        quote_checks_passed = not reasons
    elif pricing['kind'] == 'supplier_forecast':
        if set(pricing) != {'kind', 'source_reference', 'request'}:
            raise ValueError('Forecast pricing requires its reproducible original request')
        prediction = forecast(pricing['request'])
        if prediction['context']['ndc'] != product or number(prediction['context']['units_per_package']) != size:
            raise ValueError('Forecast must match the procedure NDC and package')
        if prediction['decision_at'][:10] != decision.isoformat() or date.fromisoformat(prediction['target_date']) > service:
            raise ValueError('Forecast timing must match the procedure decision and precede service')
        if int(prediction['packages']) != packages:
            raise ValueError('Forecast quantity must match the whole-package requirement')
        if prediction['data_type'] not in (request['evidence_type'], 'unavailable'):
            raise ValueError('Do not mix synthetic forecasts with real procedure inputs')
        reasons.append('forecast_is_not_a_firm_offer')
        if prediction['prediction'] is None or prediction.get('range_high') is None:
            return {'version': VERSION, 'procedure_id': identity, 'status': 'needs_price_evidence',
                    'operational_approval': False, 'reasons': reasons + [prediction['status']],
                    'supplier_forecast': prediction, 'input_sha256': digest(request), 'base': None, 'downside': None}
        base_price = number(prediction['prediction'], True); down_price = number(prediction['range_high'], True)
    else:
        raise ValueError('Pricing must be a firm quote or a reproducible supplier forecast')
    collections = request['collections']; costs = request['costs']; funding = request['funding']
    if set(collections) != {'base_drug_cash', 'downside_drug_cash', 'base_administration_cash', 'downside_administration_cash', 'source_reference'}:
        raise ValueError('Document net collectible drug and administration cash in both scenarios')
    if set(costs) != {'staff_minutes', 'loaded_hourly_cost', 'supplies', 'other_variable_cost', 'allocated_overhead', 'source_reference'}:
        raise ValueError('Document staff, supplies, variable costs and allocated overhead')
    if set(funding) != {'annual_rate', 'base_gap_days', 'downside_gap_days', 'available_cash', 'minimum_reserve', 'source_reference'}:
        raise ValueError('Document cash, reserve and financing assumptions')
    for obj in (collections, costs, funding):text(obj['source_reference'])
    amounts = {k: cash(number(v)) for k, v in collections.items() if k != 'source_reference'}
    if any(amounts['downside_' + kind + '_cash'] > amounts['base_' + kind + '_cash'] for kind in ('drug', 'administration')):
        raise ValueError('Downside collections cannot exceed base collections')
    staff = cash(number(costs['staff_minutes']) / 60 * number(costs['loaded_hourly_cost']))
    supplies = cash(number(costs['supplies'])); other = cash(number(costs['other_variable_cost']))
    overhead = cash(number(costs['allocated_overhead'])); rate = number(funding['annual_rate'])
    if rate > 1:
        raise ValueError('Annual financing rate must be a fraction no greater than 1')
    days = {s: integer(funding[s + '_gap_days']) for s in ('base', 'downside')}
    if days['downside'] < days['base'] or days['downside'] > 3650:
        raise ValueError('Downside cash gap must be at least base, at most 3650 days')
    floor = cash(number(request['minimum_profit']))
    available = cash(number(funding['available_cash'])); reserve = cash(number(funding['minimum_reserve']))

    def scenario(price, name):
        acquisition = cash(price * packages)
        financing = cash(acquisition * rate * days[name] / 365)
        revenue = amounts[name + '_drug_cash'] + amounts[name + '_administration_cash']
        direct = cash(revenue - acquisition - stock_cost - staff - supplies - other - financing)
        profit = cash(direct - overhead)
        immediate = acquisition + staff + supplies + other
        shortfall = max(Decimal(0), cash(immediate + reserve - available))
        return {'net_collectible': str(revenue), 'price_per_package': str(cash(price)),
                'purchase_cash': str(acquisition), 'on_hand_cost': str(stock_cost),
                'staff_cost': str(staff), 'supplies': str(supplies), 'other_variable_cost': str(other),
                'financing_cost': str(financing), 'direct_contribution': str(direct),
                'allocated_overhead': str(overhead), 'fully_loaded_profit': str(profit),
                'immediate_cash_requirement': str(immediate), 'cash_shortfall': str(shortfall),
                'meets_profit_floor': profit >= floor, 'meets_cash_reserve': shortfall == 0}

    base = scenario(base_price, 'base'); downside = scenario(down_price, 'downside')
    if not base['meets_profit_floor']:reasons.append('base_profit_below_floor')
    if not downside['meets_profit_floor']:reasons.append('downside_profit_below_floor')
    if not base['meets_cash_reserve'] or not downside['meets_cash_reserve']:reasons.append('cash_reserve_shortfall')
    # A conditional ceiling for a price locked in both scenarios; cent-exact boundary.
    def feasible(price):
        return all(scenario(price, s)['meets_profit_floor'] and scenario(price, s)['meets_cash_reserve'] for s in ('base', 'downside'))
    ceiling = None
    if packages and feasible(Decimal(0)):
        # Revenue bounds the highest profitable positive acquisition price.
        hi = int((amounts['base_drug_cash'] + amounts['base_administration_cash']) * 100 / packages) + 1
        lo = 0
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if feasible(Decimal(mid) / 100):lo = mid
            else:hi = mid - 1
        ceiling = str(cash(Decimal(lo) / 100))
    financial_pass = all(r['meets_profit_floor'] and r['meets_cash_reserve'] for r in (base, downside))
    status = ('illustrative_forecast_only' if prediction else
              'financial_assumptions_pass' if financial_pass and quote_checks_passed else 'financial_review_required')
    return {'version': VERSION, 'procedure_id': identity, 'ndc': product, 'status': status,
            'evidence_type': request['evidence_type'], 'operational_approval': False,
            'purchase_required': packages > 0, 'price_basis':'on_hand_inventory' if packages==0 else pricing['kind'],
            'financial_checks_pass': financial_pass, 'quote_checks_pass': quote_checks_passed,
            'reasons': reasons, 'packages_to_buy': str(packages), 'on_hand_units_used': str(stock),
            'unused_purchased_units_costed': str(waste), 'base': base, 'downside': downside,
            'max_locked_price_per_package': ceiling, 'price_source': source,
            'supplier_forecast': prediction, 'input_sha256': digest(request),
            'limitations': ['Net collections are supplied assumptions, not billed charges or payment promises.',
                            'Full purchased packages are charged to this procedure; no future waste recovery is assumed.',
                            'Cash screen assumes acquisition and direct operating costs paid before any collection; use the dated cash planner for payment terms.',
                            'Allocated overhead is shown separately; allocation does not make fixed cost avoidable.',
                            'Clinical appropriateness, coding, coverage, authorization and actual payment require practice review.']}
