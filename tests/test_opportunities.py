import copy
import unittest
from drugtreasury.demo import demo_context
from drugtreasury.opportunities import review_purchase, review_batch

class PurchaseReviewTests(unittest.TestCase):
    def case(self):return demo_context()['cases'][0]['case']
    def test_only_one_eligible_alternative_counts_and_no_realized_claim(self):
        case=self.case();third=copy.deepcopy(case['quotes'][1]);third['quote_id']='C';third['landed_cost_per_package']='44';case['quotes'].append(third)
        r=review_purchase(case,'A')
        self.assertEqual(r['candidate_quote_id'],'C');self.assertEqual(r['modeled_purchase_cash_difference'],'360.00')
        self.assertEqual(r['verified_realized_savings'],'0.00')
    def test_unavailable_or_unprofitable_alternative_is_not_money(self):
        for change in [{'valid_through':'2026-10-04'},{'available_date':'2026-10-20'},{'available_packages':'0'},{'quoted_date':'2026-10-06','available_date':'2026-10-08'},{'landed_cost_per_package':'60'}]:
            with self.subTest(change=change):
                c=self.case();c['quotes'][1].update(change);r=review_purchase(c,'A')
                self.assertEqual(r['modeled_purchase_cash_difference'],'0.00');self.assertIsNone(r['candidate_quote_id'])
    def test_unavailable_baseline_cannot_manufacture_savings(self):
        c=self.case();c['quotes'][0]['valid_through']='2026-10-04';r=review_purchase(c,'A')
        self.assertEqual(r['action'],'refresh_baseline');self.assertEqual(r['modeled_purchase_cash_difference'],'0.00')
    def test_duplicate_cases_fail_instead_of_double_count(self):
        row={'case':self.case(),'baseline_quote_id':'A'}
        with self.assertRaises(ValueError):review_batch({'items':[row,row]})
        with self.assertRaises(ValueError):review_batch({'items':[]})
        with self.assertRaises(ValueError):review_purchase(self.case(),'missing')
    def test_whole_package_cash_is_distinct_from_consumed_cost(self):
        c=self.case();c['consumed_units']='95';c['billable_units']='95';r=review_purchase(c,'A')
        self.assertEqual(r['modeled_purchase_cash_difference'],'350.00')
        candidate=next(q for q in r['report']['quotes'] if q['quote_id']=='B')
        self.assertEqual(candidate['purchase_cash'],'450.00');self.assertEqual(candidate['consumed_inventory_cost'],'427.50')
    def test_context_total_and_negotiation_cases(self):
        r=demo_context()['purchase_review'];self.assertEqual(r['modeled_purchase_cash_difference'],'670.00')
        self.assertEqual(r['quote_comparisons'],3);self.assertEqual(r['needs_new_quote'],2)
        self.assertEqual([x['case_id'] for x in r['items'] if x['action']=='negotiate'],['DT-1043','DT-1046'])
    def test_hash_changes_with_inputs_but_is_deterministic(self):
        c=self.case();before=review_purchase(c,'A')
        self.assertEqual(before['input_sha256'],review_purchase(c,'A')['input_sha256'])
        c['quotes'][1]['landed_cost_per_package']='44'
        self.assertNotEqual(before['input_sha256'],review_purchase(c,'A')['input_sha256'])
