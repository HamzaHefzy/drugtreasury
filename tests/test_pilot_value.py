import copy
import json
from pathlib import Path
import unittest
from decimal import localcontext, Inexact
from drugtreasury.pilot_value import score_pilot


class PilotValueTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads((Path(__file__).parents[1] / 'fixtures/pilot_value_example.json').read_text())

    def test_duplicate_credit_source_cannot_use_different_ids(self):
        duplicate = copy.deepcopy(self.request['recovered_credits'][0])
        duplicate['credit_id'] = 'different-id-same-memo'
        self.request['recovered_credits'].append(duplicate)
        report = score_pilot(self.request)
        self.assertEqual(report['entered_recovered_credits'], '0.00')
        self.assertEqual(len(report['credit_issues']), 2)

    def test_credit_memo_reference_cannot_repeat_purchase_rebate(self):
        self.request['purchases'][0]['actual']['rebates'] = [
            {'reference': 'SYNTHETIC credit memo', 'amount': '50', 'unconditional': True}]
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executed_cost_difference'], '250.00')
        self.assertEqual(report['entered_recovered_credits'], '0.00')

    def test_float_and_unbounded_input_rejected(self):
        for value in (1.5, 'NaN', '1000000000001', '1.1234567'):
            with self.subTest(value=value):
                self.request['changed_spend'] = value
                with self.assertRaises(ValueError):
                    score_pilot(self.request)

    def test_duplicate_rebate_reference_excludes_purchase(self):
        rebate = {'reference': 'same', 'amount': '100', 'unconditional': True}
        self.request['purchases'][0]['actual']['rebates'] = [rebate, rebate]
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executions'], [])
        self.assertIn('duplicate_rebate_reference', report['missing_purchase_evidence'][0]['reasons'])

    def test_cycle_and_eligibility_windows(self):
        row = self.request['purchases'][0]
        row['actual']['eligibility_expires_at'] = '2026-10-02T00:00:00Z'
        self.assertEqual(score_pilot(self.request)['evidenced_executions'], [])
        row['advice_at'] = '2025-10-02T00:00:00Z'
        self.assertIn('advice_outside_cycle', score_pilot(self.request)['missing_purchase_evidence'][0]['reasons'])

    def test_invalid_quantity_and_ndc(self):
        for side in ('actual', 'counterfactual'):
            self.request['purchases'][0][side]['quantity'] = '-1'
            self.request['purchases'][0][side]['ndc'] = '00000-0000-00'
        self.assertEqual(score_pilot(self.request)['evidenced_executions'], [])

    def test_private_context_and_cents(self):
        self.request['purchases'][0]['counterfactual']['all_in_cost'] = '123456789012.34'
        self.request['purchases'][0]['actual']['all_in_cost'] = '123456789012.24'
        expected = score_pilot(self.request)
        with localcontext() as context:
            context.prec = 4
            context.traps[Inexact] = True
            self.assertEqual(score_pilot(self.request), expected)
        self.assertEqual(expected['evidenced_executed_cost_difference'], '0.10')

    def test_credit_traceability_and_input_hash(self):
        first = score_pilot(self.request)
        self.assertEqual(len(first['input_sha256']), 64)
        del self.request['recovered_credits'][0]['posted_at']
        second = score_pilot(self.request)
        self.assertEqual(second['entered_recovered_credits'], '0.00')
        self.assertNotEqual(first['input_sha256'], second['input_sha256'])

    def test_synthetic_cannot_validate_and_cash_not_profit(self):
        report = score_pilot(self.request)
        self.assertEqual(report['net_value'], '190.00')
        self.assertEqual(report['cash_released'], '5000.00')
        self.assertEqual(report['decision'], 'needs_evidence')
        self.assertFalse(report['market_validation'])

    def test_missing_counterfactual_excludes_purchase(self):
        del self.request['purchases'][0]['counterfactual']['source']
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executed_cost_difference'], '0.00')
        self.assertTrue(report['missing_purchase_evidence'])

    def test_duplicate_event_excludes_both(self):
        self.request['purchases'] *= 2
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executions'], [])

    def test_duplicate_purchase_reference_with_different_event_id(self):
        duplicate = copy.deepcopy(self.request['purchases'][0])
        duplicate['event_id'] = 'alias'
        self.request['purchases'].append(duplicate)
        self.assertEqual(score_pilot(self.request)['evidenced_executions'], [])

    def test_incomplete_all_in_cost_and_late_counterfactual(self):
        self.request['purchases'][0]['actual']['all_in_complete'] = False
        self.request['purchases'][0]['counterfactual']['recorded_at'] = '2026-10-03T12:00:00Z'
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executions'], [])
        self.assertIn('counterfactual_not_before_advice', report['missing_purchase_evidence'][0]['reasons'])

    def test_rebate_reference_cannot_be_recovered_again(self):
        self.request['purchases'][0]['actual']['rebates'] = [{'reference': 'credit-1', 'amount': '50', 'unconditional': True}]
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executed_cost_difference'], '250.00')
        self.assertEqual(report['entered_recovered_credits'], '0.00')

    def test_credit_cannot_be_recovery_and_purchase_saving(self):
        self.request['purchases'][0]['purchase_credit_ids'] = ['credit-1']
        self.assertEqual(score_pilot(self.request)['entered_recovered_credits'], '0.00')
        self.request['purchases'][0]['purchase_credit_ids'] = []
        self.request['recovered_credits'] *= 2
        self.assertEqual(score_pilot(self.request)['entered_recovered_credits'], '0.00')

    def test_negative_cost_difference_and_burden(self):
        self.request['purchases'][0]['actual']['all_in_cost'] = '1100'
        report = score_pilot(self.request)
        self.assertEqual(report['evidenced_executed_cost_difference'], '-100.00')
        self.assertEqual(report['decision'], 'negative_pilot')
        self.assertIsNone(report['break_even_changed_spend'])

    def test_costs_erase_gains(self):
        self.request['program_costs']['incremental_fees'] = '500'
        self.assertEqual(score_pilot(self.request)['decision'], 'negative_pilot')

    def test_uncertain_rebate_is_not_savings(self):
        self.request['purchases'][0]['actual']['rebates'] = [{'amount': '200', 'unconditional': False}]
        self.assertEqual(score_pilot(self.request)['evidenced_executed_cost_difference'], '200.00')

    def test_continue_requires_preagreement(self):
        self.request['synthetic'] = False
        self.assertEqual(score_pilot(self.request)['decision'], 'continue')
        self.request['acceptance']['agreed_at'] = self.request['cycle_started_at']
        self.assertEqual(score_pilot(self.request)['decision'], 'needs_evidence')


if __name__ == '__main__':
    unittest.main()
