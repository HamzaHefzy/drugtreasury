"""Local append-only prospective quote ML trial; no ordering or savings authority."""
import hashlib
import importlib.metadata
import json
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import sqlite3

from . import quote_ml
from . import quote_probabilistic
from .supplier import COHORT, daily, digest, observations, stamp, integer


class QuoteMLTrial:
    """Separate tables/protocol from the existing supplier QuoteTrial."""
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS quote_ml_predictions(
            id TEXT PRIMARY KEY, frozen_at TEXT NOT NULL, protocol_id TEXT NOT NULL,
            fingerprint TEXT NOT NULL, request_json TEXT NOT NULL, result_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS quote_ml_outcomes(
            id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL REFERENCES quote_ml_predictions(id),
            received_at TEXT NOT NULL, primary_outcome INTEGER NOT NULL, observation_json TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS one_primary_quote_ml_outcome
            ON quote_ml_outcomes(prediction_id) WHERE primary_outcome=1;
        ''')
        for table in ('quote_ml_predictions', 'quote_ml_outcomes'):
            for action in ('UPDATE', 'DELETE'):
                self.db.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{action} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'Append-only quote ML trial'); END")

    def close(self):
        self.db.close()

    def freeze(self, request):
        return self._freeze(request, datetime.now(timezone.utc), lambda: datetime.now(timezone.utc))

    def _freeze(self, request, now, receipt_clock=None):
        if not isinstance(request, dict):
            raise ValueError('ML trial request must be an object')
        method = request.get('method')
        if method == 'hist_gradient_boosting':
            algorithm, run = quote_ml, quote_ml.forecast
        elif method == 'probabilistic_tournament':
            algorithm, run = quote_probabilistic, quote_probabilistic.evaluate
        else:
            raise ValueError('Unsupported prospective ML method')
        decision = stamp(request['decision_at'])
        if not 0 <= (now - decision).total_seconds() <= 300:
            raise ValueError('Decision must be in the past five minutes; retrospective or future decisions cannot be frozen')
        if request['target_date'] <= now.date().isoformat():
            raise ValueError('Freeze before the exact target date')
        rows = observations(request['observations'])
        if any(stamp(row['available_at']) > decision for row in rows):
            raise ValueError('Remove observations unavailable at the declared decision')
        try:
            result = run(request)
        except quote_ml.MissingMLDependency:
            # Preserve an attempted decision as an abstention; never silently substitute a model.
            from .supplier import context
            cohort = context(request['context'])
            result = dict(model_version=algorithm.VERSION, method=request['method'], context=cohort,
                data_type=next(iter({r['data_type'] for r in rows}), 'unavailable'),
                decision_at=decision.isoformat(), target_date=request['target_date'],
                prediction=None, range_low=None, range_high=None, status='dependency_unavailable',
                shadow_only=True, operational_approval=False, market_validated=False)
        history = daily(rows, decision, result['context'])
        result['last_known_price'] = history[-1]['landed_price_per_package'] if history else None
        result['packages'] = str(integer(request['packages'], True))
        result['horizon_days'] = (datetime.fromisoformat(request['target_date']).date() - decision.date()).days
        try:
            sklearn_version = importlib.metadata.version('scikit-learn')
        except importlib.metadata.PackageNotFoundError:
            sklearn_version = 'unavailable'
        source_names = ('quote_ml_trial.py', 'quote_ml.py', 'supplier.py', 'arithmetic.py')
        if method == 'probabilistic_tournament':
            source_names += ('quote_probabilistic.py',)
        source = {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                  for name in source_names}
        manifest = dict(model_version=algorithm.VERSION, method=method, sources=source, sklearn_version=sklearn_version,
            rule='first locally received exact target/context outcome; abstentions retained; no revisions replacing primary')
        result['protocol_manifest'] = manifest
        protocol = digest(manifest)
        identity = digest(dict(protocol_id=protocol, context=result['context'], data_type=result['data_type'],
            decision_date=decision.date().isoformat(), target_date=result['target_date'], packages=result['packages']))
        fingerprint = digest(dict(protocol_id=protocol, request=request, result=result))
        if receipt_clock is not None:
            now = receipt_clock()
            if not 0 <= (now - decision).total_seconds() <= 300 or result['target_date'] <= now.date().isoformat():
                raise ValueError('Training completed outside the prospective freeze window; make a new decision')
        with self.db:
            old = self.db.execute('SELECT * FROM quote_ml_predictions WHERE id=?', (identity,)).fetchone()
            if old:
                if json.loads(old['request_json']) != request:
                    raise ValueError('A decision already exists for this context/date/tier; existing evidence cannot be replaced')
                return self._receipt(old, True)
            self.db.execute('INSERT INTO quote_ml_predictions VALUES(?,?,?,?,?,?)',
                (identity, now.isoformat(), protocol, fingerprint, json.dumps(request, sort_keys=True), json.dumps(result, sort_keys=True)))
        return self._receipt(self.db.execute('SELECT * FROM quote_ml_predictions WHERE id=?', (identity,)).fetchone(), False)

    @staticmethod
    def _receipt(row, replayed):
        result = json.loads(row['result_json'])
        return dict(prediction_id=row['id'], fingerprint=row['fingerprint'], protocol_id=row['protocol_id'],
            frozen_at=row['frozen_at'], status=result['status'], prediction=result['prediction'],
            target_date=result['target_date'], replayed=replayed, externally_timestamped=False,
            record_type='locally_frozen_shadow_ml_decision')

    def record(self, prediction_id, observation):
        return self._record(prediction_id, observation, datetime.now(timezone.utc))

    def _record(self, prediction_id, observation, now):
        frozen = self.db.execute('SELECT * FROM quote_ml_predictions WHERE id=?', (prediction_id,)).fetchone()
        if frozen is None:
            raise ValueError('Unknown frozen ML decision')
        result = json.loads(frozen['result_json'])
        actual = observations([observation])[0]
        quote_ml._price(actual['landed_price_per_package'])
        if any(actual[k] != result['context'][k] for k in COHORT) or actual['data_type'] != result['data_type']:
            raise ValueError('Outcome must match exact frozen context and real/synthetic evidence type')
        if actual['observed_on'] != result['target_date']:
            raise ValueError('Outcome must be an actual quote on the exact target date')
        if not stamp(frozen['frozen_at']) < stamp(actual['available_at']) <= now:
            raise ValueError('Outcome must first become available after freezing and no later than receipt')
        if now < stamp(frozen['frozen_at']):
            raise ValueError('Receipt cannot precede freeze')
        identity = digest(dict(prediction_id=prediction_id, observation=actual))
        with self.db:
            old = self.db.execute('SELECT * FROM quote_ml_outcomes WHERE id=?', (identity,)).fetchone()
            if old:
                return dict(outcome_id=identity, primary_outcome=bool(old['primary_outcome']), replayed=True)
            for row in self.db.execute('SELECT observation_json FROM quote_ml_outcomes WHERE prediction_id=?', (prediction_id,)):
                previous = json.loads(row['observation_json'])
                if previous['observation_id'] == actual['observation_id']:
                    raise ValueError('Conflicting immutable observation ID; revisions need distinct IDs')
            primary = not self.db.execute('SELECT 1 FROM quote_ml_outcomes WHERE prediction_id=? AND primary_outcome=1', (prediction_id,)).fetchone()
            self.db.execute('INSERT INTO quote_ml_outcomes VALUES(?,?,?,?,?)',
                (identity, prediction_id, now.isoformat(), int(primary), json.dumps(actual, sort_keys=True)))
        return dict(outcome_id=identity, primary_outcome=primary, replayed=False,
                    evidence='entered supplier quote; not independently supplier-verified')

    def report(self):
        groups = {}
        for frozen in self.db.execute('SELECT * FROM quote_ml_predictions ORDER BY frozen_at,id'):
            result = json.loads(frozen['result_json'])
            key = (frozen['protocol_id'], result['data_type'], digest(result['context']), result['horizon_days'], result['packages'])
            group = groups.setdefault(key, dict(protocol_id=key[0], data_type=key[1], context=result['context'],
                horizon_days=key[3], packages=key[4], protocol_manifest=result['protocol_manifest'], frozen=0, abstained=0, scored=0, outcomes_received=0,
                rows=[], market_validated=False, operational_approval=False))
            group['frozen'] += 1
            abstained = result['prediction'] is None
            group['abstained'] += int(abstained)
            actual = self.db.execute('SELECT * FROM quote_ml_outcomes WHERE prediction_id=? AND primary_outcome=1', (frozen['id'],)).fetchone()
            entry = dict(prediction_id=frozen['id'], fingerprint=frozen['fingerprint'], frozen_at=frozen['frozen_at'],
                target_date=result['target_date'], status=result['status'], prediction=result['prediction'],
                baseline=result['last_known_price'], actual=None, model_absolute_error=None,
                baseline_absolute_error=None, interval_covered=None, underquote=None)
            probability = result.get('decline_risk', {}).get('probability')
            entry.update(decline_probability=probability, observed_decline=None,
                         probability_squared_error=None)
            if actual:
                group['outcomes_received'] += 1
                price = Decimal(json.loads(actual['observation_json'])['landed_price_per_package'])
                entry.update(actual=str(price), outcome_received_at=actual['received_at'])
                if result['last_known_price'] is not None:
                    entry['baseline_absolute_error'] = str(abs(price-Decimal(result['last_known_price'])))
                    event = price <= Decimal(result['last_known_price'])*Decimal('.95')
                    entry['observed_decline'] = event
                    if probability is not None:
                        entry['probability_squared_error'] = str((Decimal(str(probability))-int(event))**2)
                if not abstained:
                    group['scored'] += 1
                    entry['model_absolute_error'] = str(abs(price-Decimal(result['prediction'])))
                    entry['underquote'] = price > Decimal(result['prediction'])
                    if result['range_low'] is not None and result['range_high'] is not None:
                        entry['interval_covered'] = Decimal(result['range_low']) <= price <= Decimal(result['range_high'])
            group['rows'].append(entry)
        for group in groups.values():
            comparable = [r for r in group['rows'] if r['model_absolute_error'] is not None]
            for field, name in [('model_absolute_error', 'model_mae'), ('baseline_absolute_error', 'last_quote_mae')]:
                errors = [Decimal(r[field]) for r in comparable if r[field] is not None]
                group[name] = str((sum(errors)/len(errors)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)) if errors else None
            covered = [r['interval_covered'] for r in comparable if r['interval_covered'] is not None]
            group['interval_coverage'] = sum(covered)/len(covered) if covered else None
            group['awaiting'] = group['frozen'] - group['outcomes_received']
            group['abstention_rate'] = group['abstained']/group['frozen']
            probability_rows = [r for r in group['rows'] if r['probability_squared_error'] is not None]
            group['probability_scored'] = len(probability_rows)
            group['decline_brier'] = str(sum(Decimal(r['probability_squared_error']) for r in probability_rows)/len(probability_rows)) if probability_rows else None
            group['decline_threshold_policies'] = []
            for threshold in (Decimal('.2'),Decimal('.5'),Decimal('.8')):
                group['decline_threshold_policies'].append(dict(threshold=str(threshold),
                    true_alarms=sum(r['observed_decline'] and Decimal(str(r['decline_probability'])) >= threshold for r in probability_rows),
                    false_alarms=sum(not r['observed_decline'] and Decimal(str(r['decline_probability'])) >= threshold for r in probability_rows),
                    missed_declines=sum(r['observed_decline'] and Decimal(str(r['decline_probability'])) < threshold for r in probability_rows)))
        return dict(trial='supplier-ml-local-prospective-1.0', groups=list(groups.values()),
            limitations=['Local timestamps are not independent attestations; a database administrator can alter storage.',
                'Primary means first locally received entered outcome, not proof of first supplier publication.',
                'Missing outcomes and abstentions remain visible. No operational approval or savings are established.'])
