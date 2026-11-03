import json
import unittest
from pathlib import Path
from drugtreasury.procedure import estimate
from drugtreasury.service import execute

ROOT = Path(__file__).resolve().parent.parent


class ProcedureEconomicsTests(unittest.TestCase):
    def request(self):
        return json.loads((ROOT / 'fixtures/procedure.json').read_text())

    def predicted(self):
        q = self.request()
        q['pricing'] = {'kind':'supplier_forecast','source_reference':'SYNTHETIC forecast',
                        'request':json.loads((ROOT / 'fixtures/supplier_forecast.json').read_text())}
        return q

    def test_all_costs_and_administration_collections_included(self):
        r = estimate(self.request())
        self.assertEqual(r['base']['fully_loaded_profit'], '130.80')
        self.assertEqual(r['downside']['fully_loaded_profit'], '7.48')
        self.assertEqual(r['base']['direct_contribution'], '190.80')
        self.assertEqual(r['base']['staff_cost'], '40.00')
        self.assertEqual(r['base']['financing_cost'], '4.44')
        self.assertEqual(r['packages_to_buy'], '10')
        self.assertEqual(r['status'], 'financial_assumptions_pass')
        self.assertFalse(r['operational_approval'])

    def test_cent_ceiling_passes_and_next_cent_fails(self):
        q = self.request(); limit = estimate(q)['max_locked_price_per_package']
        self.assertEqual(limit, '45.73')
        q['pricing']['price_per_package'] = limit
        self.assertTrue(estimate(q)['financial_checks_pass'])
        q['pricing']['price_per_package'] = '45.74'
        self.assertFalse(estimate(q)['financial_checks_pass'])
        self.assertIn('downside_profit_below_floor', estimate(q)['reasons'])

    def test_waste_full_packages_and_existing_stock_costed(self):
        q = self.request(); q.update(units_required='101', on_hand_units='5', on_hand_cost_per_unit='4')
        r = estimate(q)
        self.assertEqual(r['packages_to_buy'], '10')
        self.assertEqual(r['unused_purchased_units_costed'], '4')
        self.assertEqual(r['base']['purchase_cash'], '450.00')
        self.assertEqual(r['base']['on_hand_cost'], '20.00')
        q.update(on_hand_units='200')
        r = estimate(q)
        self.assertEqual(r['packages_to_buy'], '0'); self.assertEqual(r['base']['purchase_cash'], '0.00')
        self.assertEqual(r['base']['on_hand_cost'], '404.00'); self.assertIsNone(r['max_locked_price_per_package'])

    def test_profit_is_not_funding_or_net_bank_cash(self):
        q = self.request(); q['funding'].update(available_cash='1000', minimum_reserve='500')
        r = estimate(q)
        self.assertEqual(r['base']['cash_shortfall'], '15.00')
        self.assertGreater(float(r['base']['fully_loaded_profit']), 0)
        self.assertIn('cash_reserve_shortfall', r['reasons'])
        self.assertEqual(r['max_locked_price_per_package'], '43.50')

    def test_positive_forecast_result_stays_exploratory_and_uses_upper_cost(self):
        q = self.predicted(); r = estimate(q)
        self.assertEqual(r['status'], 'illustrative_forecast_only')
        self.assertEqual(r['base']['purchase_cash'], '448.50')
        self.assertEqual(r['downside']['purchase_cash'], '465.90')
        self.assertFalse(r['quote_checks_pass']); self.assertFalse(r['operational_approval'])
        self.assertIn('forecast_is_not_a_firm_offer', r['reasons'])

    def test_missing_forecast_history_does_not_become_zero_acquisition_cost(self):
        q = self.predicted(); q['pricing']['request']['observations'] = []
        r = estimate(q)
        self.assertEqual(r['status'], 'needs_price_evidence'); self.assertIsNone(r['base'])

    def test_timing_and_quantity_forecast_mismatch_fails(self):
        for changes in [{'packages':'9'},{'decision_at':'2026-11-04T10:00:00Z'},{'target_date':'2026-11-24'}]:
            q = self.predicted(); q['pricing']['request'].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):estimate(q)

    def test_expired_unavailable_late_quotes_cannot_pass(self):
        for change, reason in [({'valid_through':'2026-11-02'},'quote_not_current_on_decision_date'),
                               ({'available_packages':'9'},'insufficient_quoted_supply'),
                               ({'delivery_on':'2026-11-18'},'delivery_after_service')]:
            q = self.request(); q['pricing'].update(change); r = estimate(q)
            self.assertFalse(r['quote_checks_pass']); self.assertIn(reason, r['reasons'])
            self.assertEqual(r['status'], 'financial_review_required')

    def test_administration_is_an_assumption_not_automatically_added(self):
        q = self.request(); q['collections'].update(base_administration_cash='0',downside_administration_cash='0')
        r = estimate(q)
        self.assertEqual(r['downside']['fully_loaded_profit'], '-120.52')
        self.assertFalse(r['financial_checks_pass'])

    def test_invalid_inputs_fail_closed(self):
        changes = [lambda q:q['collections'].update(downside_drug_cash='900'),
                   lambda q:q['funding'].update(downside_gap_days='40'),
                   lambda q:q['funding'].update(annual_rate='8'),
                   lambda q:q['costs'].update(staff_minutes='-1'),
                   lambda q:q['costs'].update(source_reference=''),
                   lambda q:q['pricing'].update(ndc='00069023901'),
                   lambda q:q['pricing'].update(units_per_package='20'),
                   lambda q:q.update(service_date='2026-11-01')]
        for change in changes:
            q = self.request(); change(q)
            with self.assertRaises(ValueError):estimate(q)

    def test_same_service_engine_and_deterministic_hash(self):
        q = self.request(); a = estimate(q)
        self.assertEqual(a, execute('/unreachable/db','/v1/procedure-estimate',{'request':q}))
        q['costs']['supplies'] = '26'
        self.assertNotEqual(a['input_sha256'], estimate(q)['input_sha256'])

    def test_stock_only_needs_no_new_quote_but_requires_known_count_cost_source(self):
        q=self.predicted();q['on_hand_units']='100';q['on_hand_cost_per_unit']='4.50'
        q['pricing']['request']['observations']=[]
        r=estimate(q)
        self.assertEqual(r['status'],'financial_assumptions_pass')
        self.assertFalse(r['purchase_required']);self.assertEqual(r['price_basis'],'on_hand_inventory')
        self.assertEqual(r['base']['on_hand_cost'],'450.00');self.assertIsNone(r['supplier_forecast'])
        q['stock_evidence']['counted_on']='2026-11-04'
        with self.assertRaises(ValueError):estimate(q)

    def test_impossible_past_promised_delivery_cannot_pass_new_purchase(self):
        q=self.request();q['pricing']['delivery_on']='2020-01-01'
        r=estimate(q)
        self.assertFalse(r['quote_checks_pass']);self.assertEqual(r['status'],'financial_review_required')
        self.assertIn('promised_delivery_precedes_decision',r['reasons'])
