"""Append-only local pilot evidence receipts, not external evidence attestation."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import hashlib
import json
import sqlite3
from .pilot_value import score_pilot


def _json(value):
    try:
        return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError('Expected JSON-safe input') from exc


def _hash(value):
    return hashlib.sha256(_json(value).encode()).hexdigest()


def _id(value):
    if not isinstance(value, str) or not value.strip() or value != value.strip() or len(value) > 500:
        raise ValueError('Expected nonempty identity string without surrounding whitespace (maximum 500 characters)')
    return value


def _time(value):
    if not isinstance(value, str):
        raise ValueError('Expected timezone-aware ISO timestamp')
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None:
            raise ValueError()
        return parsed.astimezone(timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ValueError('Expected timezone-aware ISO timestamp') from exc


def _stamp(value):
    return value.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')


class EvidenceBook:
    """One local SQLite registry. Practice labels scope data; they are not authorization."""
    def __init__(self, db_path, clock=None):
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._db = sqlite3.connect(db_path, isolation_level=None, timeout=10)
        self._db.row_factory = sqlite3.Row
        self._db.execute('PRAGMA foreign_keys=ON')
        self._db.executescript('''
            CREATE TABLE IF NOT EXISTS evidence_intents (
                practice_id TEXT NOT NULL, event_id TEXT NOT NULL, intent_id TEXT NOT NULL,
                input_sha256 TEXT NOT NULL, snapshot TEXT NOT NULL,
                PRIMARY KEY(practice_id,event_id), UNIQUE(practice_id,intent_id));
            CREATE TABLE IF NOT EXISTS evidence_cycles (
                practice_id TEXT NOT NULL, cycle_id TEXT NOT NULL,
                input_sha256 TEXT NOT NULL, snapshot TEXT NOT NULL,
                PRIMARY KEY(practice_id,cycle_id));
            CREATE TABLE IF NOT EXISTS evidence_claims (
                practice_id TEXT NOT NULL, namespace TEXT NOT NULL, token TEXT NOT NULL,
                cycle_id TEXT NOT NULL,
                PRIMARY KEY(practice_id,namespace,token),
                FOREIGN KEY(practice_id,cycle_id) REFERENCES evidence_cycles(practice_id,cycle_id));
        ''')
        for table in ('evidence_intents', 'evidence_cycles', 'evidence_claims'):
            for operation in ('UPDATE', 'DELETE'):
                self._db.execute(f'''CREATE TRIGGER IF NOT EXISTS {table}_{operation.lower()}_immutable
                    BEFORE {operation} ON {table} BEGIN SELECT RAISE(ABORT,'Evidence is append-only'); END''')

        conflicts = {
            'evidence_intents': '(practice_id=NEW.practice_id AND event_id=NEW.event_id) OR (practice_id=NEW.practice_id AND intent_id=NEW.intent_id)',
            'evidence_cycles': 'practice_id=NEW.practice_id AND cycle_id=NEW.cycle_id',
            'evidence_claims': 'practice_id=NEW.practice_id AND namespace=NEW.namespace AND token=NEW.token',
        }
        for table, predicate in conflicts.items():
            self._db.execute(f"""CREATE TRIGGER IF NOT EXISTS {table}_replace_immutable
                BEFORE INSERT ON {table} WHEN EXISTS(SELECT 1 FROM {table} WHERE {predicate})
                BEGIN SELECT RAISE(ABORT,'Evidence replacement is forbidden'); END""")

    def close(self):
        self._db.close()

    def _now(self):
        value = self._clock()
        if not isinstance(value, datetime) or value.tzinfo is None:
            raise ValueError('Registry clock must return timezone-aware datetime')
        return value.astimezone(timezone.utc)

    @contextmanager
    def _transaction(self):
        self._db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self._db.execute('COMMIT')
        except BaseException:
            self._db.execute('ROLLBACK')
            raise

    def freeze(self, practice_id, event_id, counterfactual, advice_at):
        """Receive an intent BEFORE future advice; recorded_at is exclusively server supplied."""
        practice_id, event_id = _id(practice_id), _id(event_id)
        if not isinstance(counterfactual, dict) or 'recorded_at' in counterfactual:
            raise ValueError('Counterfactual must be an object without recorded_at; the registry supplies receipt time')
        baseline = json.loads(_json(counterfactual))
        advice = _time(advice_at)
        original = {'counterfactual': baseline, 'advice_at': _stamp(advice)}
        digest = _hash(original)
        with self._transaction():
            previous = self._db.execute('SELECT input_sha256,snapshot FROM evidence_intents WHERE practice_id=? AND event_id=?', (practice_id,event_id)).fetchone()
            if previous:
                if previous['input_sha256'] != digest:
                    raise ValueError('Intent conflict: event already frozen with different content')
                return json.loads(previous['snapshot'])
            now = self._now()
            if advice <= now:
                raise ValueError('Advice must be strictly after the registry receipt time')
            baseline['recorded_at'] = _stamp(now)
            # Validate against the unchanged scorecard, including exact baseline fields/rebates.
            probe = {'cycle_id':'validation', 'synthetic':True,
                     'cycle_started_at':_stamp(now), 'cycle_ended_at':_stamp(advice),
                     'acceptance':{'agreed_at':_stamp(now-timedelta(seconds=1)), 'minimum_net_value':'0', 'minimum_execution_coverage':'1', 'minimum_evidenced_executions':'1'},
                     'program_costs':{'staff':[], 'incremental_fees':'0', 'setup_allocation':'0'}, 'changed_spend':'0',
                     'purchases':[{'event_id':event_id,'status':'executed','purchase_reference':'validation',
                         'advice_at':_stamp(advice),'executed_at':_stamp(advice), 'counterfactual':baseline,
                         'actual':{**baseline,'rebates':[],'eligible':True,'eligibility_source':'validation',
                             'eligibility_effective_at':_stamp(now),'eligibility_expires_at':_stamp(advice)}}]}
            try:
                checked = score_pilot(probe)
            except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as exc:
                raise ValueError('Invalid counterfactual: ' + str(exc)) from exc
            if not checked['evidenced_executions']:
                raise ValueError('Invalid counterfactual: ' + _json(checked['missing_purchase_evidence']))
            snapshot = {'practice_id':practice_id,'event_id':event_id,
                        'intent_id':_hash({'practice_id':practice_id,'event_id':event_id,'input_sha256':digest}),
                        'recorded_at':_stamp(now),'advice_at':_stamp(advice),
                        'counterfactual':baseline,'input_sha256':digest,
                        'boundary':'Local server receipt of caller evidence; not external verification.'}
            snapshot['snapshot_sha256'] = _hash(snapshot)
            self._db.execute('INSERT INTO evidence_intents VALUES(?,?,?,?,?)', (practice_id,event_id,snapshot['intent_id'],digest,_json(snapshot)))
            return snapshot

    def record(self, practice_id, request, intent_ids):
        """Finalize a completed cycle atomically; replay identical content, never overwrite."""
        practice_id = _id(practice_id)
        if not isinstance(request, dict) or not isinstance(intent_ids, dict):
            raise ValueError('Expected request and event-to-intent mapping objects')
        q = json.loads(_json(request))
        cycle_id = _id(q.get('cycle_id'))
        events = q.get('purchases', [])
        if not isinstance(events, list) or not all(isinstance(e,dict) for e in events):
            raise ValueError('purchases must be an array of objects')
        event_ids = [_id(e.get('event_id')) for e in events]
        if len(event_ids) != len(set(event_ids)) or set(event_ids) != set(intent_ids):
            raise ValueError('Exactly one intent mapping is required for every distinct purchase event')
        with self._transaction():
            for event in events:
                frozen = self._db.execute('SELECT snapshot FROM evidence_intents WHERE practice_id=? AND event_id=? AND intent_id=?',
                    (practice_id,event['event_id'],_id(intent_ids[event['event_id']]))).fetchone()
                if not frozen:
                    raise ValueError('Unknown frozen intent in this practice for event ' + event['event_id'])
                frozen = json.loads(frozen['snapshot'])
                if 'counterfactual' in event and _json(event['counterfactual']) != _json(frozen['counterfactual']):
                    raise ValueError('Counterfactual differs from immutable frozen intent')
                if _time(event.get('advice_at')) != _time(frozen['advice_at']):
                    raise ValueError('Advice differs from frozen planned advice')
                event['counterfactual'] = frozen['counterfactual']
                event['advice_at'] = frozen['advice_at']
            digest = _hash({'request':q,'intent_ids':intent_ids})
            previous = self._db.execute('SELECT input_sha256,snapshot FROM evidence_cycles WHERE practice_id=? AND cycle_id=?', (practice_id,cycle_id)).fetchone()
            if previous:
                if previous['input_sha256'] != digest:
                    raise ValueError('Cycle conflict: already finalized with different content')
                return json.loads(previous['snapshot'])
            now = self._now()
            try:
                if _time(q['cycle_ended_at']) > now or _time(q['cycle_started_at']) > now:
                    raise ValueError('Cycle must be complete at server receipt time')
                for event in events:
                    executed = _time(event.get('executed_at'))
                    if executed > now or executed < _time(event['advice_at']):
                        raise ValueError('Execution must follow advice and cannot be in the future')
                report = score_pilot(q)
            except (KeyError, TypeError, AttributeError, ValueError, OverflowError) as exc:
                raise ValueError('Invalid completed cycle: ' + str(exc)) from exc
            claims = {}
            def reserve(namespace, token, owner):
                key = (namespace, _id(token))
                if key in claims and claims[key] != owner:
                    raise ValueError('Evidence identity reused within this cycle')
                claims[key] = owner
            valid_events = {e['event_id'] for e in report['evidenced_executions']}
            for event in events:
                # A losing executed event consumes the invoice line just like a profitable one.
                if event['event_id'] in valid_events:
                    reserve('purchase',event.get('purchase_reference'),'purchase:'+event['event_id'])
                    reserve('intent',intent_ids[event['event_id']],'purchase:'+event['event_id'])
                for index, token in enumerate(event.get('purchase_credit_ids', [])):
                    sources = event.get('purchase_credit_sources', {})
                    if not isinstance(sources, dict) or token not in sources:
                        raise ValueError('Embedded purchase credit needs purchase_credit_sources[credit_id]')
                    owner='embedded:'+event['event_id']+':'+str(index)
                    reserve('credit',token,owner);reserve('credit',sources[token],owner)
                for side in ('counterfactual','actual'):
                    for index, rebate in enumerate(event.get(side,{}).get('rebates',[])):
                        if rebate.get('unconditional') is True:
                            owner='rebate:'+event['event_id']+':'+side+':'+str(index)
                            reserve('credit',rebate.get('reference'),owner);reserve('credit',rebate.get('source_reference'),owner)
            for index, credit in enumerate(q.get('recovered_credits',[])):
                # Reserve submitted identities even when scorecard excludes their benefit.
                reserve('credit',credit.get('credit_id'),'recovery:'+str(index))
                reserve('credit',credit.get('reference'),'recovery:'+str(index))
            snapshot = {'practice_id':practice_id,'cycle_id':cycle_id,'received_at':_stamp(now),
                        'request':q,'intent_ids':deepcopy(intent_ids),'report':report,'input_sha256':digest,
                        'request_sha256':_hash(q),'report_sha256':_hash(report),
                        'boundary':'Immutable local receipt and entered-evidence arithmetic; no external attestation, cash or bank proof.'}
            snapshot['snapshot_sha256'] = _hash(snapshot)
            self._db.execute('INSERT INTO evidence_cycles VALUES(?,?,?,?)',(practice_id,cycle_id,digest,_json(snapshot)))
            try:
                for namespace, token in sorted(claims):
                    self._db.execute('INSERT INTO evidence_claims VALUES(?,?,?,?)',(practice_id,namespace,token,cycle_id))
            except sqlite3.IntegrityError as exc:
                raise ValueError('Evidence identity already reserved by another cycle in this practice') from exc
            return snapshot

    def report(self, practice_id, cycle_id=None):
        """Read detailed stored snapshots for exactly one practice."""
        practice_id = _id(practice_id)
        if cycle_id is not None:
            row = self._db.execute('SELECT snapshot FROM evidence_cycles WHERE practice_id=? AND cycle_id=?',(practice_id,_id(cycle_id))).fetchone()
            if not row:
                raise ValueError('Unknown cycle in this practice')
            return json.loads(row['snapshot'])
        return {'practice_id':practice_id,
                'intents':[json.loads(r['snapshot']) for r in self._db.execute('SELECT snapshot FROM evidence_intents WHERE practice_id=? ORDER BY event_id',(practice_id,))],
                'cycles':[json.loads(r['snapshot']) for r in self._db.execute('SELECT snapshot FROM evidence_cycles WHERE practice_id=? ORDER BY cycle_id',(practice_id,))],
                'boundary':'Practice scope is a local lookup label, not tenant authorization or external verification.'}
