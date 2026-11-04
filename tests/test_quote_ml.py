import copy
import importlib.util
import json
from datetime import date, timedelta
from pathlib import Path
from unittest import TestCase, mock
from drugtreasury import quote_ml


class QuoteMLTests(TestCase):
    def request(self, n=220):
        fixture = json.loads((Path(__file__).resolve().parents[1] / 'fixtures/supplier_forecast.json').read_text())
        template = fixture['observations'][0]
        start = date(2026, 1, 1)
        rows = []
        for i in range(n):
            row = copy.deepcopy(template)
            day = (start + timedelta(days=i)).isoformat()
            row.update(observation_id=f'quote-{i}', observed_on=day,
                available_at=day+'T10:00:00Z', landed_price_per_package=str(40 + i*.03))
            rows.append(row)
        decision = (start + timedelta(days=n-1)).isoformat()
        return dict(context=fixture['context'], observations=rows,
            decision_at=decision+'T11:00:00Z', target_date=(start+timedelta(days=n)).isoformat(),
            packages='1', method='hist_gradient_boosting')

    def test_low_data_abstains_without_dependency(self):
        with mock.patch.object(quote_ml, '_estimator', side_effect=AssertionError('not needed')):
            self.assertEqual(quote_ml.forecast(self.request(12))['status'], 'insufficient_training_data')

    def test_real_synthetic_and_cross_clinic_pooling_rejected(self):
        for field, value in [('data_type', 'real'), ('site_id', 'other-clinic')]:
            q = self.request(); q['observations'][-1][field] = value
            with self.assertRaises(ValueError):
                quote_ml.forecast(q)

    def test_finite_sample_conformal_rank(self):
        self.assertEqual(quote_ml.conformal_radius(list(range(20))), 18)
        self.assertIsNone(quote_ml.conformal_radius([1, 2]))

    def test_label_availability_purged_and_days_not_split(self):
        q = self.request()
        rows = quote_ml.observations(q['observations'])
        data = quote_ml.samples(rows, 7)
        train, cal, test = quote_ml.temporal_split(data)
        self.assertLess(max(r['label_at'] for r in train), min(r['origin'] for r in cal))
        self.assertLess(max(r['label_at'] for r in cal), min(r['origin'] for r in test))
        self.assertTrue({r['origin'].date() for r in train}.isdisjoint({r['origin'].date() for r in cal}))

    def test_features_do_not_include_target_label(self):
        q = self.request()
        before = quote_ml.samples(quote_ml.observations(q['observations']), 1)
        target = before[50]['outcome_id']
        next(r for r in q['observations'] if r['observation_id'] == target)['landed_price_per_package'] = '900'
        after = quote_ml.samples(quote_ml.observations(q['observations']), 1)
        self.assertEqual(before[50]['features'], after[50]['features'])
        self.assertNotEqual(before[50]['y'], after[50]['y'])

    @mock.patch.object(quote_ml, '_estimator', side_effect=quote_ml.MissingMLDependency('optional dependency'))
    def test_missing_dependency_is_explicit(self, _):
        with self.assertRaises(quote_ml.MissingMLDependency):
            quote_ml.forecast(self.request())

    @__import__('unittest').skipUnless(importlib.util.find_spec('sklearn'), 'optional scikit-learn')
    def test_actual_estimator_future_isolation_holdout_and_cold_start(self):
        q = self.request(); before = quote_ml.forecast(q)
        self.assertEqual(before['status'], 'shadow_estimate')
        self.assertGreater(float(before['prediction']), 0)
        self.assertFalse(set(before['training_outcome_ids']) & set(before['calibration_outcome_ids']))
        future = copy.deepcopy(q['observations'][-1])
        future.update(observation_id='future', observed_on=q['target_date'],
            available_at=q['target_date']+'T10:00:00Z', landed_price_per_package='900')
        q['observations'].append(future)
        self.assertEqual(before, quote_ml.forecast(q))
        # Holdout outcomes never fit the estimator or its calibration interval.
        q = self.request(); q['observations'][-1]['landed_price_per_package'] = '900'
        changed = quote_ml.forecast(q)
        self.assertEqual(before['training_outcome_ids'], changed['training_outcome_ids'])
        self.assertEqual(before['calibration_outcome_ids'], changed['calibration_outcome_ids'])
        self.assertEqual(before['backtest_rows'][-1]['prediction'], changed['backtest_rows'][-1]['prediction'])
        # A recent supplier cohort cannot inherit a pooled model's validation.
        q = self.request()
        for row in q['observations'][-10:]: row['supplier_id'] = 'NEW'
        q['context']['supplier_id'] = 'NEW'
        self.assertEqual(quote_ml.forecast(q)['status'], 'unseen_purchasing_context')

    def test_requested_context_cannot_inherit_other_calibration(self):
        q = self.request()
        added = []
        for i, row in enumerate(q['observations']):
            if i < 20 or i >= 210:
                extra = copy.deepcopy(row)
                extra.update(supplier_id='A', observation_id='a-' + str(i))
                added.append(extra)
        q['observations'] += added
        q['context']['supplier_id'] = 'A'
        with mock.patch.object(quote_ml, '_estimator', side_effect=AssertionError('must abstain')):
            result = quote_ml.forecast(q)
        self.assertEqual(result['status'], 'insufficient_comparable_evaluation')
        self.assertEqual(result['evaluation_counts']['calibration'], 0)
        self.assertIsNone(result['prediction'])

    def test_invalid_normalized_price_rejected_before_features(self):
        for price in ['0.001', '1000000000.01']:
            q = self.request(12)
            for row in q['observations']:
                row['landed_price_per_package'] = price
            with mock.patch.object(quote_ml, '_estimator', side_effect=AssertionError('not needed')):
                with self.assertRaisesRegex(ValueError, 'Normalized quote prices'):
                    quote_ml.forecast(q)

    def test_interval_rounds_outward(self):
        from decimal import ROUND_CEILING, ROUND_FLOOR
        self.assertEqual(quote_ml._money(12.345, rounding=ROUND_FLOOR), '12.34')
        self.assertEqual(quote_ml._money(12.341, rounding=ROUND_CEILING), '12.35')
        for value in [float('nan'), float('inf')]:
            with self.assertRaises(ValueError):
                quote_ml._exp(value)
        with self.assertRaises(ValueError):
            quote_ml._exp(1000)

    def test_delayed_labels_are_purged_across_both_boundaries(self):
        from datetime import datetime, timezone
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        data = [dict(origin=start+timedelta(days=i), label_at=start+timedelta(days=i+1)) for i in range(100)]
        data[50]['label_at'] = start + timedelta(days=65)
        data[70]['label_at'] = start + timedelta(days=85)
        train, cal, test = quote_ml.temporal_split(data)
        self.assertNotIn(data[50], train)
        self.assertNotIn(data[70], cal)
        self.assertTrue(all(r['label_at'] < min(x['origin'] for x in cal) for r in train))
        self.assertTrue(all(r['label_at'] < min(x['origin'] for x in test) for r in cal))

    def test_same_day_revision_never_replaces_first_target_label(self):
        q = self.request()
        original = q['observations'][50]
        revision = copy.deepcopy(original)
        revision.update(observation_id='revision', available_at=original['observed_on']+'T12:00:00Z',
                        landed_price_per_package='900')
        q['observations'].append(revision)
        samples = quote_ml.samples(quote_ml.observations(q['observations']), 1)
        earlier = next(r for r in samples if r['target'] == original['observed_on'])
        self.assertEqual(earlier['outcome_id'], original['observation_id'])
        self.assertNotIn(900, earlier['features'])
        # One historical decision origin per received day, at its final known receipt.
        self.assertEqual(len({r['origin'].date() for r in samples}), len(samples))

    def test_success_metrics_and_residuals_are_requested_context_only(self):
        q = self.request()
        additions = []
        for row in q['observations']:
            other = copy.deepcopy(row)
            other.update(supplier_id='B', observation_id='b-' + row['observation_id'])
            additions.append(other)
        q['observations'] += additions
        class ZeroModel:
            def fit(self, x, y):
                return self
            def predict(self, x):
                return [0.] * len(x)
        with mock.patch.object(quote_ml, '_estimator', return_value=ZeroModel()):
            result = quote_ml.forecast(q)
        _, cal, test = quote_ml.temporal_split(quote_ml.samples(quote_ml.observations(q['observations']), 1))
        key = quote_ml._key(quote_ml.context(q['context']))
        expected_cal = [r for r in cal if r['key'] == key]
        expected_test = [r for r in test if r['key'] == key]
        self.assertEqual(result['status'], 'shadow_estimate')
        self.assertEqual(result['calibration_count'], len(expected_cal))
        self.assertEqual(result['backtest']['scored'], len(expected_test))
        self.assertEqual(result['calibration_outcome_ids'], [r['outcome_id'] for r in expected_cal])
        self.assertTrue(all(not r['outcome_id'].startswith('b-') for r in result['backtest_rows']))
