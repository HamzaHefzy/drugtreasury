"""Reproducible synthetic stress suite, NOT a supplier-market backtest.

Run with optional ML environment from repository root. No network/cloud uploads.
"""
import argparse
from datetime import date, timedelta
import hashlib
import json
import math
from pathlib import Path
import platform
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from drugtreasury.quote_probabilistic import evaluate, VERSION, MODELS

SCENARIOS = ('flat', 'stationary_noise', 'drift', 'recurring_discount',
             'volatility_shift', 'unanticipated_break', 'sparse_no_target')


def scenario(name, horizon, seed=17):
    root = Path(__file__).resolve().parents[1]
    template = json.loads((root/'fixtures/supplier_forecast.json').read_text())
    base = template['observations'][0]
    rng = random.Random(seed)
    rows = []
    start = date(2025, 1, 1)
    for i in range(360):
        if name == 'sparse_no_target' and i % 2:
            continue
        noise = rng.gauss(0, .003)
        change = dict(flat=0., stationary_noise=noise, drift=.0005*i+noise,
            recurring_discount=.08*math.sin(i*.45)+noise,
            volatility_shift=rng.gauss(0, .003 if i < 260 else .06),
            unanticipated_break=(0. if i < 310 else -.2)+noise,
            sparse_no_target=noise)[name]
        day = start+timedelta(days=i)
        rows.append(dict(base, observation_id=f'synthetic-{name}-{i}',
            observed_on=day.isoformat(), available_at=day.isoformat()+'T10:00:00Z',
            landed_price_per_package=f'{100*math.exp(change):.2f}',
            source_reference=f'SYNTHETIC stress seed {seed}, {name}', data_type='synthetic'))
    decision = date.fromisoformat(rows[-1]['observed_on'])
    return dict(context=template['context'], observations=rows, packages='1',
        decision_at=decision.isoformat()+'T11:00:00Z',
        target_date=(decision+timedelta(days=horizon)).isoformat(), method='probabilistic_tournament')


def run(output):
    import sklearn
    output = Path(output); output.mkdir(parents=True, exist_ok=True)
    (output/'example-request.json').write_text(json.dumps(scenario('recurring_discount',7),indent=2)+'\n')
    runs = []
    for name in SCENARIOS:
        for horizon in (1, 7):
            request = scenario(name, horizon)
            report = evaluate(request)
            filename = f'{name}-{horizon}d.json'
            (output/filename).write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
            chosen = next((r for r in report.get('leaderboard', []) if r['model']==report.get('selected_model')), None)
            runs.append(dict(scenario=name, horizon_days=horizon, status=report['status'],
                selected_model=report.get('selected_model'),
                evaluation=chosen['evaluation'] if chosen else None,
                baseline=next((r['evaluation'] for r in report.get('leaderboard', []) if r['model']=='last_quote'),None),
                beats_baseline=report.get('evaluation_beats_baseline'),
                guarded_policy=report.get('guarded_policy',{}).get('evaluation'),
                risk_status=report.get('decline_risk',{}).get('status'), report=filename))
    summary = dict(protocol_version=VERSION, data_type='synthetic', market_validated=False,
        candidate_models=MODELS, python_version=platform.python_version(), sklearn_version=sklearn.__version__,
        source_sha256={p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in
            ('drugtreasury/quote_probabilistic.py','drugtreasury/quote_ml.py',
             'drugtreasury/supplier.py','scripts/research_probabilistic_quotes.py')},
        runs=runs, limitations=['Constructed stress mechanisms are not clinic data or public supplier quotes.',
            'Candidates and scenarios were developed together; this is not a fresh independent benchmark.',
            'Do not select a global winner or tune thresholds against these held-out stress outcomes.',
            'Serially dependent target returns do not provide independent samples or guaranteed temporal coverage.'])
    (output/'summary.json').write_text(json.dumps(summary, indent=2, allow_nan=False)+'\n')
    lines=['# Probabilistic quote stress results','',
        '**Synthetic engineering stress tests, not market validation.** Model choice uses selection data only. Calibration and held-out outcomes are separate; no operational approval is issued.','',
        '| Scenario | Horizon | Selected | MAE / last quote | Coverage | Mean width | Interval score / last quote |',
        '| --- | ---: | --- | ---: | ---: | ---: | ---: |']
    for run in runs:
        e,b=run['evaluation'],run['baseline']
        if not e:
            lines.append(f"| {run['scenario']} | {run['horizon_days']}d | {run['status']} | — | — | — | — |")
        else:
            lines.append(f"| {run['scenario']} | {run['horizon_days']}d | {run['selected_model']} | {e['mae_usd']} / {b['mae_usd']} | {e['observed_coverage']:.1%} | {e['mean_width_usd']} | {e['mean_interval_score_usd']} / {b['mean_interval_score_usd']} |")
    lines += ['', '| Guarded policy scenario | Horizon | MAE | Coverage | Fallbacks | Interval score |', '| --- | ---: | ---: | ---: | ---: | ---: |']
    for run in runs:
        e=run['guarded_policy']
        if e:
            lines.append(f"| {run['scenario']} | {run['horizon_days']}d | {e['mae_usd']} | {e['observed_coverage']:.1%} | {e['fallback_count']} / {e['scored']} | {e['mean_interval_score_usd']} |")
    lines += ['', 'Coverage target is nominal 90%, not a guarantee. A wide interval can achieve coverage without being useful; interval scores penalize width and missed tails. Missing exact target-day outcomes produce abstention, never fabricated carried-forward labels.', '',
        'The guarded policy uses training-feature support checks and rolling calibration with already-received outcomes only. It falls back to the last quote on unsupported inputs. Its evaluation is separate from raw candidate metrics; no strategy is selected using holdout results.', '',
        'Per-run JSON includes all candidate metrics, split/outcome provenance, and calibrated decline probability evaluation when event counts suffice. False alarms and misses are shown at fixed 20%, 50% and 80% thresholds; no best threshold is selected using holdout outcomes.']
    (output/'summary.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(runs=len(runs), output=str(output.resolve()), market_validated=False)))


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('output',type=Path)
    run(parser.parse_args().output)
