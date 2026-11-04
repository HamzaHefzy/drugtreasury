import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from drugtreasury.evidence_book import EvidenceBook

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/pilot_value_example.json'


class EvidenceBookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.tmp.name)/'book.sqlite3')
        self.now = datetime(2026,10,2,10,tzinfo=timezone.utc)
        self.book = EvidenceBook(self.path, clock=lambda:self.now)
        self.base = json.loads(FIXTURE.read_text())

    def tearDown(self):
        self.book.close(); self.tmp.cleanup()

    def prepare(self, suffix='', practice='p'):
        q = copy.deepcopy(self.base)
        q['cycle_id'] += suffix
        event = q['purchases'][0]
        event['event_id'] += suffix
        event['purchase_reference'] += suffix
        baseline = event.pop('counterfactual'); baseline.pop('recorded_at')
        receipt = self.book.freeze(practice,event['event_id'],baseline,event['advice_at'])
        return q,{event['event_id']:receipt['intent_id']},receipt

    def finish(self):
        self.now = datetime(2026,11,1,tzinfo=timezone.utc)

    def test_freeze_server_time_idempotence_conflict_and_no_backdating(self):
        q,ids,frozen = self.prepare()
        self.assertEqual(frozen['counterfactual']['recorded_at'],'2026-10-02T10:00:00Z')
        self.finish()
        baseline = copy.deepcopy(frozen['counterfactual']); baseline.pop('recorded_at')
        self.assertEqual(self.book.freeze('p',q['purchases'][0]['event_id'],baseline,frozen['advice_at']),frozen)
        baseline['all_in_cost']='999'
        with self.assertRaisesRegex(ValueError,'conflict'):
            self.book.freeze('p',q['purchases'][0]['event_id'],baseline,frozen['advice_at'])
        with self.assertRaises(ValueError):self.book.freeze('p','retro',frozen['counterfactual'],frozen['advice_at'])
        with self.assertRaises(ValueError):self.book.freeze('p','late',baseline,frozen['advice_at'])

    def test_invalid_baselines_block(self):
        for field,value in [('ndc','123'),('quantity','-1'),('all_in_complete',False),('currency','EUR'),('source','')]:
            baseline=copy.deepcopy(self.base['purchases'][0]['counterfactual']);baseline.pop('recorded_at');baseline[field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):self.book.freeze('p',field,baseline,self.base['purchases'][0]['advice_at'])
        self.assertEqual(self.book.report('p')['intents'],[])

    def test_record_snapshot_replay_conflict_and_input_not_mutated(self):
        q,ids,receipt=self.prepare();before=copy.deepcopy(q);self.finish()
        record=self.book.record('p',q,ids)
        self.assertEqual(record['report']['net_value'],'190.00')
        self.assertEqual(record['request']['purchases'][0]['counterfactual'],receipt['counterfactual'])
        self.assertEqual(q,before)
        self.assertEqual(self.book.record('p',q,ids),record)
        self.assertEqual(self.book.report('p',q['cycle_id']),record)
        q['program_costs']['incremental_fees']='21'
        with self.assertRaisesRegex(ValueError,'conflict'):self.book.record('p',q,ids)
        json.dumps(record,allow_nan=False)

    def test_chronology_and_frozen_baseline_mismatch(self):
        q,ids,receipt=self.prepare()
        with self.assertRaises(ValueError):self.book.record('p',q,ids)
        self.finish()
        for change in ('baseline','advice','execution','future_cycle'):
            bad=copy.deepcopy(q)
            if change=='baseline':bad['purchases'][0]['counterfactual']={**receipt['counterfactual'],'all_in_cost':'1'}
            if change=='advice':bad['purchases'][0]['advice_at']='2026-10-02T13:00:00Z'
            if change=='execution':bad['purchases'][0]['executed_at']='2026-10-02T11:00:00Z'
            if change=='future_cycle':bad['cycle_ended_at']='2027-01-01T00:00:00Z'
            with self.subTest(change=change),self.assertRaises(ValueError):self.book.record('p',bad,ids)
        self.assertEqual(self.book.report('p')['cycles'],[])

    def test_practice_scope_and_scoped_replays(self):
        q,a,_=self.prepare(practice='a'); other,b,_=self.prepare(practice='b');self.finish()
        with self.assertRaises(ValueError):self.book.record('b',q,a)
        self.book.record('a',q,a);self.book.record('b',other,b)
        self.assertEqual(len(self.book.report('a')['cycles']),1)
        self.assertEqual(self.book.report('unknown')['cycles'],[])
        with self.assertRaises(ValueError):self.book.report('unknown',q['cycle_id'])

    def test_cross_cycle_credit_id_and_memo_alias_reuse(self):
        a,ai,_=self.prepare('-a');b,bi,_=self.prepare('-b');self.finish();self.book.record('p',a,ai)
        for alias in (False,True):
            trial=copy.deepcopy(b)
            if alias:trial['recovered_credits'][0]['credit_id']='renamed-credit'
            with self.subTest(alias=alias),self.assertRaisesRegex(ValueError,'reserved'):self.book.record('p',trial,bi)
        self.assertEqual(len(self.book.report('p')['cycles']),1)

    def test_negative_purchase_reference_also_reserved(self):
        a,ai,_=self.prepare('-a');b,bi,_=self.prepare('-b')
        a['purchases'][0]['actual']['all_in_cost']='1200'
        a['recovered_credits']=[];b['recovered_credits']=[]
        b['purchases'][0]['purchase_reference']=a['purchases'][0]['purchase_reference']
        self.finish();r=self.book.record('p',a,ai)
        self.assertEqual(r['report']['decision'],'negative_pilot')
        with self.assertRaisesRegex(ValueError,'reserved'):self.book.record('p',b,bi)

    def test_atomic_claim_rollback(self):
        a,ai,_=self.prepare('-a');b,bi,_=self.prepare('-b');c,ci,_=self.prepare('-c')
        self.finish();self.book.record('p',a,ai)
        fresh=copy.deepcopy(b['recovered_credits'][0]);fresh.update(credit_id='a-fresh',reference='a-fresh-memo')
        b['recovered_credits'].insert(0,fresh)
        with self.assertRaises(ValueError):self.book.record('p',b,bi)
        self.assertEqual(len(self.book.report('p')['cycles']),1)
        c['recovered_credits']=[fresh]
        self.book.record('p',c,ci)
        self.assertEqual(len(self.book.report('p')['cycles']),2)

    def test_embedded_credit_and_rebate_sources_reserved(self):
        a,ai,_=self.prepare('-a');b,bi,_=self.prepare('-b')
        a['recovered_credits']=[]
        a['purchases'][0]['actual']['rebates']=[{'reference':'embedded','source_reference':'memo-embedded','amount':'10','unconditional':True}]
        b['recovered_credits'][0].update(credit_id='alias',reference='memo-embedded')
        self.finish();self.book.record('p',a,ai)
        with self.assertRaisesRegex(ValueError,'reserved'):self.book.record('p',b,bi)

    def test_embedded_credit_requires_source_pair(self):
        q,ids,_=self.prepare();q['purchases'][0]['purchase_credit_ids']=['embedded'];self.finish()
        with self.assertRaisesRegex(ValueError,'purchase_credit_sources'):self.book.record('p',q,ids)
        q['purchases'][0]['purchase_credit_sources']={'embedded':'embedded-memo'}
        self.book.record('p',q,ids)

    def test_sql_snapshots_and_claims_cannot_be_modified(self):
        q,ids,_=self.prepare();self.finish();self.book.record('p',q,ids)
        db=sqlite3.connect(self.path)
        try:
            for table in ('evidence_intents','evidence_cycles','evidence_claims'):
                for statement in (f'DELETE FROM {table}',f'UPDATE {table} SET practice_id=practice_id'):
                    with self.subTest(statement=statement),self.assertRaises(sqlite3.IntegrityError):db.execute(statement)
                    db.rollback()
        finally:db.close()
        self.assertEqual(len(self.book.report('p')['cycles']),1)


    def test_same_intent_cannot_be_reused_with_renamed_invoice(self):
        q,ids,_=self.prepare();self.finish();self.book.record('p',q,ids)
        q['cycle_id']='renamed-cycle';q['purchases'][0]['purchase_reference']='renamed-invoice';q['recovered_credits']=[]
        with self.assertRaisesRegex(ValueError,'reserved'):self.book.record('p',q,ids)
        self.assertEqual(len(self.book.report('p')['cycles']),1)

    def test_same_cycle_credit_memo_alias_cannot_inflate_value(self):
        q,ids,_=self.prepare()
        q['purchases'][0]['actual']['rebates']=[{'reference':'different-id','source_reference':q['recovered_credits'][0]['reference'],'amount':'50','unconditional':True}]
        self.finish()
        with self.assertRaisesRegex(ValueError,'within this cycle'):self.book.record('p',q,ids)
        self.assertEqual(self.book.report('p')['cycles'],[])


    def test_sql_replace_cannot_bypass_immutability(self):
        q,ids,_=self.prepare();self.finish();self.book.record('p',q,ids)
        before=self.book.report('p')
        db=sqlite3.connect(self.path)
        try:
            self.assertEqual(db.execute('PRAGMA recursive_triggers').fetchone()[0],0)
            for table in ('evidence_intents','evidence_cycles','evidence_claims'):
                record=db.execute(f'SELECT * FROM {table} LIMIT 1').fetchone()
                placeholders=','.join('?' for _ in record)
                with self.subTest(table=table),self.assertRaises(sqlite3.IntegrityError):
                    db.execute(f'INSERT OR REPLACE INTO {table} VALUES({placeholders})',record)
                db.rollback()
        finally:db.close()
        self.assertEqual(self.book.report('p'),before)
