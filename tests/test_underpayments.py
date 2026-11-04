"""Contract/ERA evidence must support allowed differences without inventing collections."""
import copy
from decimal import Inexact, localcontext
import json
from pathlib import Path
import unittest
from drugtreasury.underpayments import review_underpayments

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures' / 'underpayment_review.json'


class UnderpaymentTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(FIXTURE.read_text())
        self.request['lines'] = self.request['lines'][:1]
        self.line = self.request['lines'][0]

    def report(self):
        return review_underpayments(self.request)

    def assert_manual(self, reason=None):
        report = self.report()
        self.assertEqual(report['potential_underpayment'], '0.00')
        self.assertEqual(report['lines'][0]['status'], 'manual_review')
        self.assertIsNone(report['lines'][0]['potential_underpayment'])
        if reason:
            self.assertIn(reason, report['lines'][0]['reasons'])
        return report

    def test_primary_adjudication_bound_to_claim_line_and_unique_source_pointer(self):
        self.line['subsequent_adjustments'] = []
        second = copy.deepcopy(self.line)
        second.update(claim_id='ANOTHER-CLAIM', line_id='2')
        self.request['lines'].append(second)
        report = self.report()
        self.assertEqual(report['potential_underpayment'], '0.00')
        self.assertTrue(all('duplicate_adjudication_source_line' in row['reasons'] for row in report['lines']))
        second['adjudication'].update(claim_id=second['claim_id'], line_id=second['line_id'])
        self.assertEqual(self.report()['potential_underpayment'], '0.00')
        second['adjudication']['source_line_reference'] = 'same-835-distinct-service-line-2'
        self.assertEqual(self.report()['potential_underpayment'], '200.00')

    def test_wrong_actual_claim_line_is_not_comparable(self):
        self.line['adjudication']['claim_id'] = 'OTHER'
        self.assert_manual('adjudication_wrong_claim_line')

    def test_exact_plan_network_modifiers_and_complete_supported_terms(self):
        for field, value, reason in [('plan_id', 'OTHER', 'mismatched_plan_id'),
                                     ('network_id', 'OTHER', 'mismatched_network_id'),
                                     ('modifiers', ['JW'], 'mismatched_modifiers'),
                                     ('terms_complete', False, 'unsupported_or_incomplete_contract_terms'),
                                     ('rate_basis', 'lesser_of_billed', 'unsupported_or_incomplete_contract_terms')]:
            with self.subTest(field=field):
                original = self.line['contract'][field]
                self.line['contract'][field] = value
                self.assert_manual(reason)
                self.line['contract'][field] = original
        for obj in (self.line, self.line['contract'], self.line['adjudication']):
            obj['modifiers'] = ['JW', 'JB']
        self.assert_manual('invalid_or_missing_normalized_modifiers')

    def test_unknown_context_or_terms_cannot_be_silently_ignored(self):
        self.line['contract']['sequestration_unknown'] = True
        self.assert_manual('unknown_contract_or_adjudication_fields')
        del self.line['contract']['sequestration_unknown']
        del self.line['contract']['plan_id']
        self.assert_manual('mismatched_plan_id')

    def test_fixture_distinguishes_allowed_paid_patient_responsibility_and_missing_evidence(self):
        request = json.loads(FIXTURE.read_text())
        report = review_underpayments(request)
        self.assertEqual(report['potential_underpayment'], '75.00')
        self.assertEqual(report['payer_reported_paid_bank_unconfirmed'], '2520.00')
        self.assertEqual(report['verified_collections'], '0.00')
        self.assertEqual(report['realized_savings'], '0.00')
        self.assertFalse(report['market_validation'])
        self.assertEqual(report['evidence_type'], 'synthetic')
        self.assertEqual(len(report['exception_queue']), 2)
        pr = next(x for x in report['lines'] if x['claim_id'].endswith('PATIENT-RESPONSIBILITY'))
        self.assertEqual(pr['potential_underpayment'], '0.00')
        self.assertEqual(pr['patient_responsibility'], '200.00')
        self.assertEqual(pr['deadline_priority'], 'overdue')
        self.assertEqual(pr['days_until_deadline'], -3)
        self.assertEqual(request, json.loads(FIXTURE.read_text()))

    def test_valid_shortfall_and_documented_correction_not_cash(self):
        report = self.report()
        row = report['lines'][0]
        self.assertEqual(row['contract_allowed'], '1000.00')
        self.assertEqual(row['adjudicated_allowed'], '900.00')
        self.assertEqual(row['documented_allowed_increase'], '25.00')
        self.assertEqual(row['potential_underpayment'], '75.00')
        self.assertEqual(row['deadline_priority'], 'near')
        self.assertEqual(row['days_until_deadline'], 11)
        self.assertEqual(report['payer_reported_paid_bank_unconfirmed'], '720.00')
        self.line['subsequent_adjustments'][0]['allowed_increase'] = '150.00'
        self.assertEqual(self.report()['potential_underpayment'], '0.00')

    def test_no_billed_charge_or_asp_fallback_without_contract(self):
        self.line['contract'] = None
        self.line['billed_charge'] = '5000.00'
        self.line['asp_benchmark'] = '2000.00'
        self.assert_manual()

    def test_contract_effective_dates_and_as_of_knowledge(self):
        for field, value, reason in [('effective_from', '2026-10-02', 'contract_not_effective_for_service'),
                                     ('effective_through', '2026-09-30', 'contract_not_effective_for_service'),
                                     ('known_on', '2026-11-05', 'evidence_after_as_of')]:
            with self.subTest(field=field):
                old = self.line['contract'][field]
                self.line['contract'][field] = value
                self.assert_manual(reason)
                self.line['contract'][field] = old

    def test_future_adjudication_and_correction_are_not_lookahead_evidence(self):
        self.line['adjudication']['known_on'] = '2026-11-05'
        self.assert_manual('evidence_after_as_of')
        self.line['adjudication']['known_on'] = '2026-10-16'
        self.line['subsequent_adjustments'][0]['known_on'] = '2026-11-05'
        self.assert_manual('adjustment_timing_not_supported')

    def test_context_mismatches_exclude_automatic_amount(self):
        for side, field, value in [('contract', 'units', '1'), ('adjudication', 'billing_unit', 'milligrams'),
                                   ('adjudication', 'payer_id', 'OTHER'), ('contract', 'site_id', 'OTHER'),
                                   ('adjudication', 'service_date', '2026-10-02')]:
            with self.subTest(side=side, field=field):
                old = self.line[side][field]
                self.line[side][field] = value
                self.assert_manual('mismatched_' + field)
                self.line[side][field] = old

    def test_denials_reversals_interim_recoupment_and_coordination(self):
        cases = [('status', 'denied'), ('status', 'interim'), ('denied', True),
                 ('reversal', True), ('recoupment', True), ('payer_role', 'secondary'),
                 ('coordination_complete', False)]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                old = self.line['adjudication'][field]
                self.line['adjudication'][field] = value
                self.assert_manual()
                self.line['adjudication'][field] = old
        del self.line['adjudication']['denied']
        self.assert_manual('denial_or_unknown')

    def test_distinct_adjudication_versions_cannot_count_same_line_twice(self):
        second = copy.deepcopy(self.line)
        second['adjudication']['version'] = '2'
        second['subsequent_adjustments'] = []
        self.request['lines'].append(second)
        report = self.report()
        self.assertEqual(report['manual_review_count'], 2)
        self.assertEqual(report['potential_underpayment'], '0.00')
        self.assertTrue(all('duplicate_claim_line_or_multiple_versions' in x['reasons'] for x in report['lines']))

    def test_duplicate_adjustment_identity_or_source_is_not_applied_twice(self):
        adjustment = self.line['subsequent_adjustments'][0]
        self.line['subsequent_adjustments'].append(copy.deepcopy(adjustment))
        self.assert_manual('duplicate_adjustment_id_or_source')
        self.line['subsequent_adjustments'][1]['adjustment_id'] = 'DIFFERENT-ID-SAME-MEMO'
        self.assert_manual('duplicate_adjustment_id_or_source')

    def test_adjustment_must_match_exact_claim_line_and_version(self):
        self.line['subsequent_adjustments'][0]['adjudication_version'] = '2'
        self.assert_manual('adjustment_wrong_claim_line_version')

    def test_cas_patient_responsibility_balance_and_reversal(self):
        self.line['adjudication']['patient_responsibility'] = '0.00'
        self.assert_manual('allowed_paid_patient_adjustment_not_reconciled')
        self.line['adjudication']['patient_responsibility'] = '180.00'
        self.line['adjudication']['cas'][0]['group'] = 'CR'
        self.assert_manual('unknown_or_reversal_cas')

    def test_nonpatient_within_allowed_adjustments_reduce_paid_without_inventing_underpayment(self):
        self.line['contract']['expected_allowed'] = '900.00'
        self.line['adjudication']['payer_paid'] = '702.00'
        self.line['adjudication']['cas'].append({'group': 'CO', 'reason': '253', 'amount': '18.00', 'scope': 'within_allowed'})
        self.assertEqual(self.report()['lines'][0]['status'], 'no_allowed_shortfall')
        self.assertEqual(self.report()['potential_underpayment'], '0.00')

    def test_missing_sources_hashes_and_deadlines_require_evidence(self):
        self.line['contract']['source_sha256'] = 'not-a-digest'
        self.assert_manual()
        self.line['contract']['source_sha256'] = 'a' * 64
        del self.line['filing_deadline']
        self.assert_manual('missing_documented_filing_deadline')

    def test_strict_decimal_strings_and_units(self):
        for value in (1.2, 1000, 'NaN', '1e3', '1000000000000', '1.001', '-1'):
            with self.subTest(value=value):
                self.line['contract']['expected_allowed'] = value
                self.assert_manual()
        self.line['contract']['expected_allowed'] = '1000.00'
        self.line['units'] = '0'
        self.assert_manual('nonpositive_units')

    def test_decimal_context_independence_and_exact_cent_shortfall(self):
        self.line['contract']['expected_allowed'] = '123456789012.34'
        self.line['adjudication'].update(allowed_amount='123456789012.24', payer_paid='123456789012.24', patient_responsibility='0.00', cas=[])
        self.line['subsequent_adjustments'] = []
        expected = self.report()
        with localcontext() as context:
            context.prec = 4
            context.traps[Inexact] = True
            self.assertEqual(self.report(), expected)
        self.assertEqual(expected['potential_underpayment'], '0.10')

    def test_hash_identifies_input_and_top_level_shape_is_bounded(self):
        before = self.report()
        self.assertEqual(len(before['input_sha256']), 64)
        self.line['contract']['expected_allowed'] = '999.99'
        self.assertNotEqual(self.report()['input_sha256'], before['input_sha256'])
        for invalid in ({}, dict(self.request, extra=True), dict(self.request, evidence_type='verified'), dict(self.request, lines=[{}] * 1001)):
            with self.assertRaises(ValueError):
                review_underpayments(invalid)


if __name__ == '__main__':
    unittest.main()
