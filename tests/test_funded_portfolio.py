"""Dated funding integration, checked against a separate day-by-day oracle."""
import copy,itertools,json,random,unittest
from datetime import date,timedelta
from pathlib import Path
from drugtreasury.portfolio import plan_portfolio
F=Path(__file__).resolve().parents[1]/'fixtures'

class FundedPortfolioTests(unittest.TestCase):
    def setUp(self):self.request=json.loads((F/'funded_portfolio.json').read_text())
    def test_more_expensive_deferred_quote_is_only_fundable_choice(self):
        unfunded=copy.deepcopy(self.request);unfunded.pop('funding')
        self.assertEqual(plan_portfolio(unfunded)['purchase_cash'],'100.00')
        result=plan_portfolio(self.request)
        self.assertTrue(result['optimal']);self.assertEqual(result['purchase_cash'],'110.00')
        self.assertEqual(result['plan'][0]['allocations'][0]['resource_id'],'quote:deferred')
        self.assertGreater(result['funding']['pruned_options'],0)
        for scenario in ['base','downside']:
            self.assertEqual(result['funding']['cash_calendar'][scenario]['additional_funding_to_preserve_reserve'],'0.00')
            self.assertTrue(result['funding']['cash_calendar'][scenario]['cash_conservation_check'])
    def test_late_or_lower_downside_collections_can_make_every_quote_unfundable(self):
        for field,value in [('downside_date','2026-10-25'),('downside_expected_cash','99')]:
            r=copy.deepcopy(self.request);r['funding']['receipts'][0][field]=value
            self.assertEqual(plan_portfolio(r)['status'],'manual_review')
    def test_committed_credit_allows_immediate_choice_without_inventing_cash(self):
        self.request['funding']['committed_credit_limit']='100'
        result=plan_portfolio(self.request)
        self.assertEqual(result['purchase_cash'],'100.00')
        projected=result['funding']['cash_calendar']['downside']
        self.assertEqual(projected['additional_funding_to_preserve_reserve'],'100.00')
        self.assertEqual(projected['unfunded_after_committed_credit'],'0.00')
    def test_same_day_receipt_does_not_fund_earlier_same_day_payable(self):
        self.request['quotes'][1]['payment_due_date']='2026-10-10'
        self.assertEqual(plan_portfolio(self.request)['status'],'manual_review')
    def test_existing_obligations_and_reserve_are_real_constraints(self):
        self.request['funding']['minimum_reserve']='11'
        self.assertEqual(plan_portfolio(self.request)['status'],'manual_review')
        self.request['funding']['opening_cash']='11'
        self.assertEqual(plan_portfolio(self.request)['status'],'optimal')
        self.request['funding']['obligations']=[{'event_id':'OLD-BILL','case_id':'PRIOR','due_date':'2026-10-19','outstanding_amount':'50','source_reference':'SYNTHETIC'}]
        self.assertEqual(plan_portfolio(self.request)['status'],'manual_review')
    def test_on_hand_inventory_creates_no_new_supplier_payment(self):
        self.request['quotes']=[]
        self.request['inventory']=[{'lot_id':'received','ndc':'00000111122','units_per_package':'10','packages':'1','cost_per_package':'90','available_date':'2026-10-01'}]
        result=plan_portfolio(self.request)
        self.assertEqual(result['purchase_cash'],'0.00')
        self.assertEqual(result['funding']['cash_calendar']['base']['supplier_payments_in_horizon'],'0.00')
    def test_evidence_dates_and_duplicate_case_receipts_rejected(self):
        bads=[]
        for key,value in [('payment_due_date','2026-12-01'),('payment_due_date','2026-10-01'),('payment_terms_source','')]:
            r=copy.deepcopy(self.request);r['quotes'][0][key]=value;bads.append(r)
        for key,value in [('base_collection_date','2026-10-14'),('downside_collection_date','2026-12-01'),('collection_source_reference','')]:
            r=copy.deepcopy(self.request);r['cases'][0][key]=value;bads.append(r)
        r=copy.deepcopy(self.request);r['funding']['start_date']='2026-10-06';bads.append(r)
        r=copy.deepcopy(self.request);r['funding']['receipts'][0]['case_id']=r['cases'][0]['case_id'];bads.append(r)
        for r in bads:
            with self.assertRaises(ValueError):plan_portfolio(r)
    def test_search_bound_still_never_claims_optimal(self):
        self.request['max_states']='1'
        result=plan_portfolio(self.request)
        self.assertEqual(result['status'],'search_limit_reached');self.assertFalse(result['optimal'])
    def test_input_permutation_does_not_change_result(self):
        a=plan_portfolio(self.request);self.request['quotes'].reverse()
        self.assertEqual(a,plan_portfolio(self.request))
    def test_small_random_problems_match_independent_exhaustive_funding_oracle(self):
        rng=random.Random(2652026)
        for trial in range(100):
            r=copy.deepcopy(self.request)
            r['cases']=[{**r['cases'][0],'case_id':f'CASE-{i}'} for i in range(3)]
            r['quotes'].append({**r['quotes'][1],'quote_id':'third'})
            r['funding']['opening_cash']=str(rng.randint(0,160))
            r['funding']['committed_credit_limit']=str(rng.randint(0,70))
            r['capital_limit']=str(rng.randint(120,500))
            for q in r['quotes']:
                q['landed_cost_per_package']=str(rng.randint(40,140));q['available_packages']=str(rng.randint(1,3))
                q['payment_due_date']=rng.choice(['2026-10-05','2026-10-10','2026-10-20','2026-11-05'])
            candidates=[]
            for choices in itertools.product(range(3),repeat=3):
                if any(choices.count(i)>int(q['available_packages']) for i,q in enumerate(r['quotes'])):continue
                costs=[int(r['quotes'][i]['landed_cost_per_package']) for i in choices]
                if sum(costs)>int(r['capital_limit']) or any(v>200 for v in costs):continue
                valid=True
                for scenario in ['base','downside']:
                    cash=int(r['funding']['opening_cash']);credit=int(r['funding']['committed_credit_limit'])
                    day=date(2026,10,5)
                    while day<=date(2026,11,30):
                        cash-=sum(cost for i,cost in zip(choices,costs) if r['quotes'][i]['payment_due_date']==day.isoformat())
                        if cash+credit<0:valid=False;break
                        if day==date(2026,10,10):cash+=120
                        if day==date(2026,10,30):cash+=600
                        day+=timedelta(days=1)
                    if not valid:break
                if valid:candidates.append(sum(costs))
            actual=plan_portfolio(r)
            if candidates:
                self.assertEqual(actual['status'],'optimal',trial)
                self.assertEqual(actual['total_economic_cost'],f'{min(candidates):.2f}',trial)
            else:self.assertEqual(actual['status'],'manual_review',trial)
