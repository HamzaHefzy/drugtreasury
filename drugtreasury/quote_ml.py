"""Optional, in-memory supplier quote ML challenger; never an ordering authority.

No serialized estimators are loaded. All labels and features are reconstructed
from timestamped exact-context supplier quotes, never CMS reimbursement data.
"""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_FLOOR, ROUND_CEILING, ROUND_HALF_UP, localcontext
import math
from .supplier import COHORT, context, observations, stamp, daily, integer, digest

VERSION = 'supplier-hist-gradient-shadow-1.0'
MIN_TRAIN, MIN_CALIBRATION, MIN_TEST = 60, 20, 20


class MissingMLDependency(RuntimeError):
    pass


def _estimator():
    try:
        from sklearn.ensemble import HistGradientBoostingRegressor
    except ImportError as exc:
        raise MissingMLDependency('Install requirements-ml.txt to run the optional quote ML challenger') from exc
    return HistGradientBoostingRegressor(loss='absolute_error', max_iter=80,
        max_leaf_nodes=7, min_samples_leaf=15, l2_regularization=1,
        early_stopping=False, random_state=0)


def _key(row):
    return tuple(row[k] for k in COHORT)


def _price(value):
    price = float(value)
    if not math.isfinite(price) or not .01 <= price <= 1_000_000_000:
        raise ValueError('Normalized quote prices must be between 0.01 and 1000000000 USD')
    return price


def _exp(value):
    if not math.isfinite(value):
        raise ValueError('Nonfinite model output')
    try:
        result = math.exp(value)
    except OverflowError:
        raise ValueError('Model output exceeds numeric range') from None
    if not math.isfinite(result) or result == 0:
        raise ValueError('Model output exceeds numeric range')
    return result


def _features(history, origin, horizon):
    prices = [_price(r['landed_price_per_package']) for r in history]
    changes = [math.log(b / a) for a, b in zip(prices, prices[1:])][-5:]
    return [math.log(prices[-1]), horizon,
            (origin.date() - date.fromisoformat(history[-1]['observed_on'])).days,
            changes[-1] if changes else 0, sum(changes) / len(changes) if changes else 0]


def samples(rows, horizon):
    """First-received target-day outcome; no next-quote or carried-label substitution."""
    grouped = defaultdict(list)
    for row in rows:
        grouped[_key(row)].append(row)
    result = []
    for key, group in sorted(grouped.items()):
        outcomes, origins = {}, {}
        for row in sorted(group, key=lambda r: (r['available_at'], r['observation_id'])):
            outcomes.setdefault(row['observed_on'], row)
            origins[stamp(row['available_at']).date()] = stamp(row['available_at'])
        for origin in sorted(origins.values()):
            target = origin.date() + timedelta(days=horizon)
            actual = outcomes.get(target.isoformat())
            history = daily(group, origin, dict(zip(COHORT, key)))
            if not actual or len(history) < 8 or stamp(actual['available_at']) <= origin:
                continue
            if (origin.date() - date.fromisoformat(history[-1]['observed_on'])).days > 30:
                continue
            baseline = _price(history[-1]['landed_price_per_package'])
            result.append(dict(origin=origin, label_at=stamp(actual['available_at']),
                target=target.isoformat(), outcome_id=actual['observation_id'], key=key,
                features=_features(history, origin, horizon), baseline=baseline,
                y=math.log(_price(actual['landed_price_per_package']) / baseline)))
    return sorted(result, key=lambda r: (r['origin'], r['key']))


def temporal_split(data):
    """Whole origin days, purged by label availability; never random rows."""
    days = sorted({r['origin'].date() for r in data})
    if len(days) < 5:
        return [], [], []
    cal_day, test_day = days[int(len(days) * .6)], days[int(len(days) * .8)]
    cal_start = min(r['origin'] for r in data if r['origin'].date() >= cal_day)
    test_start = min(r['origin'] for r in data if r['origin'].date() >= test_day)
    train = [r for r in data if r['origin'].date() < cal_day and r['label_at'] < cal_start]
    cal = [r for r in data if cal_day <= r['origin'].date() < test_day and r['label_at'] < test_start]
    test = [r for r in data if r['origin'].date() >= test_day]
    return train, cal, test


def _vocabulary(train):
    # Explicit one-hot encoding avoids treating NDC/site identifiers as quantities.
    return [sorted({r['key'][j] for r in train}) for j in range(len(COHORT))]


def _encode(row, vocabulary):
    return row['features'] + [float(row['key'][j] == value)
        for j, values in enumerate(vocabulary) for value in values]


def conformal_radius(scores, alpha=.1):
    """Finite-sample ceil((n+1)*(1-alpha)) order statistic, no interpolation."""
    rank = math.ceil((len(scores) + 1) * (1 - alpha))
    if not scores or rank > len(scores):
        return None
    return sorted(scores)[rank - 1]


def _money(value, minimum=.01, rounding=ROUND_HALF_UP):
    if not math.isfinite(value):
        raise ValueError('Nonfinite model output')
    with localcontext() as decimal_context:
        decimal_context.prec = 340  # Represent every finite float before cent formatting.
        return str(Decimal(str(max(minimum, value))).quantize(Decimal('.01'), rounding=rounding))


def forecast(request):
    required = {'context', 'observations', 'decision_at', 'target_date', 'packages', 'method'}
    if not isinstance(request, dict) or set(request) != required or request['method'] != 'hist_gradient_boosting':
        raise ValueError('Use the supplier request schema and hist_gradient_boosting method')
    cohort = context(request['context'])
    decision = stamp(request['decision_at'])
    target = date.fromisoformat(request['target_date'])
    horizon = (target - decision.date()).days
    packages = integer(request['packages'], True)
    if not 1 <= horizon <= 30 or not int(cohort['min_packages']) <= packages <= int(cohort['max_packages']):
        raise ValueError('Use a 1–30 day horizon and the exact quoted quantity tier')
    rows = [r for r in observations(request['observations']) if stamp(r['available_at']) <= decision]
    for row in rows:
        _price(row['landed_price_per_package'])
    if any(r['site_id'] != cohort['site_id'] for r in rows):
        raise ValueError('Cross-clinic pooling requires a separate approved validation protocol')
    types = {r['data_type'] for r in rows}
    if len(types) > 1:
        raise ValueError('Never pool real and synthetic observations')
    history = daily(rows, decision, cohort)
    result = dict(model_version=VERSION, method=request['method'], shadow_only=True,
        operational_approval=False, market_validated=False, context=cohort,
        data_type=next(iter(types), 'unavailable'), decision_at=decision.isoformat(),
        target_date=target.isoformat(), prediction=None, range_low=None, range_high=None,
        training_sha256=digest(rows), reason='Obtain a current firm supplier quote before ordering.')
    if len(history) < 8:
        return dict(result, status='insufficient_history')
    if (decision.date() - date.fromisoformat(history[-1]['observed_on'])).days > 30:
        return dict(result, status='stale_history')
    data = samples(rows, horizon)
    train, calibration, test = temporal_split(data)
    counts = dict(training=len(train), calibration=len(calibration), test=len(test))
    result['split_counts'] = counts
    if len(train) < MIN_TRAIN or len(calibration) < MIN_CALIBRATION or len(test) < MIN_TEST:
        return dict(result, status='insufficient_training_data')
    key = _key(cohort)
    training_keys = {r['key'] for r in train}
    # No claim of clinic/supplier/contract cold-start generalization.
    if key not in training_keys:
        return dict(result, status='unseen_purchasing_context')
    calibration = [r for r in calibration if r['key'] == key]
    test = [r for r in test if r['key'] == key]
    result['evaluation_context'] = cohort
    result['evaluation_counts'] = dict(calibration=len(calibration), test=len(test))
    if len(calibration) < MIN_CALIBRATION or len(test) < MIN_TEST:
        return dict(result, status='insufficient_comparable_evaluation')
    vocabulary = _vocabulary(train)
    model = _estimator()
    model.fit([_encode(r, vocabulary) for r in train], [r['y'] for r in train])
    cal_predictions = model.predict([_encode(r, vocabulary) for r in calibration])
    radius = conformal_radius([abs(r['y'] - float(p)) for r, p in zip(calibration, cal_predictions)])
    test_predictions = model.predict([_encode(r, vocabulary) for r in test])
    scored = []
    for row, predicted in zip(test, test_predictions):
        actual = row['baseline'] * _exp(row['y'])
        estimate = row['baseline'] * _exp(float(predicted))
        scored.append(dict(origin_at=row['origin'].isoformat(), target_date=row['target'],
            outcome_id=row['outcome_id'], prediction=_money(estimate), actual=_money(actual),
            baseline=_money(row['baseline']), absolute_error=abs(actual-estimate),
            baseline_error=abs(actual-row['baseline']),
            covered=abs(row['y']-float(predicted)) <= radius))
    current = dict(key=key, features=_features(history, decision, horizon))
    change = float(model.predict([_encode(current, vocabulary)])[0])
    last = _price(history[-1]['landed_price_per_package'])
    mae = sum(r['absolute_error'] for r in scored) / len(scored)
    baseline_mae = sum(r['baseline_error'] for r in scored) / len(scored)
    return dict(result, status='shadow_estimate', prediction=_money(last*_exp(change)),
        range_low=_money(last*_exp(change-radius), rounding=ROUND_FLOOR),
        range_high=_money(last*_exp(change+radius), rounding=ROUND_CEILING),
        range_label='90% nominal split-conformal log-residual interval; temporal coverage is not guaranteed',
        last_known_price=_money(last), calibration_count=len(calibration),
        backtest=dict(model_mae=_money(mae, 0), last_quote_mae=_money(baseline_mae, 0),
            model_beats_baseline=mae < baseline_mae, interval_coverage=sum(r['covered'] for r in scored)/len(scored),
            scored=len(scored)), backtest_rows=scored,
        training_outcome_ids=[r['outcome_id'] for r in train],
        calibration_outcome_ids=[r['outcome_id'] for r in calibration],
        trained_through=max(r['label_at'] for r in train).isoformat())
