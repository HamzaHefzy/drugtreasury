import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import datetime, timezone
from drugtreasury.quote_trial import QuoteTrial

ROOT=Path(__file__).resolve().parent.parent


class SupplierTrialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.trial=QuoteTrial(Path(self.tmp.name)/'trial.sqlite3')
        self.request=json.loads((ROOT/'fixtures/supplier_forecast.json').read_text())
        self.now=datetime(2026,11,3,10,tzinfo=timezone.utc)
    def tearDown(self):self.trial.close();self.tmp.cleanup()
    def outcome(self):
        actual=copy.deepcopy(self.request['observations'][-1])
        actual.update(observation_id='ACTUAL-TARGET',observed_on='2026-11-10',available_at='2026-11-10T09:05:00Z',landed_price_per_package='47')
        return actual
    def test_freeze_idempotence_no_backdating_and_no_future_history(self):
        a=self.trial._freeze(self.request,self.now);b=self.trial._freeze(self.request,self.now)
        self.assertEqual(a,b);self.assertEqual(self.trial.report()['groups'][0]['frozen'],1)
        self.assertFalse(a['externally_timestamped'])
        with self.assertRaises(ValueError):self.trial._freeze(self.request,datetime(2026,11,4,10,tzinfo=timezone.utc))
        self.request['observations'].append(self.outcome())
        with self.assertRaises(ValueError):self.trial._freeze(self.request,self.now)
    def test_first_received_outcome_fixed_replay_idempotent_revision_separate(self):
        identity=self.trial._freeze(self.request,self.now)['prediction_id'];actual=self.outcome()
        now=datetime(2026,11,10,12,tzinfo=timezone.utc)
        with self.assertRaises(ValueError):self.trial._record(identity,actual,self.now)
        a=self.trial._record(identity,actual,now);self.assertTrue(a['primary_outcome'])
        self.assertTrue(self.trial._record(identity,actual,now)['replayed'])
        actual.update(observation_id='LATER-CHEAPER',landed_price_per_package='40')
        self.assertFalse(self.trial._record(identity,actual,now)['primary_outcome'])
        group=self.trial.report()['groups'][0]
        self.assertEqual(group['scored'],1);self.assertEqual(group['rows'][0]['actual'],'47.00')
        self.assertEqual(group['model_mae'],'2.15');self.assertFalse(group['market_validated'])
    def test_wrong_cohort_date_and_evidence_type_not_scored(self):
        identity=self.trial._freeze(self.request,self.now)['prediction_id']
        for change in [{'supplier_id':'OTHER'},{'observed_on':'2026-11-09'},{'data_type':'real'}]:
            actual=self.outcome();actual.update(change)
            with self.assertRaises(ValueError):self.trial._record(identity,actual,datetime(2026,11,11,10,tzinfo=timezone.utc))
        self.assertEqual(self.trial.report()['groups'][0]['scored'],0)
    def test_records_append_only_and_restart_preserves_prediction(self):
        self.trial._freeze(self.request,self.now)
        for statement in ['DELETE FROM supplier_predictions',"UPDATE supplier_predictions SET data_type='real'"]:
            with self.assertRaises(sqlite3.IntegrityError):self.trial.db.execute(statement)
        self.trial.close();self.trial=QuoteTrial(Path(self.tmp.name)/'trial.sqlite3')
        self.assertEqual(self.trial.report()['groups'][0]['awaiting'],1)

    def test_same_day_updated_input_cannot_replace_first_forecast(self):
        frozen=self.trial._freeze(self.request,self.now)
        self.request['observations'][-1]['landed_price_per_package']='100'
        repeated=self.trial._freeze(self.request,self.now)
        self.assertEqual(frozen,repeated)
        self.assertEqual(self.trial.report()['groups'][0]['frozen'],1)

    def test_conflicting_actual_id_requires_distinct_revision_id(self):
        identity=self.trial._freeze(self.request,self.now)['prediction_id']
        actual=self.outcome();now=datetime(2026,11,10,12,tzinfo=timezone.utc)
        self.trial._record(identity,actual,now)
        actual['landed_price_per_package']='1'
        with self.assertRaises(ValueError):self.trial._record(identity,actual,now)

    def test_real_and_synthetic_freezes_have_distinct_identities_and_reports(self):
        synthetic=self.trial._freeze(self.request,self.now)
        for row in self.request['observations']:row['data_type']='real'
        real=self.trial._freeze(self.request,self.now)
        self.assertNotEqual(synthetic['prediction_id'],real['prediction_id'])
        self.assertEqual(real['data_type'],'real')
        self.assertEqual({g['data_type'] for g in self.trial.report()['groups']},{'real','synthetic'})

    def test_future_decision_and_post_decision_history_rejected(self):
        self.request['decision_at'] = '2026-11-03T10:01:00Z'
        with self.assertRaisesRegex(ValueError, 'future freeze'):
            self.trial._freeze(self.request, self.now)
        self.request['decision_at'] = '2026-11-03T09:59:00Z'
        self.request['observations'][-1]['available_at'] = '2026-11-03T09:59:30Z'
        with self.assertRaisesRegex(ValueError, 'declared decision'):
            self.trial._freeze(self.request, self.now)
        self.assertEqual(self.trial.report()['groups'], [])

    def test_completion_clock_rechecks_freeze_window_and_records_actual_receipt(self):
        from datetime import timedelta
        with self.assertRaisesRegex(ValueError, 'completed outside'):
            self.trial._freeze(self.request, self.now, lambda: self.now + timedelta(minutes=6))
        self.assertEqual(self.trial.report()['groups'], [])
        completed = self.now + timedelta(seconds=10)
        receipt = self.trial._freeze(self.request, self.now, lambda: completed)
        self.assertEqual(receipt['frozen_at'], completed.isoformat())
