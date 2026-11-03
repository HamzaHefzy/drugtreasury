"""Portable pilot operations shared by API and browser; no automatic transactions."""
from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from .algorithm import evaluate
from .arithmetic import number, ndc
from .opportunities import review_purchase

def amount(value):return str(value.quantize(Decimal('.01'),rounding=ROUND_HALF_UP))

def stock_position(request):
    case=deepcopy(request['case']);position=request['position']
    if ndc(position['ndc'])!=ndc(case['ndc']):raise ValueError('Stock product differs from selected NDC')
    counted=date.fromisoformat(position['counted_on'])
    if counted>date.fromisoformat(case['decision_date']):raise ValueError('Stock count was not available on the decision date')
    if not position['source_reference'].strip():raise ValueError('A stock count source is required')
    # Caller provides usable, unreserved stock only, in the verified billing unit.
    units=number(position['usable_unreserved_units']);cost=number(position['cost_per_billing_unit'])
    case['available_inventory_units']=str(units);case['inventory_cost_per_unit']=str(cost)
    return {'case':case,'position':position,'stock_value':amount(units*cost),'review':review_purchase(case,request['baseline_quote_id']),
        'state':'planning_position_only','boundary':'Does not book a receipt, reserve inventory or replace the persistent invoice-backed ledger.'}

def reconcile_purchase(request):
    case=request['case'];baseline=request['baseline_quote_id'];outcome=request['outcome'];r=review_purchase(case,baseline)
    original=next(q for q in r['report']['quotes'] if q['quote_id']==baseline)
    if set(original['reasons'])-{'base_below_minimum','downside_below_minimum'}:raise ValueError('Baseline was not obtainable at decision time')
    if ndc(outcome['ndc'])!=ndc(case['ndc']):raise ValueError('Invoice product does not match selected NDC')
    if number(outcome['packages'])!=number(original['packages_to_buy']):raise ValueError('Invoice quantity differs; reconcile the comparable basket before attribution')
    if outcome['baseline_was_intended'] is not True:raise ValueError('An intended baseline must be recorded before the recommendation')
    before=datetime.fromisoformat(outcome['baseline_recorded_at'].replace('Z','+00:00'));reviewed=datetime.fromisoformat(outcome['review_recorded_at'].replace('Z','+00:00'))
    if before.tzinfo is None or reviewed.tzinfo is None or before>=reviewed:raise ValueError('Baseline must predate review, with timezone evidence')
    if reviewed.date()!=date.fromisoformat(case['decision_date']):raise ValueError('Review timestamp differs from decision date')
    ordered=date.fromisoformat(outcome['ordered_on']);invoiced=date.fromisoformat(outcome['invoiced_on'])
    if not date.fromisoformat(case['decision_date'])<=ordered<=date.fromisoformat(case['service_date']) or invoiced<ordered:raise ValueError('Invalid execution or invoice dates')
    if not outcome['invoice_reference'].strip():raise ValueError('Invoice reference required')
    cost=number(outcome['all_in_invoice_total']);credits=number(outcome['confirmed_credits'])
    if credits>cost:raise ValueError('Credits exceed invoice; reconcile the net obligation first')
    net=cost-credits+number(outcome['lost_baseline_rebates'])
    difference=number(original['purchase_cash'])-net
    labor=number(outcome['extra_staff_minutes'])/60*number(outcome['loaded_hourly_cost'])
    complete=outcome['rebates_and_fees_final'] is True
    return {'case_id':case['case_id'],'data_type':'operator_entered_evidence','state':'recorded_final' if complete else 'provisional',
        'comparable_baseline_cash':original['purchase_cash'],'actual_net_cost':amount(net),
        'purchase_cost_difference':amount(difference),'incremental_staff_cost':amount(labor),'net_recorded_benefit':amount(difference-labor),
        'invoice_reference':outcome['invoice_reference'],'source_input_sha256':r['input_sha256'],
        'verified_by_system':False,'collected_cash_savings_claim':False,
        'boundary':'Arithmetic on entered evidence; underlying invoice, baseline intent, eligibility and final rebates need human verification. Not collected cash or causal proof.'}

def reconcile_payment(request):
    charge=number(request['charge']);payer=number(request['payer_reported_cash']);patient=number(request['patient_reported_cash']);receivable=number(request['remaining_receivable']);adjustment=number(request['contractual_adjustment']);cost=number(request['drug_cost'])
    imbalance=charge-payer-patient-receivable-adjustment
    return {'charge':amount(charge),'reported_cash':amount(payer+patient),'remaining_receivable':amount(receivable),'contractual_adjustment':amount(adjustment),
        'imbalance':amount(imbalance),'balanced':imbalance==0,'reported_cash_less_drug_cost':amount(payer+patient-cost),'bank_confirmed':False,
        'state':'balanced_report' if imbalance==0 else 'manual_review','boundary':'A reconciliation worksheet, not a posted remittance. Receivables and adjustments are not savings.'}


def import_quotes(request):
    import csv
    import io
    fields=['case_id','quote_id','supplier','ndc','quoted_date','valid_through','available_date','available_packages','landed_cost_per_package']
    text=request['csv']
    if not isinstance(text,str) or len(text.encode())>100000:raise ValueError('Quote CSV must be at most 100 KB')
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')))
    if reader.fieldnames!=fields:raise ValueError('Quote CSV columns must match the downloaded template exactly')
    cases=deepcopy(request['cases']);lookup={c['case_id']:c for c in cases}
    if len(lookup)!=len(cases):raise ValueError('Duplicate selected case')
    count=0
    for row in reader:
        if None in row or any(v is None or not v.strip() for v in row.values()):raise ValueError('Incomplete quote CSV row')
        row={k:v.strip() for k,v in row.items()};identity=row.pop('case_id')
        if identity not in lookup:raise ValueError('Quote does not match an existing selected case')
        lookup[identity]['quotes'].append(row);count+=1
        if count>200:raise ValueError('At most two hundred quotes per import')
    if not count:raise ValueError('No quote rows')
    for case in cases:evaluate(case)  # Validate the entire batch before returning any changed state.
    return {'cases':cases,'imported_quotes':count,'state':'validated_planning_quotes','file_sha256':__import__('hashlib').sha256(text.encode()).hexdigest()}
