"""Transparent tail scenario research, explicitly distinct from point forecasting.

An eight-return minimum is a stress scenario, not a calibrated lower bound or
probability. No claim of a passed forecasting test follows from higher recall.
"""
import csv
import hashlib
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from .arithmetic import number
from .benchmarks import quarter_index


def tail_scenario(prices):
    values = [number(p, True) for p in prices]
    if len(values) < 8:
        raise ValueError('At least eight consecutive price observations required')
    changes = [b / a - 1 for a, b in zip(values, values[1:])][-8:]
    shock = min(Decimal('-.05'), *changes)
    return {'scenario_return': str(shock), 'scenario_payment_limit': str(values[-1] * (1 + shock)),
        'historical_large_decline_warning': min(changes) <= Decimal('-.05'),
        'historical_returns': len(changes), 'is_prediction': False,
        'coverage_guarantee': False,
        'basis': 'Worse of a 5% hypothetical decline and the worst of up to eight prior quarterly returns.'}


def evaluate_guard(history):
    grouped = defaultdict(list)
    for row in history:
        grouped[row['hcpcs']].append(row)
    rows = []
    for code, series in sorted(grouped.items()):
        series.sort(key=lambda r: r['quarter'])
        if len({r['quarter'] for r in series}) != len(series):
            raise ValueError('Duplicate code/quarter')
        for i in range(8, len(series)):
            target = series[i]
            if not '2025-01-01' <= target['quarter'] <= '2026-10-01':
                continue
            training = series[max(0, i - 9):i]
            adjacent = training + [target]
            if any(quarter_index(b['quarter']) - quarter_index(a['quarter']) != 1 or a['dosage'] != b['dosage'] for a, b in zip(adjacent, adjacent[1:])):
                continue
            tail = tail_scenario([r['payment_limit'] for r in training])
            actual = number(target['payment_limit'], True)
            last = number(training[-1]['payment_limit'], True)
            rows.append({'hcpcs': code, 'quarter': target['quarter'], 'training_through': training[-1]['quarter'],
                'actual_large_decline': actual / last - 1 <= Decimal('-.05'),
                'warning': tail['historical_large_decline_warning'],
                'scenario_breached': actual < Decimal(tail['scenario_payment_limit']), **tail})
    if not rows:
        raise ValueError('No eligible observations')
    tp = sum(r['warning'] and r['actual_large_decline'] for r in rows)
    fp = sum(r['warning'] and not r['actual_large_decline'] for r in rows)
    fn = sum(not r['warning'] and r['actual_large_decline'] for r in rows)
    return {'version': 'decline-tail-research-1.0', 'observations': len(rows),
        'true_positives': tp, 'false_positives': fp, 'false_negatives': fn,
        'recall': str(Decimal(tp) / (tp + fn)) if tp + fn else None,
        'precision': str(Decimal(tp) / (tp + fp)) if tp + fp else None,
        'scenario_breaches': sum(r['scenario_breached'] for r in rows),
        'independent_prospective_validation': False, 'operational_forecast_approved': False,
        'limitations': ['Designed after examining the existing evaluation data; this is exploratory, not fresh held-out validation.',
            'Revised CMS files do not reconstruct original publication vintages.',
            'Warnings incur many false alarms; no warning is not evidence of safety.',
            'A stress scenario can be exceeded; it is not a confidence bound or a clinic cash estimate.'],
        'rows': rows}


def save_research(history_path, output_path):
    raw = Path(history_path).read_bytes()
    with Path(history_path).open() as f:
        result = evaluate_guard(list(csv.DictReader(f)))
    result['input_sha256'] = hashlib.sha256(raw).hexdigest()
    result['algorithm_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    Path(output_path).write_text(json.dumps(result, indent=2) + '\n')
    return result
