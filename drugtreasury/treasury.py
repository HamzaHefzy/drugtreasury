"""Dated purchase obligations and collection scenarios; no bank or credit actions."""
import hashlib
import json
from datetime import date,timedelta
from decimal import Decimal
from .arithmetic import number,money


def cents(value):return int(money(value)*100)
def amount(value):return f'{Decimal(value)/100:.2f}'


def cash_calendar(request):
    """Conservative within-day funding needs, keeping accrual profit separate.

    Opening cash is the beginning-of-start-date bank balance. Only outstanding
    supplier amounts and remaining expected receipts belong in this projection.
    Obligations are assumed paid before same-day collections; no automatic
    financing is assumed, and receipt forecasts are not bank-confirmed cash.
    """
    required={'start_date','end_date','opening_cash','minimum_reserve','obligations','receipts'}
    if not isinstance(request,dict) or not required<=request.keys() or request.keys()-required-{'committed_credit_limit'}:
        raise ValueError('Cash calendar fields must match the documented schema')
    start=date.fromisoformat(request['start_date']);end=date.fromisoformat(request['end_date'])
    if not 0<=(end-start).days<=366:raise ValueError('Cash horizon must be 1-367 calendar dates')
    opening=cents(request['opening_cash']);reserve=cents(request['minimum_reserve']);credit=cents(request.get('committed_credit_limit','0'))
    if not isinstance(request['obligations'],list) or not isinstance(request['receipts'],list) or len(request['obligations'])+len(request['receipts'])>20000:
        raise ValueError('At most 20000 outstanding cash events per run')
    seen=set();debits={};credits={'base':{},'downside':{}};after={'obligations':[],'base_receipts':[],'downside_receipts':[]};overdue=[]
    def identity(item,fields):
        if not isinstance(item,dict) or set(item)!=fields:raise ValueError('Cash event fields must match the documented schema')
        for field in ['event_id','case_id','source_reference']:
            if not isinstance(item[field],str) or not item[field].strip():raise ValueError('Cash event identity, case and source required')
        if item['event_id'] in seen:raise ValueError('Duplicate event would double count cash')
        seen.add(item['event_id'])
    for item in request['obligations']:
        identity(item,{'event_id','case_id','due_date','outstanding_amount','source_reference'})
        due=date.fromisoformat(item['due_date']);value=cents(item['outstanding_amount'])
        event={'event_id':item['event_id'],'case_id':item['case_id'],'amount':amount(value),'source_reference':item['source_reference'],'original_due_date':item['due_date']}
        if due>end:after['obligations'].append(event);continue
        day=max(start,due)
        if due<start:overdue.append(item['event_id'])
        debits.setdefault(day,[]).append(event)
    for item in request['receipts']:
        identity(item,{'event_id','case_id','base_date','base_expected_cash','downside_date','downside_expected_cash','source_reference'})
        base_date=date.fromisoformat(item['base_date']);stress_date=date.fromisoformat(item['downside_date'])
        base=cents(item['base_expected_cash']);stress=cents(item['downside_expected_cash'])
        if base_date<start:raise ValueError('Uncollected receipt estimate is overdue; supply an updated base receipt date')
        if stress_date<base_date or stress>base:raise ValueError('Downside cash must not exceed base or arrive earlier')
        for scenario,day,value in [('base',base_date,base),('downside',stress_date,stress)]:
            event={'event_id':item['event_id'],'case_id':item['case_id'],'amount':amount(value),'source_reference':item['source_reference']}
            if day>end:after[scenario+'_receipts'].append({**event,'expected_date':day.isoformat()})
            else:credits[scenario].setdefault(day,[]).append(event)
    def project(scenario):
        balance=opening;minimum=opening;first=start.isoformat() if opening<reserve else None;peak=start.isoformat();closing_days=0;intraday_days=0;rows=[];total_out=0;total_in=0
        for offset in range((end-start).days+1):
            day=start+timedelta(days=offset)
            obligations=sorted(debits.get(day,[]),key=lambda e:e['event_id']);receipts=sorted(credits[scenario].get(day,[]),key=lambda e:e['event_id'])
            out=sum(cents(e['amount']) for e in obligations);incoming=sum(cents(e['amount']) for e in receipts)
            low=balance-out;closing=low+incoming
            if low<minimum:minimum=low;peak=day.isoformat()
            if low<reserve:
                intraday_days+=1
                if first is None:first=day.isoformat()
            if closing<reserve:closing_days+=1
            rows.append({'date':day.isoformat(),'opening_cash':amount(balance),'supplier_due':amount(out),
                'expected_collections':amount(incoming),'minimum_intraday_cash':amount(min(balance,low)),
                'closing_cash':amount(closing),'reserve_shortfall':amount(max(0,reserve-low)),
                'obligations':obligations,'receipts':receipts})
            balance=closing;total_out+=out;total_in+=incoming
        funding=max(0,reserve-minimum)
        return {'scenario':scenario,'ending_cash':amount(balance),'lowest_cash_before_funding':amount(minimum),
            'additional_funding_to_preserve_reserve':amount(funding),'unfunded_after_committed_credit':amount(max(0,funding-credit)),
            'first_funding_date':first,'peak_funding_date':peak if funding else None,
            'closing_days_below_reserve':closing_days,'intraday_days_below_reserve':intraday_days,
            'supplier_payments_in_horizon':amount(total_out),'expected_collections_in_horizon':amount(total_in),
            'cash_conservation_check':balance==opening+total_in-total_out,'daily':rows}
    # Event-order-independent input identity, retained for review/replay.
    canonical={**request,'obligations':sorted(request['obligations'],key=lambda e:e['event_id']),
        'receipts':sorted(request['receipts'],key=lambda e:e['event_id'])}
    for values in after.values():values.sort(key=lambda e:e['event_id'])
    return {'algorithm_version':'cash-calendar-1.0','start_date':start.isoformat(),'end_date':end.isoformat(),
        'opening_cash':amount(opening),'minimum_reserve':amount(reserve),'committed_credit_limit':amount(credit),
        'input_sha256':hashlib.sha256(json.dumps(canonical,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
        'base':project('base'),'downside':project('downside'),'overdue_obligations_due_at_start':sorted(overdue),
        'after_horizon':after,'assumptions':['Opening cash already includes bank activity before the start date.',
            'Only outstanding supplier amounts and remaining expected receipts are projected.',
            'Supplier obligations are paid before receipts on the same day; within-day timing is unknown.',
            'Credit is shown as a separate funding capacity; no automatic draw, interest expense or bank action is modeled.',
            'Receipt amounts and dates are operator-supplied scenarios, not guaranteed or bank-confirmed cash.']}
