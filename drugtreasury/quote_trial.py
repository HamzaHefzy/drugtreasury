"""Local append-only supplier forecast trial. No external supplier feed implied."""
import json
import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal
from .supplier import forecast, observations, COHORT, stamp, digest


class QuoteTrial:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS supplier_predictions(
            id TEXT PRIMARY KEY, frozen_at TEXT NOT NULL, protocol_id TEXT NOT NULL,
            data_type TEXT NOT NULL, request_json TEXT NOT NULL, result_json TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS supplier_outcomes(
            id TEXT PRIMARY KEY, prediction_id TEXT NOT NULL REFERENCES supplier_predictions(id),
            received_at TEXT NOT NULL, primary_outcome INTEGER NOT NULL,
            observation_json TEXT NOT NULL);
        CREATE UNIQUE INDEX IF NOT EXISTS one_primary_supplier_outcome
            ON supplier_outcomes(prediction_id) WHERE primary_outcome=1;
        ''')
        for table in ('supplier_predictions', 'supplier_outcomes'):
            for action in ('UPDATE', 'DELETE'):
                self.db.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{action} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'Append-only supplier trial'); END")
        self.db.execute('PRAGMA foreign_keys=ON')

    def close(self):
        self.db.close()

    def freeze(self, request):
        return self._freeze(request, datetime.now(timezone.utc), lambda: datetime.now(timezone.utc))

    def _freeze(self, request, now, receipt_clock=None):
        """Clock injection is internal for tests; callers cannot submit a clock."""
        decision = stamp(request['decision_at'])
        if not 0 <= (now - decision).total_seconds() <= 300:
            raise ValueError('Decision must be in the past five minutes; no retrospective or future freeze')
        result = forecast(request)
        if result['prediction'] is None:
            raise ValueError('Cannot freeze a missing supplier estimate')
        if result['target_date'] <= now.date().isoformat():
            raise ValueError('Freeze only before the target purchase date')
        if any(stamp(r['available_at']) > decision for r in request['observations']):
            raise ValueError('Remove observations unavailable at the declared decision before freezing the trial')
        source = hashlib.sha256(Path(__file__).with_name('supplier.py').read_bytes()).hexdigest()
        protocol = digest({'model_version':result['model_version'], 'method':result['method'],
                           'source_sha256':source,
                           'arithmetic_sha256':hashlib.sha256(Path(__file__).with_name('arithmetic.py').read_bytes()).hexdigest(),
                           'rule':'first-received exact-context quote on exact target date; no revisions replacing primary'})
        identity = digest({'context':result['context'],'protocol':protocol,'data_type':result['data_type'],'decision_date':result['decision_at'][:10],
                           'target_date':result['target_date'],'packages':result['packages']})
        if receipt_clock is not None:
            now = receipt_clock()
            if not 0 <= (now - decision).total_seconds() <= 300 or result['target_date'] <= now.date().isoformat():
                raise ValueError('Forecast completed outside the prospective freeze window; make a new decision')
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO supplier_predictions VALUES(?,?,?,?,?,?)',
                            (identity, now.isoformat(), protocol, result['data_type'],
                             json.dumps(request,sort_keys=True),json.dumps(result,sort_keys=True)))
        stored=self.db.execute('SELECT result_json,frozen_at FROM supplier_predictions WHERE id=?',(identity,)).fetchone()
        result=json.loads(stored['result_json'])
        return {'prediction_id':identity, 'protocol_id':protocol, 'frozen_at':stored['frozen_at'], 'record_type':'locally_frozen_shadow_prediction',
                'data_type':result['data_type'], 'prediction':result['prediction'],
                'target_date':result['target_date'], 'externally_timestamped':False}

    def record(self, prediction_id, observation):
        return self._record(prediction_id, observation, datetime.now(timezone.utc))

    def _record(self, prediction_id, observation, now):
        frozen = self.db.execute('SELECT * FROM supplier_predictions WHERE id=?',(prediction_id,)).fetchone()
        if frozen is None:raise ValueError('Unknown supplier forecast')
        result = json.loads(frozen['result_json'])
        actual = observations([observation])[0]
        if any(actual[k] != result['context'][k] for k in COHORT) or actual['data_type'] != result['data_type']:
            raise ValueError('Outcome must match the exact frozen purchasing cohort and evidence type')
        if actual['observed_on'] != result['target_date']:
            raise ValueError('Record an actual quote on the exact target date; no nearest-date substitution')
        if stamp(actual['available_at']) > now or actual['observed_on'] > now.date().isoformat():
            raise ValueError('Outcome is not yet available')
        identity = digest({'prediction_id':prediction_id,'observation':actual})
        with self.db:
            exists = self.db.execute('SELECT * FROM supplier_outcomes WHERE id=?',(identity,)).fetchone()
            if exists:return {'outcome_id':identity,'primary_outcome':bool(exists['primary_outcome']),'replayed':True}
            for previous in self.db.execute('SELECT observation_json FROM supplier_outcomes WHERE prediction_id=?',(prediction_id,)):
                original=json.loads(previous['observation_json'])
                if original['observation_id']==actual['observation_id'] and original!=actual:
                    raise ValueError('Conflicting immutable outcome observation ID; use a distinct revision ID')
            primary = not self.db.execute('SELECT 1 FROM supplier_outcomes WHERE prediction_id=? AND primary_outcome=1',(prediction_id,)).fetchone()
            self.db.execute('INSERT INTO supplier_outcomes VALUES(?,?,?,?,?)',
                            (identity,prediction_id,now.isoformat(),int(primary),json.dumps(actual,sort_keys=True)))
        return {'outcome_id':identity,'primary_outcome':primary,'replayed':False,
                'evidence':'entered supplier quote; not automatically verified with supplier'}

    def report(self):
        groups = {}
        for row in self.db.execute('SELECT * FROM supplier_predictions ORDER BY frozen_at,id'):
            result = json.loads(row['result_json']); key = (row['protocol_id'],row['data_type'],digest(result['context']),result['horizon_days'],result['packages'])
            group = groups.setdefault(key, {'protocol_id':key[0], 'data_type':key[1], 'context':result['context'],'horizon_days':key[3],'packages':key[4], 'frozen':0,
                                           'scored':0, 'rows':[], 'market_validated':False})
            group['frozen'] += 1
            actual = self.db.execute('SELECT * FROM supplier_outcomes WHERE prediction_id=? AND primary_outcome=1',(row['id'],)).fetchone()
            if not actual:continue
            observation = json.loads(actual['observation_json']); price = Decimal(observation['landed_price_per_package'])
            group['scored'] += 1
            group['rows'].append({'prediction_id':row['id'], 'target_date':result['target_date'],
                                  'prediction':result['prediction'],'actual':str(price),
                                  'model_absolute_error':str(abs(price-Decimal(result['prediction']))),
                                  'baseline_absolute_error':str(abs(price-Decimal(result['last_known_price']))),
                                  'underquote':price > Decimal(result['prediction']),
                                  'above_residual_range':None if result['range_high'] is None else price > Decimal(result['range_high']),
                                  'outcome_received_at':actual['received_at']})
        for group in groups.values():
            group['distinct_target_dates']=len({r['target_date'] for r in group['rows']})
            n = group['scored']; group['awaiting'] = group['frozen'] - n
            for field,prefix in [('model_absolute_error','model'),('baseline_absolute_error','last_quote')]:
                group[prefix+'_mae'] = str((sum(Decimal(r[field]) for r in group['rows']) / n).quantize(Decimal('.01'))) if n else None
        return {'trial':'supplier-private-shadow-1.0','groups':list(groups.values()),
                'limitations':['First received entered quote is primary; later quotes remain separate.',
                               'Local database timestamps are not independent third-party attestations.',
                               'No supplier connection or market edge is implied. Synthetic outcomes are never pooled with real data.']}
