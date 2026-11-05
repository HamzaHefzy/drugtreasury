"""Time-ordered, exact-context probabilistic quote research. Never order authority.

Four independent chronological blocks: fit, select, calibrate, evaluate. Neither
calibration nor test outcomes select the model. Exchangeability is NOT assumed
for coverage claims: split-conformal intervals are nominal under temporal shift.
"""
from datetime import date
from decimal import ROUND_FLOOR, ROUND_CEILING
import math
import random
from statistics import NormalDist

from . import quote_ml as ml
from .supplier import context, observations, stamp, daily, integer, digest

VERSION = 'quote-probabilistic-research-1.0'
MODELS = ('last_quote', 'recent_drift', 'ridge', 'bayesian_ridge',
          'gaussian_process', 'random_forest_spread', 'hist_absolute',
          'hist_quantiles', 'linear_quantiles')
ALPHA = .1
DROP = math.log(.95)
MIN_COUNTS = (60, 20, 20, 20)


def features(history, origin, horizon):
    values = ml._features(history, origin, horizon)
    rates = [math.log(ml._price(b['landed_price_per_package'])/ml._price(a['landed_price_per_package'])) /
        (date.fromisoformat(b['observed_on'])-date.fromisoformat(a['observed_on'])).days
        for a, b in zip(history[-9:], history[-9:][1:])]
    mean = sum(rates)/len(rates) if rates else 0.
    variance = sum((r-mean)**2 for r in rates)/len(rates) if rates else 0.
    return values + [mean, math.sqrt(variance), max(map(abs, rates), default=0.)]


def split(data):
    """Whole UTC origin days and labels available strictly before next block."""
    days = sorted({r['origin'].date() for r in data})
    if len(days) < 8:
        return [], [], [], []
    cuts = [days[int(len(days)*p)] for p in (.5, .7, .85)]
    starts = [min(r['origin'] for r in data if r['origin'].date() >= d) for d in cuts]
    blocks = [[], [], [], []]
    for row in data:
        k = sum(row['origin'].date() >= d for d in cuts)
        if k == 3 or row['label_at'] < starts[k]:
            blocks[k].append(row)
    return blocks


def _finite_triples(values):
    result = []
    for low, mid, high in values:
        if not all(math.isfinite(float(v)) for v in (low, mid, high)):
            raise ValueError('Nonfinite distribution prediction')
        # Quantile crossing is repaired without looking at outcomes.
        result.append(tuple(sorted(map(float, (low, mid, high)))))
    return result


class Distribution:
    def __init__(self, name):
        self.name = name
        self.offsets = (0., 0.)

    def _residual_envelope(self, x, y):
        # Train-only empirical tails make point models meaningful uncertainty
        # comparators during selection, without borrowing calibration outcomes.
        residuals = sorted(v-p[1] for v, p in zip(y, self.predict(x)))
        n = len(residuals)
        self.offsets = (min(0., residuals[math.floor(.05*(n-1))]),
                        max(0., residuals[math.ceil(.95*(n-1))]))

    def fit(self, x, y):
        try:
            from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
            from sklearn.linear_model import BayesianRidge, Ridge, QuantileRegressor
            from sklearn.pipeline import make_pipeline
            from sklearn.preprocessing import StandardScaler
            from sklearn.gaussian_process import GaussianProcessRegressor
            from sklearn.gaussian_process.kernels import Matern, WhiteKernel
        except ImportError as exc:
            raise ml.MissingMLDependency('Install requirements-ml.txt for probabilistic research') from exc
        self.models = []
        if self.name in ('last_quote', 'recent_drift'):
            self._residual_envelope(x, y)
            return self
        if self.name in ('ridge', 'bayesian_ridge'):
            reg = Ridge(alpha=1.) if self.name == 'ridge' else BayesianRidge()
            self.models = [make_pipeline(StandardScaler(), reg).fit(x, y)]
        elif self.name == 'gaussian_process':
            # Fixed prior kernel avoids an unreported optimizer search on tiny data.
            kernel = Matern(length_scale=1., nu=1.5) + WhiteKernel(noise_level=.1)
            self.models = [make_pipeline(StandardScaler(), GaussianProcessRegressor(
                kernel=kernel, optimizer=None, normalize_y=True, random_state=0)).fit(x, y)]
        elif self.name == 'random_forest_spread':
            self.models = [RandomForestRegressor(n_estimators=80, min_samples_leaf=5,
                max_depth=7, random_state=0, n_jobs=1).fit(x, y)]
        elif self.name == 'linear_quantiles':
            self.models = [make_pipeline(StandardScaler(), QuantileRegressor(
                quantile=q, alpha=.001, solver='highs')).fit(x, y) for q in (.05, .5, .95)]
        else:
            quantiles = (.05, .5, .95) if self.name == 'hist_quantiles' else (None,)
            self.models = [HistGradientBoostingRegressor(
                loss='quantile' if q is not None else 'absolute_error', quantile=q,
                max_iter=80, max_leaf_nodes=7, min_samples_leaf=15,
                l2_regularization=1, early_stopping=False, random_state=0).fit(x, y)
                for q in quantiles]
        if self.name in ('ridge', 'hist_absolute'):
            self._residual_envelope(x, y)
        return self

    def predict(self, x):
        if self.name == 'last_quote':
            return [(self.offsets[0], 0., self.offsets[1]) for _ in x]
        if self.name == 'recent_drift':
            return [(r[5]*(r[1]+r[2])+self.offsets[0], r[5]*(r[1]+r[2]),
                     r[5]*(r[1]+r[2])+self.offsets[1]) for r in x]
        if self.name in ('bayesian_ridge', 'gaussian_process'):
            pipeline = self.models[0]
            mid, std = pipeline[-1].predict(pipeline[0].transform(x), return_std=True)
            z = NormalDist().inv_cdf(.95)
            return _finite_triples((m-z*s, m, m+z*s) for m, s in zip(mid, std))
        if self.name == 'random_forest_spread':
            import numpy as np
            draws = np.array([t.predict(x) for t in self.models[0].estimators_])
            return _finite_triples(zip(*np.quantile(draws, [.05, .5, .95], axis=0)))
        predictions = [m.predict(x) for m in self.models]
        if len(predictions) == 1:
            return _finite_triples((m+self.offsets[0], m, m+self.offsets[1]) for m in predictions[0])
        return _finite_triples(zip(*predictions))


def interval_score(y, low, high):
    """Winkler interval score; width plus penalty for either missed tail."""
    return high-low + (2/ALPHA)*max(low-y, 0) + (2/ALPHA)*max(y-high, 0)


def _selection_score(rows, predictions):
    # Equal exact-context samples; dimensionless relative-price return scoring.
    return sum((.5*abs(r['y']-m) + ALPHA/2*interval_score(r['y'], l, h))/1.5
               for r, (l, m, h) in zip(rows, predictions))/len(rows)


def radius(rows, predictions):
    # Nonnegative CQR correction deliberately never shrinks a base interval.
    return ml.conformal_radius([max(l-r['y'], r['y']-h, 0.)
        for r, (l, _, h) in zip(rows, predictions)], ALPHA)


def _interval(row, triple, correction):
    l, m, h = triple
    return tuple(row['baseline']*ml._exp(v) for v in (l-correction, m, h+correction))


def _metrics(rows, predictions, correction):
    errors, widths, scores, covered = [], [], [], 0
    for row, triple in zip(rows, predictions):
        actual = row['baseline']*ml._exp(row['y'])
        low, mid, high = _interval(row, triple, correction)
        errors.append(abs(actual-mid)); widths.append(high-low)
        scores.append(interval_score(actual, low, high))
        covered += low <= actual <= high
    return dict(scored=len(rows), mae_usd=ml._money(sum(errors)/len(rows), 0),
        nominal_coverage=.9, observed_coverage=covered/len(rows),
        mean_width_usd=ml._money(sum(widths)/len(rows), 0),
        mean_interval_score_usd=ml._money(sum(scores)/len(rows), 0))


def _evaluation_rows(rows, predictions, correction):
    result = []
    for row, triple in zip(rows, predictions):
        low, point, high = _interval(row, triple, correction)
        result.append(dict(origin_at=row['origin'].isoformat(), target_date=row['target'],
            outcome_id=row['outcome_id'], actual=ml._money(row['baseline']*ml._exp(row['y'])),
            prediction=ml._money(point), range_low=ml._money(low, rounding=ROUND_FLOOR),
            range_high=ml._money(high, rounding=ROUND_CEILING)))
    return result


def support_bounds(train):
    bounds = []
    for column in zip(*(r['features'] for r in train)):
        values = sorted(column); n = len(values)
        spread = max(values[int(.75*(n-1))]-values[int(.25*(n-1))], 1e-6)
        bounds.append((values[0]-3*spread, values[-1]+3*spread))
    return bounds


def outside_support(row, bounds):
    return any(not low <= v <= high for v, (low, high) in zip(row['features'], bounds))


def guarded_policy(train, calibration, test, current, decision, model):
    """Predeclared support gate and rolling CQR; no future/late outcome updates.

    Raw fixed-model evaluation is retained separately, including its failures.
    This policy never changes models after inspecting held-out accuracy.
    """
    bounds = support_bounds(train)
    def predict(row):
        fallback = outside_support(row, bounds)
        return ((0., 0., 0.) if fallback else model.predict([row['features']])[0]), fallback
    scores = []
    used = []
    for row in calibration:
        (low, _, high), _ = predict(row)
        scores.append(max(low-row['y'], row['y']-high, 0.))
        used.append(row['outcome_id'])
    pending, scored = [], []
    def update(origin):
        nonlocal pending
        ready = sorted([r for r in pending if r['label_at'] < origin],
                       key=lambda r: (r['label_at'], r['outcome_id']))
        for row in ready:
            scores.append(row['score']);used.append(row['outcome_id'])
        pending = [r for r in pending if r['label_at'] >= origin]
    for row in test:
        update(row['origin'])
        triple, fallback = predict(row)
        correction = ml.conformal_radius(scores[-60:], ALPHA)
        low, point, high = _interval(row, triple, correction)
        actual = row['baseline']*ml._exp(row['y'])
        scored.append(dict(origin_at=row['origin'].isoformat(), outcome_id=row['outcome_id'],
            fallback_to_last_quote=fallback, prediction=ml._money(point), actual=ml._money(actual),
            range_low=ml._money(low, rounding=ROUND_FLOOR), range_high=ml._money(high, rounding=ROUND_CEILING),
            covered=low <= actual <= high, calibration_count=len(scores[-60:]),
            absolute_error=abs(actual-point), width=high-low, interval_score=interval_score(actual, low, high)))
        pending.append(dict(label_at=row['label_at'], outcome_id=row['outcome_id'],
            score=max(triple[0]-row['y'], row['y']-triple[2], 0.)))
    update(decision)
    triple, fallback = predict(current)
    current_interval = _interval(current, triple, ml.conformal_radius(scores[-60:], ALPHA))
    n = len(scored)
    return dict(version='support-gate-rolling-cqr-60-v1',
        current_fallback_to_last_quote=fallback, current_interval=current_interval,
        current_calibration_outcome_ids=used[-60:],
        evaluation=dict(scored=n, fallback_count=sum(r['fallback_to_last_quote'] for r in scored),
            mae_usd=ml._money(sum(r['absolute_error'] for r in scored)/n,0),
            observed_coverage=sum(r['covered'] for r in scored)/n,
            mean_width_usd=ml._money(sum(r['width'] for r in scored)/n,0),
            mean_interval_score_usd=ml._money(sum(r['interval_score'] for r in scored)/n,0)),
        evaluation_rows=scored, limitations='Rolling calibration has no guaranteed temporal coverage; fallback is not a current firm quote.')


def paired_block_diagnostic(rows, policy_rows, horizon):
    """Descriptive paired circular-block bootstrap; never a selection rule."""
    differences = [abs(r['baseline']*ml._exp(r['y'])-r['baseline'])-p['absolute_error']
                   for r, p in zip(rows, policy_rows)]
    block = max(7, horizon); n = len(differences); rng = random.Random(0)
    draws = []
    for _ in range(500):
        values = []
        while len(values) < n:
            start = rng.randrange(n)
            values.extend(differences[(start+i)%n] for i in range(block))
        draws.append(sum(values[:n])/n)
    draws.sort()
    return dict(metric='last-quote absolute error minus guarded-policy absolute error, USD',
        mean_advantage_usd=sum(differences)/n, lower_95=draws[12], upper_95=draws[487],
        resamples=500, block_length_observations=block,
        positive_advantage_supported_in_this_resample=draws[12] > 0,
        limitations='Descriptive circular moving-block bootstrap; small samples, irregular dates and structural breaks weaken inference. Not a market-validation gate.')


def _binary_metrics(labels, probabilities):
    n = len(labels)
    brier = sum((p-y)**2 for p, y in zip(probabilities, labels))/n
    logloss = -sum(y*math.log(max(p, 1e-12))+(1-y)*math.log(max(1-p, 1e-12))
                   for p, y in zip(probabilities, labels))/n
    policies = []
    for threshold in (.2, .5, .8):
        tp = sum(y and p >= threshold for y, p in zip(labels, probabilities))
        fp = sum(not y and p >= threshold for y, p in zip(labels, probabilities))
        fn = sum(y and p < threshold for y, p in zip(labels, probabilities))
        policies.append(dict(threshold=threshold, true_alarms=tp, false_alarms=fp,
            missed_declines=fn, precision=tp/(tp+fp) if tp+fp else None,
            recall=tp/(tp+fn) if tp+fn else None))
    bins = []
    for index in range(5):
        lower = index/5
        items = [(p, y) for p, y in zip(probabilities, labels)
                 if min(4, int(p*5)) == index]
        bins.append(dict(lower=lower, count=len(items),
            mean_probability=sum(p for p, _ in items)/len(items) if items else None,
            observed_rate=sum(y for _, y in items)/len(items) if items else None))
    return dict(scored=n, events=sum(labels), brier=brier, log_loss=logloss,
                fixed_threshold_policies=policies, reliability_bins=bins)


def _risk(train, tune, calibration, test, current):
    """Independent event model; never interpret an interval as a probability."""
    blocks = (train, tune, calibration, test)
    labels = [[int(r['y'] <= DROP) for r in b] for b in blocks]
    if any(min(sum(y), len(y)-sum(y)) < 5 for y in labels[:3]):
        return dict(status='insufficient_decline_events', probability=None,
            event_counts=[dict(samples=len(y), declines=sum(y)) for y in labels],
            reason='At least five events and five non-events in fit, selection and calibration are required.')
    from sklearn.linear_model import LogisticRegression
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    x = [[r['features'] for r in b] for b in blocks]
    # Beta(1,1) posterior mean is a smoothed constant event-rate comparator.
    prior = (1+sum(labels[0]))/(2+len(labels[0]))
    candidates = {'beta_event_rate': None,
        'logistic': make_pipeline(StandardScaler(), LogisticRegression(C=1., max_iter=1000, random_state=0)),
        'hist_classifier': HistGradientBoostingClassifier(max_iter=80, max_leaf_nodes=7,
            min_samples_leaf=15, l2_regularization=1, early_stopping=False, random_state=0)}
    scores = {}
    for name, model in candidates.items():
        if model is not None:
            model.fit(x[0], labels[0])
        p = [prior]*len(tune) if model is None else model.predict_proba(x[1])[:, 1].tolist()
        scores[name] = _binary_metrics(labels[1], p)['brier']
    selected = min(scores, key=lambda name: (scores[name], name))
    model = candidates[selected]
    def raw(features):
        return [prior]*len(features) if model is None else model.predict_proba(features)[:, 1].tolist()
    # Sigmoid fit uses calibration only, after candidate selection is frozen.
    def logits(values):
        return [[math.log(max(min(p, 1-1e-8), 1e-8)/(1-max(min(p, 1-1e-8), 1e-8)))] for p in values]
    calibrator = LogisticRegression(C=1., max_iter=1000, random_state=0)
    calibrator.fit(logits(raw(x[2])), labels[2])
    p_test = calibrator.predict_proba(logits(raw(x[3])))[:, 1].tolist()
    p_now = float(calibrator.predict_proba(logits(raw([current['features']])))[0, 1])
    return dict(status='shadow_probability', event='exact supplier quote declines at least 5% by target day',
        selected_model=selected, selection_brier=scores, probability=p_now,
        calibration='separate chronological sigmoid fit; no temporal validity guarantee',
        evaluation=_binary_metrics(labels[3], p_test),
        constant_event_rate_evaluation=_binary_metrics(labels[3], [prior]*len(test)),
        automatic_warning=False)


def evaluate(request):
    required = {'context', 'observations', 'decision_at', 'target_date', 'packages', 'method'}
    if not isinstance(request, dict) or set(request) != required or request['method'] != 'probabilistic_tournament':
        raise ValueError('Use the supplier schema and probabilistic_tournament method')
    cohort = context(request['context']); decision = stamp(request['decision_at'])
    target = date.fromisoformat(request['target_date']); horizon = (target-decision.date()).days
    packages = integer(request['packages'], True)
    if not 1 <= horizon <= 30 or not int(cohort['min_packages']) <= packages <= int(cohort['max_packages']):
        raise ValueError('Use a 1–30 day horizon and exact quantity tier')
    rows = [r for r in observations(request['observations']) if stamp(r['available_at']) <= decision]
    if any(r['site_id'] != cohort['site_id'] for r in rows):
        raise ValueError('Cross-clinic pooling is not supported')
    types = {r['data_type'] for r in rows}
    if len(types) > 1:
        raise ValueError('Never pool real and synthetic observations')
    for row in rows:
        ml._price(row['landed_price_per_package'])
    result = dict(model_version=VERSION, shadow_only=True, operational_approval=False,
        market_validated=False, data_type=next(iter(types), 'unavailable'), context=cohort,
        decision_at=decision.isoformat(), target_date=target.isoformat(), horizon_days=horizon,
        input_sha256=digest(rows), prediction=None,
        limitations=['CMS reimbursement is not a supplier quote.',
            'Temporal dependence and regime change can invalidate nominal interval coverage.',
            'One chronological evaluation is not independent prospective validation.',
            'Obtain a current firm quote; forecasts do not establish availability or purchase eligibility.'])
    history = daily(rows, decision, cohort)
    if len(history) < 8:
        return dict(result, status='insufficient_history')
    if (decision.date()-date.fromisoformat(history[-1]['observed_on'])).days > 30:
        return dict(result, status='stale_history')
    # All fit/selection/calibration/evaluation is the exact requested context.
    exact = [r for r in rows if ml._key(r) == ml._key(cohort)]
    data = ml.samples(exact, horizon)
    for row in data:
        row['features'] = features(daily(exact, row['origin'], cohort), row['origin'], horizon)
    blocks = split(data)
    result['split_counts'] = dict(zip(('fit', 'selection', 'calibration', 'evaluation'), map(len, blocks)))
    if any(len(b) < minimum for b, minimum in zip(blocks, MIN_COUNTS)):
        return dict(result, status='insufficient_comparable_history')
    train, tune, calibration, test = blocks
    x = [[r['features'] for r in b] for b in blocks]
    y = [r['y'] for r in train]
    fitted, selection = {}, {}
    for name in MODELS:
        model = Distribution(name).fit(x[0], y)
        selection[name] = _selection_score(tune, model.predict(x[1]))
        fitted[name] = model
    selected = min(MODELS, key=lambda name: (selection[name], MODELS.index(name)))
    board = []
    current = dict(baseline=ml._price(history[-1]['landed_price_per_package']),
                   features=features(history, decision, horizon))
    selected_interval = None
    for name in MODELS:
        model = fitted[name]
        correction = radius(calibration, model.predict(x[2]))
        if correction is None:
            raise ValueError('Insufficient calibration rank')
        board.append(dict(model=name, selection_score=selection[name],
            correction_log_return=correction, evaluation=_metrics(test, model.predict(x[3]), correction)))
        if name == selected:
            selected_interval = _interval(current, model.predict([current['features']])[0], correction)
    policy = guarded_policy(train, calibration, test, current, decision, fitted[selected])
    low, point, high = policy.pop('current_interval')
    audits = {name: dict(origin_start=b[0]['origin'].isoformat(), origin_end=b[-1]['origin'].isoformat(),
        last_label_at=max(r['label_at'] for r in b).isoformat(), outcome_ids=[r['outcome_id'] for r in b])
        for name, b in zip(('fit', 'selection', 'calibration', 'evaluation'), blocks)}
    selected_metrics = next(r['evaluation'] for r in board if r['model'] == selected)
    baseline_metrics = next(r['evaluation'] for r in board if r['model'] == 'last_quote')
    risk = _risk(train, tune, calibration, test, current)
    if outside_support(current, support_bounds(train)) and risk.get('probability') is not None:
        risk.update(status='out_of_training_support', probability=None)
    unsupported = policy['current_fallback_to_last_quote']
    return dict(result, status='out_of_training_support' if unsupported else 'shadow_research', selected_model=selected,
        selection_rule='Minimum selection-block weighted interval/median score in log-return space; predeclared simpler-candidate order for exact ties',
        prediction=None if unsupported else ml._money(point),
        range_low=None if unsupported else ml._money(low, rounding=ROUND_FLOOR),
        range_high=None if unsupported else ml._money(high, rounding=ROUND_CEILING), nominal_coverage=.9,
        last_known_price=ml._money(current['baseline']),
        raw_model_prediction=ml._money(selected_interval[1]), guarded_policy=policy,
        paired_error_diagnostic=paired_block_diagnostic(test, policy['evaluation_rows'], horizon),
        leaderboard=board, split_audit=audits,
        evaluation_rows=_evaluation_rows(test, fitted[selected].predict(x[3]),
            next(r['correction_log_return'] for r in board if r['model'] == selected)),
        evaluation_beats_baseline=dict(mae=float(selected_metrics['mae_usd']) < float(baseline_metrics['mae_usd']),
            interval_score=float(selected_metrics['mean_interval_score_usd']) < float(baseline_metrics['mean_interval_score_usd'])),
        decline_risk=risk)
