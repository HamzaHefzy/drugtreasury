import copy
import json
from pathlib import Path
import unittest
from drugtreasury.invoice_variance import check_invoice

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures' / 'variance_demo.json'

class InvoiceVarianceTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(FIXTURE.read_text())

    def test_positive_all_in_and_credit_are_separate(self):
        r = check_invoice(self.request)
        self.assertEqual(r['status'], 'checked')
        self.assertEqual(r['expected_all_in_cost'], '1015.00')
        self.assertEqual(r['invoiced_all_in_cost'], '1070.00')
        self.assertEqual(r['potential_overcharge'], '55.00')
        self.assertEqual(r['documented_issued_credit'], '20.00')
        self.assertEqual(r['remaining_potential_overcharge'], '35.00')
        self.assertEqual(r['credit_exceeding_potential_overcharge'], '0.00')

    def test_negative_variance_is_not_overcharge(self):
        self.request['invoice']['unit_price'] = '90.00'
        r = check_invoice(self.request)
        self.assertEqual(r['signed_invoice_minus_expected'], '-95.00')
        self.assertEqual(r['potential_overcharge'], '0.00')
        self.assertEqual(r['remaining_potential_overcharge'], '0.00')
        self.assertEqual(r['credit_exceeding_potential_overcharge'], '20.00')

    def test_contingent_rebate_does_not_reduce_expected(self):
        self.request['selected']['contingent_rebate'] = '999.00'
        r = check_invoice(self.request)
        self.assertEqual(r['expected_all_in_cost'], '1015.00')
        self.assertEqual(r['contingent_rebates_excluded']['selected'], '999.00')

    def test_exact_context_mismatches_block(self):
        for field in ('ndc', 'package_size', 'package_unit', 'currency', 'supplier', 'contract', 'site', 'packages'):
            with self.subTest(field=field):
                req = copy.deepcopy(self.request)
                req['invoice'][field] = 11 if field == 'packages' else 'other'
                self.assert_blocked(req)

    def assert_blocked(self, req):
        r = check_invoice(req)
        self.assertEqual(r['status'], 'needs_review')
        self.assertTrue(r['issues'])
        self.assertIsNone(r['potential_overcharge'])
        self.assertIsNone(r['documented_issued_credit'])

    def test_missing_evidence_and_nonfirm_quote(self):
        for field in ('source_reference', 'freight', 'fees', 'unconditional_discount', 'contingent_rebate'):
            req = copy.deepcopy(self.request)
            del req['selected'][field]
            self.assert_blocked(req)
        for alteration in ({'purchase_eligibility': {}}, {'selected_reference': 'wrong'}):
            req = copy.deepcopy(self.request); req.update(alteration); self.assert_blocked(req)
        self.request['selected']['kind'] = 'forecast'
        self.assert_blocked(self.request)

    def test_dates_and_tiers(self):
        for field, value in [('purchase_date', '2026-11-01'), ('purchase_date', 'invalid'), ('invoice_date', '2026-10-14')]:
            req = copy.deepcopy(self.request); req['invoice'][field] = value; self.assert_blocked(req)
        for field, value in [('tier_min_packages', 11), ('tier_max_packages', 9), ('effective_from', '2026-11-01')]:
            req = copy.deepcopy(self.request); req['selected'][field] = value; self.assert_blocked(req)

    def test_known_on_and_eligibility_window(self):
        for document, field, value in [('selected', 'issued_on', '2026-10-16'),
                                       ('purchase_eligibility', 'recorded_at', '2026-10-16T00:00:00Z'),
                                       ('purchase_eligibility', 'effective_from', '2026-10-16'),
                                       ('purchase_eligibility', 'effective_through', '2026-10-14')]:
            req = copy.deepcopy(self.request); req[document][field] = value; self.assert_blocked(req)
        del self.request['selected']['issued_on']
        self.assert_blocked(self.request)

    def test_unknown_top_level_and_timezone_required(self):
        req = copy.deepcopy(self.request); req['assumed_savings'] = '50.00'; self.assert_blocked(req)
        for value in ('2026-10-01T12:00:00', 'invalid', ''):
            req = copy.deepcopy(self.request); req['purchase_eligibility']['recorded_at'] = value; self.assert_blocked(req)

    def test_money_and_whole_packages_are_strict(self):
        for value in (100, 100.0, True, '-1.00', 'NaN', '1.001', '1e2'):
            req = copy.deepcopy(self.request); req['selected']['unit_price'] = value; self.assert_blocked(req)
        for value in (1.5, '10', True, 0):
            req = copy.deepcopy(self.request); req['invoice']['packages'] = value; self.assert_blocked(req)

    def test_credit_requires_reference_date_status_currency_and_no_duplicates(self):
        for field, value in [('source_reference', ''), ('date', ''), ('date', '2026-10-01'), ('status', 'requested'), ('invoice_reference', 'other'), ('currency', 'EUR')]:
            req = copy.deepcopy(self.request); req['credits'][0][field] = value; self.assert_blocked(req)
        self.request['credits'].append(copy.deepcopy(self.request['credits'][0]))
        self.assert_blocked(self.request)

    def test_provenance_marker_and_credit_attribution(self):
        result = check_invoice(self.request)
        self.assertEqual(result['evidence_type'], 'synthetic')
        self.assertEqual(len(result['input_sha256']), 64)
        changed = copy.deepcopy(self.request)
        changed['evidence_type'] = 'clinic_entered'
        self.assertNotEqual(check_invoice(changed)['input_sha256'], result['input_sha256'])
        del changed['evidence_type']
        self.assert_blocked(changed)
        self.request['credits'][0]['amount'] = '2000.00'
        self.assert_blocked(self.request)

    def test_package_size_positive_and_arithmetic_context_independent(self):
        for value in ('vials', '0', '-1', 10, '1e2'):
            req = copy.deepcopy(self.request); req['selected']['package_size'] = value; self.assert_blocked(req)
        from decimal import localcontext
        with localcontext() as context:
            context.prec = 2
            self.assertEqual(check_invoice(self.request)['invoiced_all_in_cost'], '1070.00')
        for document in ('selected', 'invoice'):
            self.request[document]['unit_price'] = '999999999999.99'
            self.request[document]['packages'] = 1000000000
        self.request['selected']['tier_min_packages'] = 1
        self.request['selected']['tier_max_packages'] = 1000000000
        self.assertEqual(check_invoice(self.request)['invoiced_all_in_cost'], '999999999999990000020.00')

    def test_no_credit_and_input_not_mutated(self):
        self.request['credits'] = []
        before = copy.deepcopy(self.request)
        r = check_invoice(self.request)
        self.assertEqual(r['documented_issued_credit'], '0.00')
        self.assertEqual(self.request, before)
        json.dumps(r)

if __name__ == '__main__':
    unittest.main()
