"""Exact-cohort supplier price research. Never uses CMS as acquisition cost.

All projections are shadow estimates. Empirical residual ranges are descriptive,
not guaranteed confidence intervals. A forecast cannot establish availability.
"""
import csv
import hashlib
import io
import json
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from .arithmetic import number, ndc

VERSION = 'supplier-shadow-1.0'
CENT = Decimal('.01')
COHORT = ('supplier_id', 'site_id', 'contract_id', 'ndc', 'units_per_package',
          'package_uom', 'currency', 'min_packages', 'max_packages')
FIELDS = ('observation_id', 'observed_on', 'available_at', *COHORT,
          'landed_price_per_package', 'source_reference', 'data_type')
METHODS = ('last_quote', 'median_5', 'damped_robust_trend')
MIN_HISTORY, MIN_ERRORS, MAX_AGE, MAX_HORIZON = 8, 12, 30, 30


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def stamp(value):
    if not isinstance(value, str):
        raise ValueError('Timestamp must be ISO 8601 with an explicit timezone')
    result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if result.tzinfo is None:
        raise ValueError('Timestamp requires a timezone')
    return result.astimezone(timezone.utc)


def text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 240:
        raise ValueError('Nonempty bounded source and context fields are required')
    return value.strip()


def integer(value, positive=False):
    result = number(value, positive)
    if result != result.to_integral_value() or result > 100000:
        raise ValueError('Expected a bounded whole-package count')
    return int(result)


def context(value):
    result = {k: text(value[k]) for k in COHORT}
    result['ndc'] = ndc(value['ndc'])
    result['units_per_package'] = str(number(value['units_per_package'], True).normalize())
    result['min_packages'] = str(integer(value['min_packages'], True))
    result['max_packages'] = str(integer(value['max_packages'], True))
    if result['currency'] != 'USD' or int(result['min_packages']) > int(result['max_packages']):
        raise ValueError('Use USD and a valid exact quantity tier')
    return result


def observations(rows):
    if not isinstance(rows, list) or len(rows) > 1000:
        raise ValueError('Use at most 1000 quote observations per request')
    result, seen = [], {}
    for raw in rows:
        if not isinstance(raw, dict) or set(raw) != set(FIELDS):
            raise ValueError('Quote history fields do not match the documented schema')
        row = {**context(raw), **{k: text(raw[k]) for k in FIELDS if k not in COHORT}}
        observed = date.fromisoformat(row['observed_on'])
        available = stamp(row['available_at'])
        if observed > available.date():
            raise ValueError('A quote cannot be available before its observation date')
        row['available_at'] = available.isoformat()
        price = number(raw['landed_price_per_package'], True).quantize(CENT, rounding=ROUND_HALF_UP)
        if price < CENT:
            raise ValueError('Normalized quote prices must be at least 0.01 USD')
        row['landed_price_per_package'] = str(price)
        if row['data_type'] not in ('synthetic', 'real'):
            raise ValueError('Label observations real or synthetic')
        identity = row['observation_id']
        if identity in seen:
            if seen[identity] != row:
                raise ValueError('Conflicting immutable observation ID')
            continue
        seen[identity] = row
        result.append(row)
    return sorted(result, key=lambda r: (r['observed_on'], r['available_at'], r['observation_id']))


def load_csv(content):
    if not isinstance(content, str) or len(content.encode()) > 500000:
        raise ValueError('Quote history must be UTF-8 CSV smaller than 500 KB')
    reader = csv.DictReader(io.StringIO(content.lstrip('\ufeff')))
    if reader.fieldnames != list(FIELDS):
        raise ValueError('Use the supplier history template, including its column order')
    return observations(list(reader))


def daily(rows, as_of, cohort):
    """Latest known quote per UTC observation day; copied imports add no samples."""
    days = {}
    for row in rows:
        if all(row[k] == cohort[k] for k in COHORT) and stamp(row['available_at']) <= as_of:
            day = date.fromisoformat(row['observed_on'])
            if day <= as_of.date() and (as_of.date() - day).days <= 365:
                days[day] = row
    return [days[d] for d in sorted(days)]


def point(history, target, method):
    prices = [Decimal(r['landed_price_per_package']) for r in history]
    if method == 'last_quote':
        value = prices[-1]
    elif method == 'median_5':
        value = median(prices[-5:])
    else:
        window = history[-8:]
        slopes = [(Decimal(b['landed_price_per_package']) - Decimal(a['landed_price_per_package'])) /
                  (date.fromisoformat(b['observed_on']) - date.fromisoformat(a['observed_on'])).days
                  for i, a in enumerate(window) for b in window[i + 1:]]
        # Half the median pairwise daily slope, anchored at the latest actual quote.
        gap = (target - date.fromisoformat(history[-1]['observed_on'])).days
        value = prices[-1] + Decimal('.5') * median(slopes) * gap
    return max(CENT, value).quantize(CENT, rounding=ROUND_HALF_UP)


def historical_errors(rows, cohort, as_of, horizon, method):
    eligible = [r for r in rows if all(r[k] == cohort[k] for k in COHORT)
                and stamp(r['available_at']) <= as_of]
    # Preserve the first received outcome per quote day, including later revisions
    # only as information at later origins. One origin per UTC knowledge day.
    by_date, origins = {}, {}
    for row in sorted(eligible, key=lambda r:(r['available_at'],r['observation_id'])):
        by_date.setdefault(row['observed_on'], row)
        origins[stamp(row['available_at']).date()] = row
    errors = []
    for origin_day, origin in sorted(origins.items()):
        if (as_of.date() - origin_day).days > 365:continue
        # At a historical origin, use only what was known at its own timestamp.
        known_at = stamp(origin['available_at'])
        target = known_at.date() + timedelta(days=horizon)
        actual = by_date.get(target.isoformat())
        if target <= known_at.date() or actual is None or stamp(actual['available_at']) <= known_at:
            continue
        history = daily(rows, known_at, cohort)
        if len(history) < MIN_HISTORY or (known_at.date() - date.fromisoformat(history[-1]['observed_on'])).days > MAX_AGE:
            continue
        predicted = point(history, target, method)
        actual_price = Decimal(actual['landed_price_per_package'])
        errors.append({'origin_at': known_at.isoformat(), 'target_date': target.isoformat(),
                       'prediction': str(predicted), 'actual': str(actual_price),
                       'residual': str(actual_price - predicted),
                       'baseline': str(point(history, target, 'last_quote')),
                       'outcome_id': actual['observation_id']})
    return errors


def forecast(request):
    if not isinstance(request, dict) or set(request) != {'context', 'observations', 'decision_at', 'target_date', 'packages', 'method'}:
        raise ValueError('Supplier forecast request fields do not match schema')
    cohort = context(request['context'])
    decision = stamp(request['decision_at'])
    target = date.fromisoformat(request['target_date'])
    packages = integer(request['packages'], True)
    method = request['method']
    if method not in METHODS:
        raise ValueError('Unknown supplier model')
    if not int(cohort['min_packages']) <= packages <= int(cohort['max_packages']):
        raise ValueError('Requested packages fall outside the exact quoted tier')
    horizon = (target - decision.date()).days
    if not 1 <= horizon <= MAX_HORIZON:
        raise ValueError('Forecast purchase date must be 1–30 days after decision')
    rows = observations(request['observations'])
    history = daily(rows, decision, cohort)
    types = {r['data_type'] for r in rows if all(r[k] == cohort[k] for k in COHORT)
             and stamp(r['available_at']) <= decision}
    if len(types) > 1:
        raise ValueError('Never combine real and synthetic history in a cohort')
    evidence = {'model_version': VERSION, 'method': method, 'context': cohort,
                'decision_at': decision.isoformat(), 'target_date': target.isoformat(),
                'horizon_days': horizon, 'packages': str(packages),
                'data_type': next(iter(types), 'unavailable'), 'shadow_only': True,
                'operational_approval': False, 'input_sha256': digest(request),
                'training_sha256': digest(history), 'history_days': len(history),
                'known_observation_ids': [r['observation_id'] for r in history]}
    if len(history) < MIN_HISTORY:
        return {**evidence, 'status': 'insufficient_history', 'reason': 'At least 8 distinct quoting days in the exact cohort are required.', 'prediction': None}
    age = (decision.date() - date.fromisoformat(history[-1]['observed_on'])).days
    if age > MAX_AGE:
        return {**evidence, 'status': 'stale_history', 'reason': 'The latest quote is more than 30 days old.', 'prediction': None}
    estimate = point(history, target, method)
    errors = historical_errors(rows, cohort, decision, horizon, method)
    residuals = sorted(Decimal(e['residual']) for e in errors)
    lower = upper = None
    if len(errors) >= MIN_ERRORS:
        # Descriptive 10th/90th nearest-rank residuals, not a coverage guarantee.
        import math
        lo = residuals[max(0, math.ceil(len(residuals) * .1) - 1)]
        hi = residuals[math.ceil(len(residuals) * .9) - 1]
        lower = str(max(CENT, min(estimate, estimate + lo)).quantize(CENT))
        upper = str(max(estimate, estimate + hi).quantize(CENT))
    metrics = None
    if errors:
        n = Decimal(len(errors))
        mae = sum(abs(Decimal(e['residual'])) for e in errors) / n
        baseline = sum(abs(Decimal(e['actual']) - Decimal(e['baseline'])) for e in errors) / n
        metrics = {'model_mae': str(mae.quantize(CENT)), 'last_quote_mae': str(baseline.quantize(CENT)),
                   'model_beats_baseline': mae < baseline,
                   'underquote_count': sum(Decimal(e['residual']) > 0 for e in errors)}
    return {**evidence, 'status': 'shadow_estimate' if upper is not None else 'uncalibrated_estimate',
            'prediction': str(estimate), 'last_known_price': history[-1]['landed_price_per_package'],
            'last_quote_age_days': age, 'range_low': lower, 'range_high': upper,
            'range_label': 'Historical residual range; future coverage is not guaranteed',
            'calibration_errors': len(errors), 'backtest': metrics, 'backtest_rows': errors,
            'market_validation': 'synthetic_only' if types == {'synthetic'} else 'retrospective_only',
            'reason': 'Obtain a current firm quote before placing an order.'}
