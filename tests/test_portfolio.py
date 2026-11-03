import copy
import unittest
from drugtreasury.portfolio import plan_portfolio

def request():
    base={'ndc':'00000111122','units_per_package':'10','consumed_units':'10','billable_units':'10','minimum_contribution':'0'}
    cases=[dict(base,case_id='early',service_date='2026-10-10',net_collectible_per_unit='10',downside_net_collectible_per_unit='10'),
           dict(base,case_id='late',service_date='2026-10-20',net_collectible_per_unit='7',downside_net_collectible_per_unit='7')]
    q={'ndc':'00000111122','units_per_package':'10','available_packages':'1','quoted_date':'2026-10-01','valid_through':'2026-10-08','available_date':'2026-10-05'}
    return {'decision_date':'2026-10-05','capital_limit':'140','cases':cases,'quotes':[
        dict(q,quote_id='cheap',landed_cost_per_package='60'),dict(q,quote_id='early-only',landed_cost_per_package='80',expiry_date='2026-10-15')]}

class PortfolioTests(unittest.TestCase):
    def test_global_plan_avoids_greedy_failure(self):
        r=plan_portfolio(request())
        self.assertTrue(r['optimal']);self.assertEqual(r['purchase_cash'],'140.00')
        self.assertEqual(r['plan'][0]['allocations'][0]['resource_id'],'quote:early-only')
        self.assertEqual(r['plan'][1]['allocations'][0]['resource_id'],'quote:cheap')
    def test_shared_capital_and_supply(self):
        for change in ('budget','supply'):
            r=request()
            if change=='budget':r['capital_limit']='139.99'
            else:r['quotes'][1]['available_packages']='0'
            self.assertIsNone(plan_portfolio(r)['plan'])
    def test_inventory_used_once_without_purchase_cash(self):
        r=request();r['quotes']=[];r['capital_limit']='0'
        r['inventory']=[{'lot_id':'lot','ndc':'00000111122','units_per_package':'10','packages':'2','cost_per_package':'60','available_date':'2026-10-01','expiry_date':'2026-11-01'}]
        result=plan_portfolio(r);self.assertTrue(result['optimal']);self.assertEqual(result['purchase_cash'],'0.00')
        self.assertEqual(result['total_economic_cost'],'120.00')
        r['inventory'][0]['packages']='1';self.assertIsNone(plan_portfolio(r)['plan'])
    def test_whole_package_waste_fully_costed(self):
        r=request();r['cases']=r['cases'][:1];r['cases'][0].update(consumed_units='11',billable_units='11',net_collectible_per_unit='20',downside_net_collectible_per_unit='20')
        result=plan_portfolio(r);self.assertEqual(result['plan'][0]['package_rounding_waste_units'],'9')
        self.assertEqual(result['plan'][0]['acquisition_cost'],'140.00')
    def test_split_supplier_order(self):
        r=request();r['cases']=r['cases'][:1];r['cases'][0].update(consumed_units='20',billable_units='20')
        result=plan_portfolio(r);self.assertEqual(len(result['plan'][0]['allocations']),2)
    def test_expired_and_future_quotes_excluded(self):
        r=request();r['quotes'][0]['valid_through']='2026-10-04'
        self.assertEqual(plan_portfolio(r)['status'],'manual_review')
        self.assertEqual(len(plan_portfolio(r)['excluded_resources']),1)
    def test_search_limit_not_claimed_optimal(self):
        r=request();r['max_states']='1';result=plan_portfolio(r)
        self.assertEqual(result['status'],'search_limit_reached');self.assertFalse(result['optimal'])
    def test_fractional_package_counts_and_duplicates_rejected(self):
        r=request();r['quotes'][0]['available_packages']='1.5'
        with self.assertRaises(ValueError):plan_portfolio(r)
        r=request();r['cases'].append(r['cases'][0])
        with self.assertRaises(ValueError):plan_portfolio(r)
    def test_permutation_does_not_change_plan(self):
        r=request();a=plan_portfolio(r);r['cases'].reverse();r['quotes'].reverse()
        self.assertEqual(a,plan_portfolio(r))
    def test_exact_solver_matches_independent_exhaustive_oracle(self):
        import itertools,random
        rng=random.Random(824)
        for _ in range(40):
            r=request();r['quotes'].append(dict(r['quotes'][0],quote_id='third'))
            r['capital_limit']=str(rng.randint(80,200))
            for q in r['quotes']:
                q['landed_cost_per_package']=str(rng.randint(20,95));q['available_packages']=str(rng.randint(0,2))
            possibilities=[]
            for choices in itertools.product(range(3),repeat=2):
                if any(choices.count(i)>int(q['available_packages']) for i,q in enumerate(r['quotes'])):continue
                if any(r['quotes'][choice].get('expiry_date','9999-12-31')<case['service_date'] for choice,case in zip(choices,r['cases'])):continue
                costs=[int(r['quotes'][i]['landed_cost_per_package']) for i in choices]
                if costs[0]>100 or costs[1]>70 or sum(costs)>int(r['capital_limit']):continue
                possibilities.append(sum(costs))
            result=plan_portfolio(r)
            if possibilities:self.assertEqual(result['total_economic_cost'],f'{min(possibilities):.2f}')
            else:self.assertIsNone(result['plan'])
