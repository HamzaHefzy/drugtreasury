"""Exact dated funding constraints for the shared purchasing solver.

Collections for the complete fixed schedule are an optimistic prefix bound.
Unassigned purchases only add cash outflows, so violating this bound is safe
for pruning. At a complete plan the bound is the actual supplied projection.
"""
from bisect import bisect_right
from datetime import date
from decimal import Decimal
from hashlib import sha256
import json
from .treasury import cash_calendar, amount, cents


def event_id(kind,*parts):
    return 'portfolio:'+kind+':'+sha256(json.dumps(parts,separators=(',',':')).encode()).hexdigest()


class FundingConstraint:
    def __init__(self,request,cases,resources):
        supplied=request['funding']
        # Validate the existing calendar before adding any generated events.
        cash_calendar(supplied)
        if supplied['start_date']!=request['decision_date']:
            raise ValueError('Funding calendar must start on the decision date')
        self.start=date.fromisoformat(supplied['start_date']);self.end=date.fromisoformat(supplied['end_date'])
        self.resources=resources;self.initial=tuple(r['capacity'] for r in resources)
        self.due={};self.terms={};self.pruned_options=0
        raw_quotes={q['quote_id']:q for q in request['quotes']}
        raw_cases={c['case_id']:c for c in request['cases']}
        planned_ids=set(raw_cases)
        if any(r['case_id'] in planned_ids for r in supplied['receipts']):
            raise ValueError('Existing receipts duplicate a planned case; case collections are derived once by the solver')
        for i,r in enumerate(resources):
            if not r['purchase']:continue
            quote=raw_quotes[r['id'][len('quote:'):]]
            due=date.fromisoformat(quote['payment_due_date'])
            terms=quote['payment_terms_source']
            if not isinstance(terms,str) or not terms.strip():raise ValueError('Supplier payment-term evidence required')
            if not self.start<=due<=self.end:
                raise ValueError('Every usable quote payment date must be inside the funding horizon')
            self.due[i]=due;self.terms[i]=terms
        self.dates=sorted(set(self.due.values()))
        receipts=[]
        for c in cases:
            raw=raw_cases[c['case_id']]
            base=date.fromisoformat(raw['base_collection_date']);stress=date.fromisoformat(raw['downside_collection_date'])
            source=raw['collection_source_reference']
            if not isinstance(source,str) or not source.strip():raise ValueError('Collection timing evidence required')
            if base<c['service_date'] or stress<base or stress>self.end:
                raise ValueError('Collections must follow service; the funding horizon must include the downside receipt date')
            receipts.append({'event_id':event_id('receipt',c['case_id']),'case_id':c['case_id'],
                'base_date':base.isoformat(),'base_expected_cash':amount(c['base']),
                'downside_date':stress.isoformat(),'downside_expected_cash':amount(c['downside']),
                'source_reference':source})
        self.calendar={**supplied,'obligations':list(supplied['obligations']),
            'receipts':list(supplied['receipts'])+receipts}
        # Existing event IDs must not collide with any potential generated debit.
        existing={e['event_id'] for e in self.calendar['obligations']+self.calendar['receipts']}
        if any(event_id('payable',c['case_id'],r['id']) in existing
               for c in cases for r in resources if r['purchase']):
            raise ValueError('Existing event identity collides with a planned payable')
        baseline=cash_calendar(self.calendar)
        credit=cents(supplied.get('committed_credit_limit','0'));reserve=cents(supplied['minimum_reserve'])
        self.capacities=[None]*(len(self.dates)+1)
        # Between purchase due dates the cumulative new payment amount is fixed.
        # Store the tightest permitted prefix outflow across BOTH scenarios.
        for scenario in ['base','downside']:
            for day in baseline[scenario]['daily']:
                prefix=bisect_right(self.dates,date.fromisoformat(day['date']))
                # Cash may be negative, unlike nonnegative amount inputs.
                permitted=int(Decimal(day['minimum_intraday_cash'])*100)+credit-reserve
                old=self.capacities[prefix]
                self.capacities[prefix]=permitted if old is None else min(old,permitted)
        self.baseline=baseline

    def feasible(self,remaining):
        payments={d:0 for d in self.dates}
        for i,d in self.due.items():payments[d]+=(self.initial[i]-remaining[i])*self.resources[i]['cost']
        if self.capacities[0] is not None and self.capacities[0]<0:return False
        cumulative=0
        for j,day in enumerate(self.dates,1):
            cumulative+=payments[day]
            if self.capacities[j] is not None and cumulative>self.capacities[j]:return False
        return True

    def report(self,cases,allocations):
        obligations=[]
        for case,allocation in zip(cases,allocations):
            for i,quantity in enumerate(allocation):
                if not quantity or i not in self.due:continue
                r=self.resources[i]
                obligations.append({'event_id':event_id('payable',case['case_id'],r['id']),
                    'case_id':case['case_id'],'due_date':self.due[i].isoformat(),
                    'outstanding_amount':amount(quantity*r['cost']),'source_reference':self.terms[i]})
        result=cash_calendar({**self.calendar,'obligations':self.calendar['obligations']+obligations})
        return {'constraint_scenarios':['base','downside'],'cash_calendar':result,
            'pruned_options':self.pruned_options,
            'scope':'Complete-schedule receipts are explicit scenarios. Existing obligations must include any unpaid on-hand stock; generated quote purchases must not also be supplied as existing obligations.',
            'financing_scope':'Existing per-case financing costs affect contribution floors; they are not automatically added as dated payables. Add separately sourced actual finance obligations when applicable.'}
