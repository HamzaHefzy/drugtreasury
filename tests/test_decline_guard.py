import csv
import unittest
from pathlib import Path
from drugtreasury.decline_guard import tail_scenario, evaluate_guard
class DeclineGuardTests(unittest.TestCase):
    def history(self):
        with (Path(__file__).resolve().parents[1]/'data/public/cms_history.csv').open() as f:return list(csv.DictReader(f))
    def test_flat_history_still_stresses_five_percent_without_predicting_drop(self):
        r=tail_scenario(['10']*9)
        self.assertEqual(r['scenario_payment_limit'],'9.50');self.assertFalse(r['historical_large_decline_warning'])
        self.assertFalse(r['is_prediction']);self.assertFalse(r['coverage_guarantee'])
    def test_worst_recent_return_sets_tail(self):
        r=tail_scenario(['10']*8+['8'])
        self.assertTrue(r['historical_large_decline_warning']);self.assertEqual(r['scenario_payment_limit'],'6.4')
    def test_future_outcomes_cannot_change_prior_warnings(self):
        rows=self.history();before=evaluate_guard(rows)['rows']
        for r in rows:
            if r['quarter']=='2026-10-01':r['payment_limit']='999'
        after=evaluate_guard(rows)['rows']
        for a,b in zip(before,after):
            self.assertEqual(a['warning'],b['warning']);self.assertEqual(a['scenario_payment_limit'],b['scenario_payment_limit'])
    def test_report_includes_misses_false_alarms_and_no_validation_claim(self):
        r=evaluate_guard(self.history());self.assertEqual((r['true_positives'],r['false_positives'],r['false_negatives']),(19,53,3))
        self.assertEqual(r['scenario_breaches'],11);self.assertFalse(r['operational_forecast_approved'])
        self.assertFalse(r['independent_prospective_validation'])
    def test_gaps_unit_changes_and_duplicate_periods(self):
        rs=self.history();r=evaluate_guard(rs);one=next(x for x in rs if x['quarter']=='2025-01-01');one['dosage']='other units'
        changed=evaluate_guard(rs);self.assertLess(changed['observations'],r['observations'])
        with self.assertRaises(ValueError):evaluate_guard(rs+[rs[0]])
        with self.assertRaises(ValueError):tail_scenario(['1']*7)
