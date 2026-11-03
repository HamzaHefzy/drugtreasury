import copy,json,random,unittest
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path
from drugtreasury.treasury import cash_calendar
from drugtreasury.service import execute
F=Path(__file__).resolve().parents[1]/'fixtures'
class CashCalendarTests(unittest.TestCase):
    def setUp(self):self.request=json.loads((F/'cash_calendar.json').read_text())
    def test_delayed_collections_create_funding_need_despite_positive_base_cash(self):
        r=cash_calendar(self.request)
        self.assertEqual(r['base']['ending_cash'],'6000.00')
        self.assertEqual(r['base']['additional_funding_to_preserve_reserve'],'0.00')
        self.assertEqual(r['downside']['additional_funding_to_preserve_reserve'],'3000.00')
        self.assertEqual(r['downside']['first_funding_date'],'2026-10-15')
        self.assertEqual(r['downside']['ending_cash'],'4600.00')
        self.assertEqual(r['downside']['lowest_cash_before_funding'],'-2000.00')
    def test_same_day_receipt_does_not_hide_intraday_need(self):
        self.request['receipts'][0]['base_date']='2026-10-15'
        r=cash_calendar(self.request)['base']
        self.assertEqual(r['additional_funding_to_preserve_reserve'],'3000.00')
        self.assertEqual(r['closing_days_below_reserve'],0)
        self.assertEqual(r['intraday_days_below_reserve'],1)
    def test_committed_credit_is_capacity_not_an_invented_cash_receipt(self):
        self.request['committed_credit_limit']='3000'
        r=cash_calendar(self.request)['downside']
        self.assertEqual(r['additional_funding_to_preserve_reserve'],'3000.00')
        self.assertEqual(r['unfunded_after_committed_credit'],'0.00')
        self.assertEqual(r['ending_cash'],'4600.00')
    def test_overdue_outstanding_invoice_is_due_at_start(self):
        self.request['obligations'][0]['due_date']='2026-09-01'
        r=cash_calendar(self.request)
        self.assertEqual(r['overdue_obligations_due_at_start'],['SYNTHETIC-INVOICE-A'])
        self.assertEqual(r['base']['daily'][0]['supplier_due'],'4000.00')
    def test_past_uncollected_receipt_requires_new_forecast(self):
        self.request['receipts'][0]['base_date']='2026-10-04'
        with self.assertRaises(ValueError):cash_calendar(self.request)
    def test_after_horizon_receipts_remain_visible_and_do_not_fund_current_bills(self):
        self.request['receipts'][0]['downside_date']='2027-01-01'
        r=cash_calendar(self.request)
        self.assertEqual(r['downside']['expected_collections_in_horizon'],'2800.00')
        self.assertEqual(r['after_horizon']['downside_receipts'][0]['amount'],'3800.00')
        self.assertEqual(r['downside']['ending_cash'],'800.00')
    def test_empty_schedule_and_initial_reserve_shortfall(self):
        self.request.update(obligations=[],receipts=[],opening_cash='400',minimum_reserve='500')
        r=cash_calendar(self.request)['base']
        self.assertEqual(r['additional_funding_to_preserve_reserve'],'100.00')
        self.assertEqual(r['first_funding_date'],'2026-10-05')
        self.assertEqual(r['ending_cash'],'400.00')
    def test_duplicates_invalid_stress_floats_and_missing_evidence_rejected(self):
        bads=[]
        a=copy.deepcopy(self.request);a['obligations'].append(a['obligations'][0]);bads.append(a)
        for field,value in [('downside_date','2026-10-10'),('downside_expected_cash','5000'),('base_expected_cash',12.5),('source_reference','')]:
            a=copy.deepcopy(self.request);a['receipts'][0][field]=value;bads.append(a)
        a=copy.deepcopy(self.request);a['end_date']='2029-01-01';bads.append(a)
        for a in bads:
            with self.assertRaises(ValueError):cash_calendar(a)
    def test_shuffled_events_same_snapshot_and_random_cash_conservation(self):
        rng=random.Random(920)
        for trial in range(40):
            a=copy.deepcopy(self.request)
            for obligation in a['obligations']:obligation['outstanding_amount']=str(rng.randint(1,9000))
            for receipt in a['receipts']:
                receipt['base_expected_cash']=str(rng.randint(1,9000));receipt['downside_expected_cash']=str(int(receipt['base_expected_cash'])//2)
            before=cash_calendar(a);rng.shuffle(a['obligations']);rng.shuffle(a['receipts']);after=cash_calendar(a)
            self.assertEqual(before,after)
            for scenario in ['base','downside']:
                p=before[scenario]
                expected=Decimal(a['opening_cash'])+Decimal(p['expected_collections_in_horizon'])-Decimal(p['supplier_payments_in_horizon'])
                self.assertEqual(Decimal(p['ending_cash']),expected)
                self.assertTrue(p['cash_conservation_check'])
    def test_api_dispatch_preserves_cash_projection(self):
        self.assertEqual(execute(':memory:','/v1/cash-calendar',{'request':self.request}),cash_calendar(self.request))
