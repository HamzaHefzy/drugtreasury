"""Point-in-time empirical collection profiles and forward outcome evaluation.

Experimental: historical completed episodes can be a selected subset of claims.
Quantiles describe that subset; they are not a guarantee of future collections.
"""
import csv
import hashlib
import json
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from statistics import median
from .algorithm import evaluate
from .arithmetic import hcpcs, ndc, number, money

VERSION='collections-empirical-1.0'
FIELDS={'episode_id','payer_id','hcpcs','billing_unit','service_date','finalized_on',
        'billable_units','cms_payment_limit','payer_cash','patient_cash','collections_complete','available_on',
        'source_reference','data_type'}
LIMITATIONS=[
 'Completed episodes may exclude slow, denied or otherwise unresolved claims; selection bias remains.',
 'Empirical quantiles are scenarios, not calibrated probabilities or guaranteed coverage.',
 'Payer benefits, case mix, units, contract changes and collection policy can change the realized ratio.',
 'No prospective financial advantage is established; synthetic outcomes test mechanics only.',
 'Finalization date is not a cash-payment date and does not estimate financing duration.'
]


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def unit_label(value):
    if not isinstance(value,str) or not value.strip():raise ValueError('Explicit billing-unit description required')
    return ' '.join(value.upper().split())


def validated_episodes(records):
    if not isinstance(records,list) or len(records)>100000:raise ValueError('Provide at most 100000 episode records')
    seen=set();result=[]
    for raw in records:
        if not isinstance(raw,dict) or set(raw)!=FIELDS:raise ValueError('Episode fields must match the de-identified schema exactly')
        r=dict(raw)
        for key in ['episode_id','payer_id','source_reference']:
            if not isinstance(r[key],str) or not r[key].strip():raise ValueError('Episode identity, payer and source required')
        if r['episode_id'] in seen:raise ValueError('Duplicate episode ID would overweight a claim')
        seen.add(r['episode_id'])
        if r['data_type'] not in ('synthetic','practice_deidentified'):raise ValueError('Explicit episode data type required')
        if type(r['collections_complete']) is not bool:raise ValueError('collections_complete must be boolean')
        r['hcpcs']=hcpcs(r['hcpcs']);r['billing_unit']=unit_label(r['billing_unit'])
        service=date.fromisoformat(r['service_date']);available=date.fromisoformat(r['available_on'])
        if available<service:raise ValueError('Outcome snapshot availability precedes service')
        if r['collections_complete']:
            finalized=date.fromisoformat(r['finalized_on'])
            if finalized<service:raise ValueError('Finalization precedes service')
            if available<finalized:raise ValueError('Outcome snapshot predates finalization')
            for field in ['billable_units','cms_payment_limit','payer_cash','patient_cash']:
                r[field]=str(number(r[field],field in ['billable_units','cms_payment_limit']))
        elif r['finalized_on'] not in (None,''):
            raise ValueError('An incomplete episode cannot assert a finalization date')
        result.append(r)
    return result


def load_episodes(path):
    path=Path(path)
    if path.suffix.lower()=='.csv':
        with path.open(newline='') as f:
            reader=csv.DictReader(f)
            if len(reader.fieldnames or [])!=len(FIELDS) or set(reader.fieldnames or [])!=FIELDS:
                raise ValueError('Episode CSV headers must match the de-identified schema')
            records=[]
            for row in reader:
                if row['collections_complete'] not in ('true','false'):raise ValueError('CSV completion flag must be true or false')
                row['collections_complete']=row['collections_complete']=='true';records.append(row)
    else:records=json.loads(path.read_text())
    return validated_episodes(records)


def profile(records,payer_id,code,billing_unit,decision_date,minimum_cases='20',window_days='365',
            downside_quantile='0.10',shift_threshold='0.10'):
    """Median and nearest-rank lower quantile, same payer/code/unit only.

    Finalized strictly BEFORE the decision date; same-day closures are excluded.
    Window applies to service date, so very old claims do not appear recent merely
    because they were closed late. A recent ratio shift blocks automatic use.
    """
    if not isinstance(payer_id,str) or not payer_id.strip():raise ValueError('Payer identity required')
    cutoff=date.fromisoformat(decision_date);code=hcpcs(code);billing_unit=unit_label(billing_unit)
    minimum=number(minimum_cases,True);window=number(window_days,True)
    if minimum!=int(minimum) or not 20<=minimum<=10000:raise ValueError('minimum_cases must be a whole number from 20 to 10000')
    if window!=int(window) or not 30<=window<=1095:raise ValueError('window_days must be a whole number from 30 to 1095')
    quantile=number(downside_quantile,True);shift=number(shift_threshold,True)
    if quantile>Decimal('.5') or shift>1:raise ValueError('Invalid downside quantile or shift threshold')
    rows=validated_episodes(records);selected=[];excluded=Counter()
    lower=cutoff-timedelta(days=int(window))
    for row in rows:
        if row['payer_id']!=payer_id or row['hcpcs']!=code or row['billing_unit']!=billing_unit:
            excluded['different_payer_code_or_unit']+=1;continue
        if not row['collections_complete']:excluded['incomplete']+=1;continue
        if date.fromisoformat(row['finalized_on'])>=cutoff:excluded['not_finalized_before_decision']+=1;continue
        if date.fromisoformat(row['available_on'])>=cutoff:excluded['not_available_before_decision']+=1;continue
        if date.fromisoformat(row['service_date'])<lower:excluded['outside_service_window']+=1;continue
        selected.append(row)
    selected.sort(key=lambda r:(r['service_date'],r['finalized_on'],r['episode_id']))
    if len({r['data_type'] for r in selected})>1:raise ValueError('Synthetic and practice outcomes cannot be pooled')
    dates={r['service_date'] for r in selected}
    common={'algorithm_version':VERSION,'payer_id':payer_id,'hcpcs':code,'billing_unit':billing_unit,
        'decision_date':decision_date,'minimum_cases':int(minimum),'window_days':int(window),
        'downside_quantile':str(quantile),'shift_threshold':str(shift),
        'training_cases':len(selected),'distinct_service_dates':len(dates),'excluded':dict(sorted(excluded.items())),
        'training_episode_ids':[r['episode_id'] for r in selected],
        'training_sha256':canonical_hash(selected),'data_type':selected[0]['data_type'] if selected else None,
        'last_finalized_on':max((r['finalized_on'] for r in selected),default=None),
        'last_available_on':max((r['available_on'] for r in selected),default=None),
        'limitations':LIMITATIONS,'prospectively_validated':False,'operational_scope':'Experimental collection assumptions; no automatic order.'}
    if len(selected)<minimum or len(dates)<5:
        return {**common,'status':'insufficient_history','assumptions':None,
            'reason':'Require at least the configured completed-case count and five service dates in this exact payer/code/unit group.'}
    ratios=[(number(r['payer_cash'])+number(r['patient_cash']))/(number(r['billable_units'],True)*number(r['cms_payment_limit'],True)) for r in selected]
    recent=median(ratios[-5:]);earlier=median(ratios[:-5])
    relative=abs(recent-earlier)/earlier if earlier else (Decimal(1) if recent else Decimal(0))
    drift={'earlier_median':str(earlier),'recent_5_median':str(recent),'absolute_relative_change':str(relative)}
    if relative>shift:
        return {**common,'status':'recent_shift_review','assumptions':None,'drift':drift,
            'reason':'Recent completed collection ratios shifted beyond the configured threshold; review the payer terms and case mix.'}
    ordered=sorted(ratios);rank=int((quantile*len(ordered)).to_integral_value(rounding=ROUND_CEILING))
    assumptions={'base_cms_fraction':str(median(ordered)),'downside_cms_fraction':str(ordered[max(0,rank-1)]),
                 'downside_nearest_rank':rank,'fraction_unit':'cash / (billable HCPCS units × service-quarter CMS limit)'}
    return {**common,'status':'sufficient_history','assumptions':assumptions,'drift':drift}


def evaluate_calibrated(ledger,case,episodes,**configuration):
    """Apply a profile to a verified known service-quarter benchmark and NDC."""
    cutoff=date.fromisoformat(case['decision_date'])
    if date.fromisoformat(case['service_date'])<cutoff:raise ValueError('Service precedes decision')
    for key in ['price_published_date','mapping_published_date']:
        if date.fromisoformat(case[key])>cutoff:raise ValueError('Reference not known at decision time')
    mapping=ledger.lookup('mappings','ndc',ndc(case['ndc']),case['service_date'],case.get('mapping_source_id'))
    if mapping['hcpcs']!=hcpcs(case['hcpcs']) or number(mapping['units_per_package'],True)!=number(case['units_per_package'],True):
        raise ValueError('Case code/package differs from the service-date crosswalk')
    price=ledger.lookup('prices','hcpcs',mapping['hcpcs'],case['service_date'],case.get('price_source_id'))
    benchmark=number(price['payment_limit'],True)
    trained=profile(episodes,case['payer_id'],case['hcpcs'],case['billing_unit'],case['decision_date'],**configuration)
    evidence={'calibration':trained,'price_source_id':price['source_id'],'price_sha256':price['sha256'],'price_origin':price['origin'],
        'mapping_source_id':mapping['source_id'],'mapping_sha256':mapping['sha256'],'mapping_origin':mapping['origin'],
        'price_published_date':case['price_published_date'],'mapping_published_date':case['mapping_published_date'],
        'billing_unit_operator_supplied':case['billing_unit'],'cms_payment_limit':str(benchmark)}
    if case.get('data_type') not in ('synthetic','practice_deidentified'):raise ValueError('Case data type required')
    if trained['data_type'] is not None and case['data_type']!=trained['data_type']:
        raise ValueError('Case and training data types differ')
    if trained['status']!='sufficient_history':
        return {'case_id':case['case_id'],'decision':'manual_review','recommended_quote_id':None,'quotes':[],
            'reason':trained['reason'],'calibration_evidence':evidence,'usage_status':'shadow_test_only'}
    derived={**case,'net_collectible_per_unit':str(benchmark*number(trained['assumptions']['base_cms_fraction'])),
        'downside_net_collectible_per_unit':str(benchmark*number(trained['assumptions']['downside_cms_fraction']))}
    result=evaluate(derived);result['calibration_evidence']=evidence;result['usage_status']='shadow_test_only'
    return result


def backtest_calibrated(ledger,records,episodes,evaluation_date,**configuration):
    """Forward replay against completed observed choices; no counterfactual savings.

    Both error models use the same decision-time acquisition quote. Actual cost
    is an independently supplied invoice-backed consumed cost. Finance is not
    scored because episode finalization is not the date cash was received.
    """
    as_of=date.fromisoformat(evaluation_date)
    outcomes={r['episode_id']:r for r in validated_episodes(episodes)}
    if not records:raise ValueError('At least one validation record required')
    seen=set();seen_outcomes=set();rows=[];abstentions=[]
    for record in records:
        case=record['case'];identity=case['case_id']
        if identity in seen:raise ValueError('Duplicate validation case')
        seen.add(identity)
        if record['episode_id'] in seen_outcomes:raise ValueError('Duplicate holdout episode')
        seen_outcomes.add(record['episode_id'])
        outcome=outcomes[record['episode_id']]
        if date.fromisoformat(record['baseline_known_on'])>date.fromisoformat(case['decision_date']):raise ValueError('Baseline not known at decision time')
        if not isinstance(record['baseline_source_reference'],str) or not record['baseline_source_reference'].strip():raise ValueError('Baseline source required')
        if outcome['data_type']!=case['data_type']:raise ValueError('Holdout data type differs')
        if date.fromisoformat(case['decision_date'])>as_of:raise ValueError('Evaluation precedes the decision')
        if not outcome['collections_complete'] or date.fromisoformat(outcome['available_on'])>as_of:
            abstentions.append({'case_id':identity,'reason':'outcome_not_available_as_of'});continue
        if outcome['finalized_on']<=case['decision_date']:raise ValueError('Holdout must finalize after decision')
        if (outcome['payer_id'],outcome['hcpcs'],outcome['billing_unit'],outcome['service_date'],number(outcome['billable_units']))!=(case['payer_id'],hcpcs(case['hcpcs']),unit_label(case['billing_unit']),case['service_date'],number(case['billable_units'])):
            raise ValueError('Holdout outcome does not match the decision case')
        result=evaluate_calibrated(ledger,case,episodes,**configuration)
        if result['calibration_evidence']['calibration']['status']!='sufficient_history':
            abstentions.append({'case_id':identity,'reason':result['calibration_evidence']['calibration']['status']});continue
        if outcome['data_type']!=case['data_type']:raise ValueError('Holdout data type differs')
        quotes=[r for r in result['quotes'] if r['quote_id']==record['observed_quote_id']]
        if len(quotes)!=1:raise ValueError('Observed quote absent from decision input')
        quote=quotes[0]
        logistical=set(quote['reasons'])-{'base_below_minimum','downside_below_minimum'}
        if logistical:raise ValueError('Observed quote was not obtainable under the saved decision inputs')
        units=number(case['billable_units'],True)
        predicted=Decimal(quote['base_contribution'])
        cash=money(number(outcome['payer_cash'])+number(outcome['patient_cash']))
        actual=cash-money(record['actual_consumed_cost'])
        baseline=money(number(record['baseline_net_collectible_per_unit'])*units)-Decimal(quote['consumed_inventory_cost'])
        rows.append({'case_id':identity,'episode_id':outcome['episode_id'],'training_sha256':result['calibration_evidence']['calibration']['training_sha256'],
            'training_cases':result['calibration_evidence']['calibration']['training_cases'],
            'predicted_contribution':str(predicted),'actual_contribution':str(actual),'baseline_contribution':str(baseline),
            'absolute_error':str(abs(predicted-actual)),'baseline_absolute_error':str(abs(baseline-actual)),
            'predicted_underwater':predicted<0,'actual_underwater':actual<0,
            'below_downside_collections':cash<Decimal(quote['downside_collectible']),
            'predicted_downside_collectible':quote['downside_collectible'],'actual_collected_cash':str(cash),
            'recommended_quote_id':result['recommended_quote_id'],'observed_quote_id':record['observed_quote_id']})
    n=len(rows);tp=sum(r['predicted_underwater'] and r['actual_underwater'] for r in rows)
    fp=sum(r['predicted_underwater'] and not r['actual_underwater'] for r in rows)
    fn=sum(not r['predicted_underwater'] and r['actual_underwater'] for r in rows)
    return {'algorithm_version':VERSION,'evaluation_date':evaluation_date,'usage_status':'shadow_test_only','validation_scope':'Forward replay; all input dates and unit descriptions are operator supplied.',
        'submitted_cases':len(records),'scored_cases':n,'abstentions':abstentions,'rows':rows,
        'margin_mae':str(money(sum((Decimal(r['absolute_error']) for r in rows),Decimal(0))/n)) if n else None,
        'baseline_margin_mae':str(money(sum((Decimal(r['baseline_absolute_error']) for r in rows),Decimal(0))/n)) if n else None,
        'underwater_precision':str(Decimal(tp)/Decimal(tp+fp)) if tp+fp else None,
        'underwater_recall':str(Decimal(tp)/Decimal(tp+fn)) if tp+fn else None,
        'below_downside_count':sum(r['below_downside_collections'] for r in rows),
        'limitations':LIMITATIONS,'counterfactual_savings_claim':False,'prospectively_validated':False}
