import copy
import importlib.util
from datetime import timedelta, datetime, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

from drugtreasury import quote_ml
from drugtreasury.quote_ml_trial import QuoteMLTrial
from drugtreasury.supplier import stamp, context


class MLTrialTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'trial.sqlite3'
        self.trial = QuoteMLTrial(self.path)
        fixture = json.loads(Path('fixtures/supplier_forecast.json').read_text())
        self.request = {**fixture, 'method': 'hist_gradient_boosting'}
        self.now = stamp(self.request['decision_at']) + timedelta(seconds=10)

    def tearDown(self):
        self.trial.close()
        self.tmp.cleanup()

    def estimate(self, request):
        return dict(model_version=quote_ml.VERSION, method=request['method'], context=context(request['context']),
            data_type='synthetic', decision_at=request['decision_at'], target_date=request['target_date'],
            status='shadow_estimate', prediction='50.00', range_low='40.00', range_high='60.00')

    def freeze(self):
        with mock.patch.object(quote_ml, 'forecast', side_effect=self.estimate):
            return self.trial._freeze(self.request, self.now)

    def outcome(self):
        actual = copy.deepcopy(self.request['observations'][-1])
        actual.update(observation_id='target-quote', observed_on=self.request['target_date'],
            available_at=self.request['target_date']+'T12:00:00Z', landed_price_per_package='55.00')
        return actual

    def test_probabilistic_protocol_is_separate_and_decline_scores_keep_first_outcome(self):
        from drugtreasury import quote_probabilistic as qp
        self.freeze()
        self.request['method']='probabilistic_tournament'
        def estimate(request):
            return dict(self.estimate(request),model_version=qp.VERSION,
                decline_risk={'probability':.8})
        with mock.patch.object(qp,'evaluate',side_effect=estimate):
            frozen=self.trial._freeze(self.request,self.now)
        actual=self.outcome();actual['landed_price_per_package']='1.00'
        received=stamp(actual['available_at'])+timedelta(seconds=1)
        self.trial._record(frozen['prediction_id'],actual,received)
        self.trial._record(frozen['prediction_id'],dict(actual,observation_id='revision',landed_price_per_package='500'),received)
        groups=self.trial.report()['groups']
        self.assertEqual(len(groups),2)
        group=next(g for g in groups if g['protocol_manifest']['method']=='probabilistic_tournament')
        self.assertIn('quote_probabilistic.py',group['protocol_manifest']['sources'])
        self.assertEqual(group['probability_scored'],1)
        self.assertEqual(group['decline_brier'],'0.04')
        self.assertEqual(group['decline_threshold_policies'][-1]['true_alarms'],1)
        self.assertEqual(group['rows'][0]['actual'],'1.00')
        self.assertFalse(group['market_validated'])

    @unittest.skipUnless(importlib.util.find_spec('sklearn'),'optional scikit-learn')
    def test_actual_probabilistic_freeze_and_persisted_scoring(self):
        from test_quote_probabilistic import request
        q=request();now=stamp(q['decision_at'])+timedelta(seconds=1)
        frozen=self.trial._freeze(q,now)
        actual=dict(q['observations'][-1],observation_id='new-target',observed_on=q['target_date'],
            available_at=q['target_date']+'T10:00:00Z',landed_price_per_package='90.00')
        self.trial._record(frozen['prediction_id'],actual,stamp(actual['available_at'])+timedelta(seconds=1))
        self.trial.close();self.trial=QuoteMLTrial(self.path)
        group=self.trial.report()['groups'][0]
        self.assertEqual(group['scored'],1)
        self.assertEqual(group['probability_scored'],1)
        self.assertIsNotNone(group['decline_brier'])
        self.assertEqual(group['protocol_manifest']['method'],'probabilistic_tournament')

    def test_durable_freeze_scoring_revision_and_idempotency(self):
        frozen = self.freeze()
        self.assertEqual(frozen['fingerprint'], self.freeze()['fingerprint'])
        self.assertTrue(self.freeze()['replayed'])
        actual = self.outcome()
        received = stamp(actual['available_at']) + timedelta(seconds=1)
        result = self.trial._record(frozen['prediction_id'], actual, received)
        self.assertTrue(result['primary_outcome'])
        self.assertTrue(self.trial._record(frozen['prediction_id'], actual, received)['replayed'])
        revision = {**actual, 'observation_id': 'revision', 'landed_price_per_package': '500'}
        self.assertFalse(self.trial._record(frozen['prediction_id'], revision, received)['primary_outcome'])
        self.trial.close()
        self.trial = QuoteMLTrial(self.path)
        group = self.trial.report()['groups'][0]
        self.assertEqual(group['scored'], 1)
        self.assertEqual(group['model_mae'], '5.00')
        self.assertEqual(group['interval_coverage'], 1)
        self.assertEqual(group['rows'][0]['actual'], '55.00')
        with self.assertRaises(sqlite3.IntegrityError):
            self.trial.db.execute('DELETE FROM quote_ml_predictions')
        with self.assertRaises(sqlite3.IntegrityError):
            self.trial.db.execute("UPDATE quote_ml_outcomes SET received_at='x'")

    def test_retrospective_future_and_cherry_pick_freezes_rejected(self):
        for now in [self.now + timedelta(minutes=10), self.now-timedelta(seconds=20)]:
            with self.assertRaises(ValueError):
                self.trial._freeze(self.request, now)
        self.freeze()
        changed = copy.deepcopy(self.request)
        changed['observations'][-1]['landed_price_per_package'] = '900'
        with mock.patch.object(quote_ml, 'forecast', side_effect=self.estimate):
            with self.assertRaisesRegex(ValueError, 'already exists'):
                self.trial._freeze(changed, self.now)
        future = copy.deepcopy(self.request)
        future['observations'][-1]['available_at'] = (self.now+timedelta(seconds=1)).isoformat()
        with self.assertRaisesRegex(ValueError, 'unavailable'):
            self.trial._freeze(future, self.now)

    def test_exact_context_target_receipt_and_conflicting_identity(self):
        frozen = self.freeze()
        actual = self.outcome()
        received = stamp(actual['available_at'])+timedelta(seconds=1)
        for key, value in [('supplier_id', 'OTHER'), ('contract_id', 'OTHER'), ('ndc', '00000111122'),
                           ('max_packages', '99999'), ('observed_on', self.now.date().isoformat()), ('data_type', 'real')]:
            wrong = {**actual, key: value}
            if wrong == actual:
                continue
            with self.assertRaises(ValueError):
                self.trial._record(frozen['prediction_id'], wrong, received)
        with self.assertRaises(ValueError):
            self.trial._record(frozen['prediction_id'], actual, self.now)
        self.trial._record(frozen['prediction_id'], actual, received)
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            self.trial._record(frozen['prediction_id'], {**actual, 'landed_price_per_package': '99'}, received)

    def test_actual_low_data_abstention_is_retained_and_outcome_counted(self):
        frozen = self.trial._freeze(self.request, self.now)
        self.assertNotEqual(frozen['status'], 'shadow_estimate')
        self.assertIsNone(frozen['prediction'])
        actual = self.outcome()
        self.trial._record(frozen['prediction_id'], actual, stamp(actual['available_at']))
        group = self.trial.report()['groups'][0]
        self.assertEqual(group['abstained'], 1)
        self.assertEqual(group['outcomes_received'], 1)
        self.assertEqual(group['scored'], 0)
        self.assertEqual(group['abstention_rate'], 1)
        self.assertIsNone(group['model_mae'])

    def test_optional_dependency_is_explicit_frozen_abstention(self):
        with mock.patch.object(quote_ml, 'forecast', side_effect=quote_ml.MissingMLDependency()):
            result = self.trial._freeze(self.request, self.now)
        self.assertEqual(result['status'], 'dependency_unavailable')
        self.assertIsNone(result['prediction'])


    @unittest.skipUnless(importlib.util.find_spec('sklearn'), 'optional scikit-learn')
    def test_actual_estimator_public_freeze_and_durable_prospective_score(self):
        q = copy.deepcopy(self.request)
        now = datetime.now(timezone.utc)
        template = q['observations'][0]
        q['observations'] = []
        for i in range(220):
            day = now.date()-timedelta(days=219-i)
            row = copy.deepcopy(template)
            row.update(observation_id='ml-'+str(i), observed_on=day.isoformat(),
                available_at=(datetime.combine(day, datetime.min.time(), timezone.utc) if i < 219 else now-timedelta(minutes=1)).isoformat(),
                landed_price_per_package=str(40+i*.03))
            q['observations'].append(row)
        q.update(decision_at=now.isoformat(), target_date=(now.date()+timedelta(days=1)).isoformat())
        frozen = self.trial.freeze(q)
        self.assertEqual(frozen['status'], 'shadow_estimate')
        self.assertGreaterEqual(stamp(frozen['frozen_at']), now)
        actual = copy.deepcopy(q['observations'][-1])
        actual.update(observation_id='actual', observed_on=q['target_date'],
            available_at=q['target_date']+'T12:00:00Z', landed_price_per_package='49.50')
        self.trial._record(frozen['prediction_id'], actual, stamp(actual['available_at']))
        self.trial.close()
        self.trial = QuoteMLTrial(self.path)
        group = self.trial.report()['groups'][0]
        self.assertEqual(group['scored'], 1)
        self.assertIsNotNone(group['model_mae'])
        self.assertIsNotNone(group['last_quote_mae'])

    def test_training_cannot_finish_after_prospective_window(self):
        with mock.patch.object(quote_ml, 'forecast', side_effect=self.estimate):
            with self.assertRaisesRegex(ValueError, 'completed outside'):
                self.trial._freeze(self.request, self.now, lambda: self.now+timedelta(minutes=6))
        self.assertEqual(self.trial.report()['groups'], [])
