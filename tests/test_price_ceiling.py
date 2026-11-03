import copy,json,random,unittest
from decimal import Decimal
from pathlib import Path
from drugtreasury.algorithm import evaluate
from drugtreasury.arithmetic import money
F=Path(__file__).resolve().parents[1]/'fixtures'
class PriceCeilingTests(unittest.TestCase):
    def case(self):return json.loads((F/'market_case.json').read_text())
    def test_exact_financed_ceiling_includes_cent_rounding(self):
        c=self.case();c.update(net_collectible_per_unit='5.5024',downside_net_collectible_per_unit='4.6336',billable_units='100',consumed_units='100',capital_limit='15000',annual_cost_of_capital='.08',base_capital_days='45',downside_capital_days='90')
        r=evaluate(c);self.assertEqual(r['purchase_price_limit']['max_landed_cost_per_package'],'45.44')
        c['quotes'][0]['landed_cost_per_package']='45.44';self.assertTrue(evaluate(c)['quotes'][0]['eligible'])
        c['quotes'][0]['landed_cost_per_package']='45.45';self.assertFalse(evaluate(c)['quotes'][0]['eligible'])
    def test_cash_limit_can_bind_before_margin(self):
        c=self.case();c['capital_limit']='123.45'
        self.assertEqual(evaluate(c)['purchase_price_limit']['max_landed_cost_per_package'],'123.45')
    def test_no_purchase_and_no_feasible_price_are_explicit(self):
        c=self.case();c.update(available_inventory_units='10',inventory_cost_per_unit='120')
        r=evaluate(c);self.assertEqual(r['purchase_price_limit']['status'],'no_incremental_purchase')
        self.assertIsNone(r['purchase_price_limit']['max_landed_cost_per_package'])
        c.update(available_inventory_units='5',inventory_cost_per_unit='300')
        self.assertEqual(evaluate(c)['purchase_price_limit']['status'],'no_price_meets_floors')
    def test_price_headroom_does_not_override_expired_quote(self):
        c=self.case();c['quotes'][1]['valid_through']='2026-10-04'
        r=evaluate(c);self.assertGreater(Decimal(r['quotes'][1]['price_headroom_per_package']),0)
        self.assertFalse(r['quotes'][1]['eligible']);self.assertIn('quote_expired',r['quotes'][1]['reasons'])
    def test_against_independent_cent_enumeration_with_inventory_and_financing(self):
        rng=random.Random(703)
        for i in range(60):
            c=self.case();consumed=rng.randint(1,20);on_hand=rng.randint(0,consumed-1)
            c.update(billable_units=str(consumed),consumed_units=str(consumed),available_inventory_units=str(on_hand),inventory_cost_per_unit=str(rng.randint(0,5)),units_per_package=str(rng.randint(1,10)),net_collectible_per_unit=str(rng.randint(2,8)),downside_net_collectible_per_unit='2',capital_limit=str(rng.randint(1,20)),annual_cost_of_capital='.19',base_capital_days='50',downside_capital_days='120')
            result=evaluate(c);actual=result['purchase_price_limit']['max_landed_cost_per_package'];needed=Decimal(consumed-on_hand);pkg=Decimal(c['units_per_package']);n=(needed/pkg).__ceil__();valid=[]
            for cents in range(int(Decimal(c['capital_limit'])*100)+1):
                price=Decimal(cents)/100;cash=money(price*n);cost=money(Decimal(on_hand)*Decimal(c['inventory_cost_per_unit'])+needed*price/pkg)
                f=money(cash*Decimal('.19')*50/365);sf=money(cash*Decimal('.19')*120/365)
                if cash<=Decimal(c['capital_limit']) and money(Decimal(c['net_collectible_per_unit'])*consumed)-cost-f>=0 and money(Decimal(2)*consumed)-cost-sf>=0:valid.append(price)
            expected=str(money(max(valid))) if valid else None
            self.assertEqual(actual,expected,('seeded case',i,c))
