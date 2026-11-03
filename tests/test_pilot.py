import copy
import unittest
from drugtreasury.demo import demo_context
from drugtreasury.pilot import stock_position,reconcile_purchase,reconcile_payment
class PilotOperationsTests(unittest.TestCase):
    def case(self):return demo_context()['cases'][0]['case']
    def outcome(self):return {'ndc':self.case()['ndc'],'packages':'10','baseline_was_intended':True,'baseline_recorded_at':'2026-10-05T09:00:00-04:00','review_recorded_at':'2026-10-05T09:05:00-04:00','ordered_on':'2026-10-06','invoiced_on':'2026-10-08','invoice_reference':'SYNTHETIC-INV','all_in_invoice_total':'450','confirmed_credits':'0','lost_baseline_rebates':'0','extra_staff_minutes':'10','loaded_hourly_cost':'30','rebates_and_fees_final':True}
    def test_stock_reduces_order_but_still_costs_existing_units(self):
        c=self.case();p={'ndc':c['ndc'],'usable_unreserved_units':'50','cost_per_billing_unit':'4.50','counted_on':'2026-10-05','source_reference':'SYNTHETIC count'}
        r=stock_position({'case':c,'position':p,'baseline_quote_id':'A'})
        b=next(q for q in r['review']['report']['quotes'] if q['quote_id']=='B')
        self.assertEqual(b['packages_to_buy'],'5');self.assertEqual(b['purchase_cash'],'225.00');self.assertEqual(b['consumed_inventory_cost'],'450.00')
        self.assertEqual(c['available_inventory_units'],'0');self.assertEqual(r['state'],'planning_position_only')
        for changes in [{'ndc':'00000111122'},{'counted_on':'2026-10-06'},{'source_reference':''},{'usable_unreserved_units':'-1'}]:
            with self.subTest(changes=changes):
                changed=copy.deepcopy(p);changed.update(changes)
                with self.assertRaises(ValueError):stock_position({'case':c,'position':changed,'baseline_quote_id':'A'})
    def test_recorded_difference_subtracts_rebates_and_staff_cost_and_can_be_negative(self):
        o=self.outcome();o['lost_baseline_rebates']='20'
        r=reconcile_purchase({'case':self.case(),'baseline_quote_id':'A','outcome':o})
        self.assertEqual(r['purchase_cost_difference'],'330.00');self.assertEqual(r['incremental_staff_cost'],'5.00');self.assertEqual(r['net_recorded_benefit'],'325.00')
        self.assertFalse(r['verified_by_system']);self.assertFalse(r['collected_cash_savings_claim'])
        o['all_in_invoice_total']='900';o['rebates_and_fees_final']=False
        r=reconcile_purchase({'case':self.case(),'baseline_quote_id':'A','outcome':o})
        self.assertEqual(r['net_recorded_benefit'],'-125.00');self.assertEqual(r['state'],'provisional')
    def test_incomparable_or_post_recommendation_baseline_rejected(self):
        for change in [{'ndc':'00000111122'},{'packages':'11'},{'baseline_was_intended':False},{'baseline_recorded_at':'2026-10-05T10:00:00-04:00'},{'review_recorded_at':'2026-10-06T09:05:00-04:00'},{'ordered_on':'2026-10-20'},{'invoiced_on':'2026-10-01'},{'confirmed_credits':'451'},{'invoice_reference':''}]:
            with self.subTest(change=change):
                o=self.outcome();o.update(change)
                with self.assertRaises(ValueError):reconcile_purchase({'case':self.case(),'baseline_quote_id':'A','outcome':o})
    def test_payment_worksheet_preserves_imbalance_and_never_confirms_bank(self):
        x={'charge':'1500','drug_cost':'900','payer_reported_cash':'800','patient_reported_cash':'0','remaining_receivable':'200','contractual_adjustment':'500'}
        r=reconcile_payment(x);self.assertTrue(r['balanced']);self.assertEqual(r['reported_cash_less_drug_cost'],'-100.00');self.assertFalse(r['bank_confirmed'])
        x['payer_reported_cash']='1000';r=reconcile_payment(x)
        self.assertFalse(r['balanced']);self.assertEqual(r['imbalance'],'-200.00');self.assertEqual(r['state'],'manual_review')
    def test_quote_csv_is_atomic_and_rejects_unknown_columns_products_and_duplicates(self):
        from drugtreasury.pilot import import_quotes
        header='case_id,quote_id,supplier,ndc,quoted_date,valid_through,available_date,available_packages,landed_cost_per_package\n'
        row='DT-1042,C,EXAMPLE-C,00069023801,2026-10-04,2026-10-10,2026-10-08,20,44\n'
        c=self.case();r=import_quotes({'cases':[c],'csv':header+row})
        self.assertEqual(r['imported_quotes'],1);self.assertEqual(len(c['quotes']),2);self.assertEqual(len(r['cases'][0]['quotes']),3)
        for text in [header,header+row+row,header.replace('supplier','patient_name')+row,header+row.replace('00069023801','00000111122'),header+row.replace('DT-1042','unknown')]:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):import_quotes({'cases':[c],'csv':text})
                self.assertEqual(len(c['quotes']),2)
    def test_signed_half_cent_uses_financial_half_up_rounding(self):
        from decimal import Decimal
        from drugtreasury.pilot import amount
        self.assertEqual(amount(Decimal('1.005')),'1.01');self.assertEqual(amount(Decimal('-1.005')),'-1.01')
    def test_actual_portal_batch_requires_all_margin_exceptions_resolved_and_enforces_funding(self):
        from drugtreasury.pilot import plan_purchase_batch
        cases=[r['case'] for r in demo_context()['cases']]
        request={'cases':cases,'capital_limit':'15000','opening_cash':'10000','minimum_reserve':'1000','supplier_due_date':'2026-11-04','terms_source_reference':'SYNTHETIC net30','collection_source_reference':'SYNTHETIC 45/90 days'}
        self.assertEqual(plan_purchase_batch(request)['result']['status'],'manual_review')
        cases[1]['quotes'][1]['landed_cost_per_package']='900';cases[4]['quotes'][1]['landed_cost_per_package']='545'
        result=plan_purchase_batch(request)['result'];self.assertEqual(result['status'],'optimal');self.assertEqual(result['scheduled_cases'],5)
        self.assertEqual(result['purchase_cash'],'8580.00')
        self.assertEqual(result['funding']['cash_calendar']['downside']['unfunded_after_committed_credit'],'0.00')
        request['opening_cash']='8000';self.assertEqual(plan_purchase_batch(request)['result']['status'],'manual_review')
        cases[0]['available_inventory_units']='5'
        with self.assertRaises(ValueError):plan_purchase_batch(request)
