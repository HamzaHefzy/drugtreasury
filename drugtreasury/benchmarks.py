"""Retrospective CMS benchmark research; not a practice-margin validation."""
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median
from .core import hcpcs, number

# An explicit initial watchlist, not a clinical substitution set.
WATCHLIST = {'J0129','J0490','J0717','J1602','J1745','J3262','J3358',
             'J9312','Q5103','Q5104','Q5109','Q5115','Q5119','Q5121','Q5123'}
MONTHS = {'january':1,'april':4,'july':7,'october':10}


def history(download_manifest):
    rows, rejected = [], []
    for source in download_manifest:
        if not source['ok']:
            raise ValueError('Missing historical download')
        if hashlib.sha256(Path(source['path']).read_bytes()).hexdigest() != source['sha256']:
            raise ValueError('Historical archive hash mismatch')
        label = source['label'].lower()
        year = int(re.search(r'20\d{2}',label).group())
        month = MONTHS[label.split()[0]]
        quarter = f'{year}-{month:02d}-01'
        with zipfile.ZipFile(source['path']) as archive:
            candidates = [f for f in archive.namelist() if f.lower().endswith('.csv') and
                          ('asp pricing' in f.lower() or 'payment limit file ' in f.lower())]
            if len(candidates) != 1:
                raise ValueError('Ambiguous historical pricing member')
            raw = archive.read(candidates[0])
        try: text=raw.decode('utf-8-sig')
        except UnicodeDecodeError: text=raw.decode('cp1252')
        records=list(csv.reader(io.StringIO(text)))
        start=next(i for i,r in enumerate(records) if 'HCPCS Code' in r and 'Payment Limit' in r)
        header=records[start]
        for raw_row in records[start+1:]:
            r=dict(zip(header,raw_row))
            if r.get('HCPCS Code','').strip() not in WATCHLIST:
                continue
            try:
                price=number(r['Payment Limit'].replace('$','').replace(',',''),True)
                code=hcpcs(r['HCPCS Code'])
            except ValueError as error:
                rejected.append({'quarter':quarter,'row':r,'error':str(error)})
                continue
            rows.append({'quarter':quarter,'hcpcs':code,'dosage':r['HCPCS Code Dosage'].strip(),
                         'description':r['Short Description'].strip(),'payment_limit':str(price),
                         'source_url':source['url'],'archive_sha256':source['sha256']})
    rows.sort(key=lambda r:(r['hcpcs'],r['quarter']))
    if len({(r['hcpcs'],r['quarter']) for r in rows}) != len(rows):
        raise ValueError('Duplicate code/quarter')
    return rows,rejected


def forecast(prices):
    """Fixed rule: median of last four returns, shrunk halfway toward zero.

    Downside is the empirical 20th-percentile return of up to eight quarters,
    bounded at zero change. It is a scenario, not a calibrated risk probability.
    """
    values=[number(p,True) for p in prices]
    if len(values)<8:
        raise ValueError('At least eight consecutive quarters required')
    changes=[values[i]/values[i-1]-1 for i in range(1,len(values))]
    center=median(changes[-4:])/2
    window=sorted(changes[-8:])
    downside=min(Decimal(0),window[(len(window)-1)//5])
    return {'point':values[-1]*(1+center),'downside':values[-1]*(1+downside),
            'last_observed':values[-1]}


def quarter_index(value):
    year,month,_=map(int,value.split('-'))
    return year*4+(month-1)//3


def validate_history(rows):
    grouped=defaultdict(list)
    for row in rows: grouped[row['hcpcs']].append(row)
    predictions=[]
    for code,series in sorted(grouped.items()):
        series.sort(key=lambda r:r['quarter'])
        for i in range(8,len(series)):
            if series[i]['quarter']<'2025-01-01': continue
            training=series[max(0,i-12):i]
            adjacent=training+[series[i]]
            if any(quarter_index(b['quarter'])-quarter_index(a['quarter'])!=1 or b['dosage']!=a['dosage'] for a,b in zip(adjacent,adjacent[1:])):
                continue
            f=forecast([r['payment_limit'] for r in training])
            actual=number(series[i]['payment_limit'],True)
            predictions.append({'hcpcs':code,'quarter':series[i]['quarter'],
                'training_through':training[-1]['quarter'], 'actual':str(actual),
                'predicted':str(f['point'].quantize(Decimal('.000001'))),
                'downside':str(f['downside'].quantize(Decimal('.000001'))),
                'absolute_percentage_error':str(abs(f['point']/actual-1)*100),
                'no_change_absolute_percentage_error':str(abs(f['last_observed']/actual-1)*100),
                'downside_breached':actual<f['downside']})
    if not predictions: raise ValueError('No eligible held-out observations')
    n=Decimal(len(predictions))
    model=sum((Decimal(r['absolute_percentage_error']) for r in predictions),Decimal(0))/n
    baseline=sum((Decimal(r['no_change_absolute_percentage_error']) for r in predictions),Decimal(0))/n
    return {'dataset_type':'official_CMS_revised_history', 'validation_type':'retrospective_benchmark_replay',
        'limitation':'Downloaded files contain later revisions. Historical publication vintages are not reconstructed. This is not point-in-time market validation or clinic-margin validation.',
        'rule':'median_last_4_quarterly_returns_shrunk_half_toward_zero',
        'parameters_tuned_on_this_dataset':False,'test_start':'2025-01-01',
        'observations':len(predictions),'codes':len({r['hcpcs'] for r in predictions}),
        'model_mape_percent':str(model.quantize(Decimal('.0001'))),
        'no_change_mape_percent':str(baseline.quantize(Decimal('.0001'))),
        'beats_no_change_baseline':model<baseline,
        'downside_breach_fraction':str(Decimal(sum(r['downside_breached'] for r in predictions))/n),
        'predictions':predictions}


def market_statistics(rows, validation):
    grouped=defaultdict(list)
    for row in rows: grouped[row['hcpcs']].append(row)
    changes=[]
    for code,series in sorted(grouped.items()):
        series.sort(key=lambda r:r['quarter'])
        for previous,current in zip(series,series[1:]):
            if previous['dosage']!=current['dosage'] or quarter_index(current['quarter'])-quarter_index(previous['quarter'])!=1:
                continue
            change=(number(current['payment_limit'],True)/number(previous['payment_limit'],True)-1)*100
            changes.append({'hcpcs':code,'from_quarter':previous['quarter'],'to_quarter':current['quarter'],
                'dosage':current['dosage'],'old_payment_limit':previous['payment_limit'],
                'new_payment_limit':current['payment_limit'],'change_percent':str(change)})
    values=[Decimal(r['change_percent']) for r in changes]
    frequency={'population':'Explicit rheumatology watchlist; revised CMS quarterly files',
        'not_measured':'Clinic acquisition-price frequency, payer contracts and actual collections',
        'transitions':len(values),'any_change':sum(x!=0 for x in values),
        'absolute_change_at_least_1_percent':sum(abs(x)>=1 for x in values),
        'declines_at_least_5_percent':sum(x<=-5 for x in values),
        'declines_at_least_10_percent':sum(x<=-10 for x in values)}
    scored=defaultdict(list)
    for row in validation['predictions']:scored[row['hcpcs']].append(row)
    by_code=[]
    for code,rs in sorted(scored.items()):
        model=sum(Decimal(r['absolute_percentage_error']) for r in rs)/len(rs)
        baseline=sum(Decimal(r['no_change_absolute_percentage_error']) for r in rs)/len(rs)
        by_code.append({'hcpcs':code,'observations':len(rs),
            'model_mape_percent':str(model.quantize(Decimal('.0001'))),
            'baseline_mape_percent':str(baseline.quantize(Decimal('.0001'))),'beats_baseline':model<baseline})
    return frequency, sorted(changes,key=lambda r:Decimal(r['change_percent']))[:10],by_code


def build_public_research(manifest_path, output_dir):
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    manifest=json.loads(Path(manifest_path).read_text())
    rows,rejected=history(manifest)
    with (output/'cms_history.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    report=validate_history(rows)
    frequency,declines,by_code=market_statistics(rows,report)
    for filename,value in [('price_change_frequency.json',frequency),('largest_benchmark_declines.json',declines),('validation_by_code.json',by_code)]:
        (output/filename).write_text(json.dumps(value,indent=2)+'\n')
    (output/'benchmark_validation.json').write_text(json.dumps(report,indent=2)+'\n')
    (output/'sources.json').write_text(json.dumps({'sources':manifest,'rejected':rejected},indent=2)+'\n')
    return {k:v for k,v in report.items() if k!='predictions'}
