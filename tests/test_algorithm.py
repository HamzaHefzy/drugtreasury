import copy
import json
import unittest
from pathlib import Path
from drugtreasury.algorithm import evaluate, backtest

F=Path(__file__).resolve().parents[1]/'fixtures'
class AlgorithmTests(unittest.TestCase):
    def setUp(self): self.case=json.loads((F/'market_case.json').read_text())
    def test_recommends_only_downside_safe_quote(self):
        r=evaluate(self.case)
        self.assertEqual(r['recommended_quote_id'],'B')
        self.assertIn('downside_below_minimum',r['quotes'][0]['reasons'])
        self.assertEqual(r['quotes'][1]['base_contribution'],'200.00')
    def test_whole_packages_and_partial_inventory(self):
        self.case.update(billable_units='11',consumed_units='12',available_inventory_units='1',inventory_cost_per_unit='70',capital_limit='2000')
        q=evaluate(self.case)['quotes'][1]
        self.assertEqual(q['packages_to_buy'],'2')
        self.assertEqual(q['purchase_cash'],'1600.00')
        self.assertEqual(q['consumed_inventory_cost'],'950.00')
        self.assertEqual(q['unallocated_purchase_units'],'9')
    def test_capital_limit(self):
        self.case['capital_limit']='799'
        self.assertEqual(evaluate(self.case)['decision'],'manual_review')
    def test_delivery_expiry_and_supply(self):
        for field,value,reason in [('available_date','2026-10-16','arrives_after_service'),('valid_through','2026-10-04','quote_expired'),('available_packages','0','insufficient_supply'),('quoted_date','2026-10-06','quote_not_known_at_decision')]:
            with self.subTest(field=field):
                c=copy.deepcopy(self.case);c['quotes'][1][field]=value
                self.assertIn(reason,evaluate(c)['quotes'][1]['reasons'])
                self.assertIsNone(evaluate(c)['recommended_quote_id'])
    def test_product_mismatch(self):
        self.case['quotes'][1]['ndc']='99999111122'
        with self.assertRaises(ValueError): evaluate(self.case)
    def test_invalid_units_and_downside(self):
        for patch in ({'consumed_units':'9'},{'units_per_package':'0'},{'downside_net_collectible_per_unit':'101'}):
            c=copy.deepcopy(self.case);c.update(patch)
            with self.assertRaises(ValueError): evaluate(c)
    def test_backtest_metrics(self):
        r=backtest(json.loads((F/'backtest.json').read_text()))
        self.assertEqual(r['cases'],3)
        self.assertEqual(r['margin_mae'],'16.67')
        self.assertEqual(r['underwater_precision'],'1')
        self.assertEqual(r['underwater_recall'],'1')
    def test_backtest_rejects_incomplete_duplicate_and_future_data(self):
        records=json.loads((F/'backtest.json').read_text())
        records[0]['collections_complete']=False
        with self.assertRaises(ValueError): backtest(records)
        records[0]['collections_complete']=True
        with self.assertRaises(ValueError): backtest([records[0],records[0]])
        records[0]['case']['quotes'][0]['quoted_date']='2026-10-06'
        with self.assertRaises(ValueError): backtest(records)

class PublishedPricingTests(unittest.TestCase):
    def setUp(self):
        from drugtreasury.core import Ledger
        self.ledger=Ledger();self.addCleanup(self.ledger.close)
        for kind in ('prices','mappings'):
            self.ledger.import_csv(F/(kind+'.csv'),kind,'2026-10-01','2026-12-31','SYNTHETIC')
        self.case=json.loads((F/'market_case.json').read_text())
        self.case.update(collection_fraction='0.95',downside_collection_fraction='0.8',price_published_date='2026-09-17',mapping_published_date='2026-09-17')
    def test_uses_published_rate_instead_of_manual_prediction(self):
        from drugtreasury.algorithm import evaluate_published_cms
        r=evaluate_published_cms(self.ledger,self.case)
        self.assertEqual(r['cms_payment_limit'],'120.123')
        self.assertEqual(r['quotes'][0]['base_collectible'],'1141.17')
        self.assertIn('price_sha256',r['source_evidence'])
    def test_source_not_yet_known(self):
        from drugtreasury.algorithm import evaluate_published_cms
        self.case['price_published_date']='2026-10-06'
        with self.assertRaises(ValueError):evaluate_published_cms(self.ledger,self.case)
    def test_wrong_package_and_invalid_collection_assumption(self):
        from drugtreasury.algorithm import evaluate_published_cms
        self.case['units_per_package']='1'
        with self.assertRaises(ValueError):evaluate_published_cms(self.ledger,self.case)
        self.case['units_per_package']='10';self.case['collection_fraction']='1.1'
        with self.assertRaises(ValueError):evaluate_published_cms(self.ledger,self.case)

class FinancingTests(unittest.TestCase):
    def test_positive_drug_spread_can_fail_financing_floor(self):
        c=json.loads((F/'market_case.json').read_text())
        c.update(annual_cost_of_capital='0.20',base_capital_days='180',downside_capital_days='365')
        r=evaluate(c)
        q=r['quotes'][1]
        self.assertEqual(q['base_contribution'],'200.00')
        self.assertEqual(q['financing_cost'],'78.90')
        self.assertEqual(q['downside_economic_contribution'],'-110.00')
        self.assertEqual(r['decision'],'manual_review')
    def test_financing_assumptions_cannot_be_partial(self):
        c=json.loads((F/'market_case.json').read_text());c['annual_cost_of_capital']='0.1'
        with self.assertRaises(ValueError):evaluate(c)
