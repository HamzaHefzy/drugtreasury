import copy
import json
import unittest
from pathlib import Path
from drugtreasury.supplier import forecast, load_csv
from drugtreasury.service import execute

ROOT = Path(__file__).resolve().parent.parent


class SupplierForecastTests(unittest.TestCase):
    def request(self):
        return json.loads((ROOT / 'fixtures/supplier_forecast.json').read_text())

    def test_rolling_origin_records_and_baseline_are_visible(self):
        r = forecast(self.request())
        self.assertEqual(r['history_days'], 36)
        self.assertEqual(r['calibration_errors'], 28)
        self.assertEqual(r['status'], 'shadow_estimate')
        self.assertEqual(r['range_high'], '46.59')
        self.assertFalse(r['backtest']['model_beats_baseline'])
        self.assertTrue(r['shadow_only'])
        self.assertFalse(r['operational_approval'])
        self.assertEqual(r['market_validation'], 'synthetic_only')
        self.assertEqual(len(r['known_observation_ids']), 36)

    def test_csv_and_json_produce_identical_prediction_and_training_hash(self):
        q = self.request(); a = forecast(q)
        q['observations'] = load_csv((ROOT / 'fixtures/supplier_history.csv').read_text())
        b = forecast(q)
        self.assertEqual(a['prediction'], b['prediction'])
        self.assertEqual(a['training_sha256'], b['training_sha256'])
        with self.assertRaises(ValueError):load_csv('ndc,price\n00069023801,45\n')

    def test_future_available_quotes_cannot_change_prediction_or_training(self):
        q = self.request(); before = forecast(q)
        future = copy.deepcopy(q['observations'][-1])
        future.update(observation_id='FUTURE', observed_on='2026-11-03', available_at='2026-11-03T10:00:01Z', landed_price_per_package='1')
        q['observations'].append(future)
        after = forecast(q)
        self.assertEqual(before['prediction'], after['prediction'])
        self.assertEqual(before['range_high'], after['range_high'])
        self.assertEqual(before['training_sha256'], after['training_sha256'])

    def test_each_cohort_dimension_isolated(self):
        for field, value in [('supplier_id','OTHER'),('site_id','OTHER'),('contract_id','OTHER'),
                             ('ndc','00069023901'),('units_per_package','20'),('package_uom','box'),
                             ('min_packages','2'),('max_packages','40')]:
            with self.subTest(field=field):
                q = self.request(); q['context'][field] = value
                self.assertEqual(forecast(q)['status'], 'insufficient_history')

    def test_duplicate_imports_and_same_day_copies_do_not_inflate_history(self):
        q = self.request(); q['observations'] *= 2
        self.assertEqual(forecast(q)['history_days'], 36)
        q = self.request(); q['observations'] = q['observations'][-1:]
        for i in range(15):
            row = copy.deepcopy(q['observations'][0]); row['observation_id'] = 'COPY-' + str(i)
            q['observations'].append(row)
        r = forecast(q)
        self.assertEqual(r['status'], 'insufficient_history'); self.assertEqual(r['history_days'], 1)

    def test_conflicting_id_fails(self):
        q = self.request(); row = copy.deepcopy(q['observations'][0]); row['landed_price_per_package'] = '100'
        q['observations'].append(row)
        with self.assertRaises(ValueError):forecast(q)

    def test_missing_range_is_not_invented_and_old_history_abstains(self):
        q = self.request(); q['observations'] = q['observations'][-10:]
        r = forecast(q)
        self.assertEqual(r['status'], 'uncalibrated_estimate'); self.assertIsNone(r['range_high'])
        q = self.request(); q.update(decision_at='2026-12-10T10:00:00Z', target_date='2026-12-17')
        self.assertEqual(forecast(q)['status'], 'stale_history')

    def test_no_random_split_or_future_training_in_backtest(self):
        r = forecast(self.request())
        for row in r['backtest_rows']:
            self.assertLess(row['origin_at'][:10], row['target_date'])
        # Replacing an outcome that was unavailable at an earlier origin cannot
        # change the frozen prediction for that origin in the walk-forward report.
        q = self.request(); q['observations'][20]['landed_price_per_package'] = '900'
        changed = forecast(q)
        original_rows = {e['target_date']:e for e in r['backtest_rows']}
        changed_rows = {e['target_date']:e for e in changed['backtest_rows']}
        target = q['observations'][20]['observed_on']
        self.assertEqual(original_rows[target]['prediction'], changed_rows[target]['prediction'])

    def test_real_synthetic_mix_and_invalid_time_numeric_inputs_rejected(self):
        changes = [lambda q:q['observations'][-1].update(data_type='real'),
                   lambda q:q.update(decision_at='2026-11-03T10:00:00'),
                   lambda q:q.update(target_date='2026-11-03'),
                   lambda q:q.update(target_date='2027-01-01'),
                   lambda q:q.update(packages='51'),
                   lambda q:q['observations'][0].update(landed_price_per_package='NaN'),
                   lambda q:q['observations'][0].update(landed_price_per_package=1.5),
                   lambda q:q['observations'][0].update(available_at='2026-03-02T00:00:00Z')]
        for change in changes:
            q = self.request(); change(q)
            with self.subTest(q=q['decision_at']), self.assertRaises(ValueError):forecast(q)

    def test_models_are_explicit_and_endpoint_uses_same_engine_without_database(self):
        for method in ['last_quote','median_5','damped_robust_trend']:
            q = self.request(); q['method'] = method
            self.assertEqual(forecast(q), execute('/unreachable/db', '/v1/supplier-forecast', {'request':q}))

    def test_same_day_opposite_evidence_type_cannot_hide_in_daily_deduplication(self):
        q=self.request()
        row=copy.deepcopy(q['observations'][-1]);row.update(observation_id='REAL-SAME-DAY',data_type='real',available_at='2026-11-03T09:00:00Z')
        q['observations'].append(row)
        with self.assertRaises(ValueError):forecast(q)

    def test_stale_historical_origin_cannot_calibrate_a_current_forecast(self):
        q=self.request();rows=copy.deepcopy(q['observations'][:8])
        for i,row in enumerate(rows):
            row['observed_on']=f'2026-01-{i+1:02}'
            row['available_at']='2026-03-01T09:05:00Z'
        actual=copy.deepcopy(rows[-1]);actual.update(observation_id='MARCH-ACTUAL',observed_on='2026-03-08',available_at='2026-03-08T09:05:00Z')
        q.update(observations=rows+[actual],decision_at='2026-03-09T10:00:00Z',target_date='2026-03-16')
        r=forecast(q)
        self.assertEqual(r['status'],'uncalibrated_estimate')
        self.assertEqual(r['calibration_errors'],0)

    def test_positive_subcent_price_cannot_become_free_quote(self):
        q = self.request()
        q['observations'][-1]['landed_price_per_package'] = '0.001'
        with self.assertRaisesRegex(ValueError, 'at least 0.01'):
            forecast(q)
