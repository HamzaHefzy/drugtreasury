"""Fixed benchmark model tournament with chronological model selection.

Uses revised public CMS benchmarks, not original publication vintages or clinic
margins. All metrics are research evidence, not demonstrated economic efficacy.
"""
import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from statistics import median
from .benchmarks import quarter_index
from .core import number

MODELS=('no_change','last_return','half_last_return','median_return_4','half_median_return_4',
        'median_return_8','mean_level_3','ewma_03','theil_sen_damped_4','linear_level_4')
D=Decimal


def predict(model,prices):
    p=[number(x,True) for x in prices]
    if len(p)<8:raise ValueError('Eight historical observations required')
    returns=[b/a-1 for a,b in zip(p,p[1:])]
    if model=='no_change':value=p[-1]
    elif model=='last_return':value=p[-1]*(1+returns[-1])
    elif model=='half_last_return':value=p[-1]*(1+returns[-1]/2)
    elif model=='median_return_4':value=p[-1]*(1+median(returns[-4:]))
    elif model=='half_median_return_4':value=p[-1]*(1+median(returns[-4:])/2)
    elif model=='median_return_8':value=p[-1]*(1+median(returns[-8:]))
    elif model=='mean_level_3':value=sum(p[-3:])/3
    elif model=='ewma_03':
        value=p[0]
        for price in p[1:]:value=D('.3')*price+D('.7')*value
    elif model=='theil_sen_damped_4':
        last=p[-4:]
        slopes=[(last[j]-last[i])/D(j-i) for i in range(4) for j in range(i+1,4)]
        value=last[-1]+median(slopes)/2
    elif model=='linear_level_4':
        last=p[-4:];mean=sum(last)/4
        slope=sum((D(i)-D('1.5'))*(y-mean) for i,y in enumerate(last))/D(5)
        value=mean+slope*D('2.5')
    else:raise ValueError('Unknown model')
    return max(D('.000001'),value)


def metrics(rows):
    if not rows:raise ValueError('No evaluation observations')
    by_code=defaultdict(list)
    for r in rows:by_code[r['hcpcs']].append(abs(D(r['predicted'])/D(r['actual'])-1)*100)
    macro=sum(sum(values)/len(values) for values in by_code.values())/len(by_code)
    tp=sum(r['predicted_drop_5pct'] and r['actual_drop_5pct'] for r in rows)
    fp=sum(r['predicted_drop_5pct'] and not r['actual_drop_5pct'] for r in rows)
    fn=sum(not r['predicted_drop_5pct'] and r['actual_drop_5pct'] for r in rows)
    return {'observations':len(rows),'codes':len(by_code),'macro_mape_percent':str(macro.quantize(D('.0001'))),
        'drop_5pct_precision':str(D(tp)/D(tp+fp)) if tp+fp else None,
        'drop_5pct_recall':str(D(tp)/D(tp+fn)) if tp+fn else None,
        'drop_5pct_true_positives':tp,'drop_5pct_false_positives':fp,'drop_5pct_false_negatives':fn}


def compare_models(history):
    grouped=defaultdict(list)
    for row in history:grouped[row['hcpcs']].append(row)
    scored={model:{'selection':[],'evaluation':[]} for model in MODELS}
    for code,series in sorted(grouped.items()):
        series=sorted(series,key=lambda r:r['quarter'])
        if len({r['quarter'] for r in series})!=len(series):raise ValueError('Duplicate code/quarter')
        for i in range(8,len(series)):
            target=series[i];training=series[max(0,i-12):i]
            if target['quarter']<'2024-01-01' or target['quarter']>'2026-10-01':continue
            adjacent=training+[target]
            if any(quarter_index(b['quarter'])-quarter_index(a['quarter'])!=1 or a['dosage']!=b['dosage'] for a,b in zip(adjacent,adjacent[1:])):continue
            split='selection' if target['quarter']<'2025-01-01' else 'evaluation'
            prices=[r['payment_limit'] for r in training]
            actual=number(target['payment_limit'],True);last=number(prices[-1],True)
            for model in MODELS:
                predicted=predict(model,prices)
                scored[model][split].append({'hcpcs':code,'quarter':target['quarter'],
                    'training_through':training[-1]['quarter'],'predicted':str(predicted),'actual':str(actual),
                    'predicted_drop_5pct':predicted/last-1<=D('-.05'),'actual_drop_5pct':actual/last-1<=D('-.05')})
    board=[{'model':model,'selection_2024':metrics(parts['selection']),'evaluation_2025_2026':metrics(parts['evaluation'])} for model,parts in scored.items()]
    board.sort(key=lambda row:(D(row['selection_2024']['macro_mape_percent']),row['model']))
    winner=board[0]['model']
    champion=next(r for r in board if r['model']==winner)
    baseline=next(r for r in board if r['model']=='no_change')
    return {'experiment_version':'cms-tournament-1.0','candidate_count':len(MODELS),
        'selection_rule':'Lowest code-equal MAPE on 2024 only; deterministic model-name tie-break.',
        'selected_model':winner,'selected_model_evaluation':champion['evaluation_2025_2026'],
        'baseline_evaluation':baseline['evaluation_2025_2026'],
        'evaluation_beats_no_change':D(champion['evaluation_2025_2026']['macro_mape_percent'])<D(baseline['evaluation_2025_2026']['macro_mape_percent']),
        'independent_prospective_validation':False,
        'limitations':['Historical files contain later revisions; publication vintages are not reconstructed.',
            'Candidate families were specified after earlier research examined this dataset; evaluation is not a fresh unseen experiment.',
            'Four selection quarters and eight evaluation quarters per code are a small, correlated sample.',
            'CMS benchmark forecasts do not establish actual clinic acquisition costs, payer collections or avoided losses.'],
        'leaderboard':board,'selected_model_predictions':scored[winner]['evaluation']}


def run_tournament(csv_path,output_dir):
    import csv
    raw=Path(csv_path).read_bytes()
    with Path(csv_path).open(newline='') as f:history=list(csv.DictReader(f))
    result=compare_models(history)
    result['input_sha256']=hashlib.sha256(raw).hexdigest()
    result['algorithm_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    (output/'model_tournament.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# CMS benchmark model tournament','',
        'Retrospective research on revised public CMS files. This is not independent prospective or clinic-margin validation.','',
        'Selection: 2024 chronological forecasts. Evaluation: 2025-2026 chronological forecasts. The selected model is chosen using only the selection period. Candidate families were specified after earlier dataset exploration.','',
        '| Model | 2024 selection MAPE | 2025-2026 evaluation MAPE | Drop >=5% recall |',
        '| --- | ---: | ---: | ---: |']
    for row in result['leaderboard']:
        lines.append(f"| {row['model']} | {row['selection_2024']['macro_mape_percent']}% | {row['evaluation_2025_2026']['macro_mape_percent']}% | {row['evaluation_2025_2026']['drop_5pct_recall']} |")
    lines+=['',f"Selected model: {result['selected_model']}. Evaluation beats no change: {result['evaluation_beats_no_change']}.",'',
        'The operational decision engine continues to use known published rates whenever available. Forecast results do not automatically set a practice contract or clinical decision.']
    (output/'model_tournament.md').write_text('\n'.join(lines)+'\n')
    return {k:result[k] for k in ('candidate_count','selected_model','selected_model_evaluation','baseline_evaluation','evaluation_beats_no_change')}
