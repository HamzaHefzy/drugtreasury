"""Exact bounded purchasing allocation across a fixed clinical schedule.

Consumes whole saleable packages. An opened package is dedicated to one case;
rounding waste is fully costed. No cross-patient open-vial reuse is assumed.
"""
from datetime import date
from decimal import Decimal, ROUND_CEILING
from functools import lru_cache
from .arithmetic import money, ndc, number


def integer(value, positive=False):
    result=number(value,positive)
    if result!=result.to_integral_value():
        raise ValueError('Whole package count required')
    return int(result)


def cents(value):
    return int(money(value)*100)


def amount(value):
    return f'{Decimal(value)/100:.2f}'


class SearchLimit(Exception):
    pass


def plan_portfolio(request):
    """Find a minimum-economic-cost plan covering EVERY scheduled treatment.

    Shares quoted supply, unopened inventory, and one purchase-cash budget.
    Returns an optimal plan only when exhaustive bounded search completes.
    No partial schedule, automatic order placement, or therapy changes.
    """
    decision=date.fromisoformat(request['decision_date'])
    budget=cents(request['capital_limit'])
    max_states=integer(request.get('max_states','50000'),True)
    if max_states>100000:raise ValueError('max_states cannot exceed 100000')
    raw_cases=request['cases'];raw_quotes=request['quotes'];raw_lots=request.get('inventory',[])
    if not 1<=len(raw_cases)<=12 or len(raw_quotes)+len(raw_lots)>20:
        raise ValueError('Planner supports 1-12 cases and at most 20 resources per run')
    cases=[];case_ids=set();resources=[];resource_ids=set();excluded=[]
    for item in raw_cases:
        identity=item['case_id']
        if not identity or identity in case_ids:raise ValueError('Duplicate/empty case ID')
        case_ids.add(identity)
        service=date.fromisoformat(item['service_date'])
        if service<decision:raise ValueError('Service precedes decision')
        unit=number(item['units_per_package'],True)
        used=number(item['consumed_units'],True);billed=number(item['billable_units'],True)
        if billed>used:raise ValueError('Billed units exceed consumed units')
        needed=int((used/unit).to_integral_value(rounding=ROUND_CEILING))
        if needed>32:raise ValueError('At most 32 required packages per case')
        rate=number(item['net_collectible_per_unit'])
        downside=number(item['downside_net_collectible_per_unit'])
        if downside>rate:raise ValueError('Downside exceeds base collectible')
        finance={'annual_cost_of_capital','base_capital_days','downside_capital_days'}
        present=finance.intersection(item)
        if present and present!=finance:raise ValueError('Incomplete financing assumptions')
        annual=number(item.get('annual_cost_of_capital','0'))
        days=number(item.get('base_capital_days','0'));stress_days=number(item.get('downside_capital_days','0'))
        if annual>1 or stress_days<days:raise ValueError('Invalid financing assumptions')
        cases.append({'case_id':identity,'service_date':service,'ndc':ndc(item['ndc']),
            'units_per_package':unit,'needed':needed,'used':used,'billed':billed,
            'base':cents(rate*billed),'downside':cents(downside*billed),
            'minimum':cents(item['minimum_contribution']),'annual':annual,'days':days,'stress_days':stress_days})
    for kind,items in [('quote',raw_quotes),('inventory',raw_lots)]:
        for item in items:
            identity=item['quote_id'] if kind=='quote' else item['lot_id']
            key=kind+':'+identity
            if not identity or key in resource_ids:raise ValueError('Duplicate/empty resource ID')
            resource_ids.add(key)
            capacity=integer(item['available_packages'] if kind=='quote' else item['packages'])
            available=date.fromisoformat(item['available_date'])
            expiry=date.fromisoformat(item['expiry_date']) if item.get('expiry_date') else None
            if expiry is not None and expiry<available:raise ValueError('Expiry precedes availability')
            if kind=='quote':
                quoted=date.fromisoformat(item['quoted_date']);valid=date.fromisoformat(item['valid_through'])
                if valid<quoted or available<quoted:raise ValueError('Invalid quote interval')
                if quoted>decision or valid<decision:
                    excluded.append({'resource_id':key,'reason':'future_or_expired_quote'});continue
            else:
                if available>decision:raise ValueError('Inventory not received at decision time')
            resources.append({'id':key,'ndc':ndc(item['ndc']),'units_per_package':number(item['units_per_package'],True),
                'capacity':capacity,'cost':cents(item['landed_cost_per_package'] if kind=='quote' else item['cost_per_package']),
                'purchase':kind=='quote','available':available,'expiry':expiry})
    resources.sort(key=lambda r:r['id'])
    cases.sort(key=lambda c:(c['service_date'],c['case_id']))
    compatible=[]
    for case in cases:
        compatible.append([i for i,r in enumerate(resources) if r['ndc']==case['ndc'] and
            r['units_per_package']==case['units_per_package'] and r['available']<=case['service_date'] and
            (r['expiry'] is None or r['expiry']>=case['service_date'])])
    funding=None
    if 'funding' in request:
        from .funding import FundingConstraint
        funding=FundingConstraint(request,cases,resources)
    states=0;options_examined=0

    def distributions(indices, capacities, demand):
        # Explicit operation budget also bounds option enumeration within one state.
        nonlocal options_examined
        picked=[0]*len(resources)
        def walk(pos,left):
            nonlocal options_examined
            options_examined+=1
            if options_examined>max_states*20:raise SearchLimit()
            if left==0:
                yield tuple(picked);return
            if pos==len(indices):return
            if sum(capacities[i] for i in indices[pos:])<left:return
            i=indices[pos]
            for qty in range(min(left,capacities[i]),-1,-1):
                picked[i]=qty
                yield from walk(pos+1,left-qty)
            picked[i]=0
        yield from walk(0,demand)

    @lru_cache(maxsize=None)
    def solve(position,capacities,cash_remaining):
        nonlocal states
        states+=1
        if states>max_states:raise SearchLimit()
        if funding and not funding.feasible(capacities):
            funding.pruned_options+=1
            return None
        if position==len(cases):return (0,0,())
        case=cases[position];best=None
        for allocation in distributions(compatible[position],capacities,case['needed']):
            cost=sum(q*r['cost'] for q,r in zip(allocation,resources))
            cash=sum(q*r['cost'] for q,r in zip(allocation,resources) if r['purchase'])
            if cash>cash_remaining:continue
            financing=cents(Decimal(cash)/100*case['annual']*case['days']/Decimal(365))
            stress_financing=cents(Decimal(cash)/100*case['annual']*case['stress_days']/Decimal(365))
            if case['base']-cost-financing<case['minimum'] or case['downside']-cost-stress_financing<case['minimum']:
                continue
            remaining=tuple(capacities[i]-q for i,q in enumerate(allocation))
            suffix=solve(position+1,remaining,cash_remaining-cash)
            if suffix is None:continue
            candidate=(cost+financing+suffix[0],cash+suffix[1],(allocation,)+suffix[2])
            if best is None or candidate<best:best=candidate
        return best
    common={'algorithm_version':'portfolio-exact-1.1' if funding else 'portfolio-exact-1.0','scheduled_cases':len(cases),
        'capital_limit':amount(budget),'excluded_resources':excluded,
        'package_policy':'Whole packages dedicated to a single case; excess units costed as waste.',
        'no_clinical_schedule_changes':True}
    if funding:common['dated_funding_constraints']=True
    try:solution=solve(0,tuple(r['capacity'] for r in resources),budget)
    except SearchLimit:
        return {**common,'status':'search_limit_reached','optimal':False,'plan':None,'states_explored':states,
                'action':'Narrow the horizon or use an independently validated external solver; no partial plan is recommended.'}
    if solution is None:
        return {**common,'status':'manual_review','optimal':False,'plan':None,'states_explored':states,
            'action':'No plan covers every case within supply, timing, capital, downside-margin and any supplied dated-funding constraints. Review purchasing assumptions; do not alter treatment from this output.'}
    plan=[]
    for case,allocation in zip(cases,solution[2]):
        cost=sum(q*r['cost'] for q,r in zip(allocation,resources))
        cash=sum(q*r['cost'] for q,r in zip(allocation,resources) if r['purchase'])
        finance=cents(Decimal(cash)/100*case['annual']*case['days']/Decimal(365))
        stress_finance=cents(Decimal(cash)/100*case['annual']*case['stress_days']/Decimal(365))
        plan.append({'case_id':case['case_id'],'service_date':case['service_date'].isoformat(),
            'allocations':[{'resource_id':r['id'],'packages':q,'cost':amount(q*r['cost'])} for q,r in zip(allocation,resources) if q],
            'required_packages':case['needed'],'package_rounding_waste_units':str(case['needed']*case['units_per_package']-case['used']),
            'acquisition_cost':amount(cost),'purchase_cash':amount(cash),'financing_cost':amount(finance),
            'base_economic_contribution':amount(case['base']-cost-finance),
            'downside_economic_contribution':amount(case['downside']-cost-stress_finance)})
    funding_result={'funding':funding.report(cases,solution[2])} if funding else {}
    return {**common,**funding_result,'status':'optimal','optimal':True,'plan':plan,'states_explored':states,
        'total_economic_cost':amount(solution[0]),'purchase_cash':amount(solution[1]),
        'capital_remaining':amount(budget-solution[1]),
        'base_economic_contribution':amount(sum(c['base'] for c in cases)-solution[0])}
