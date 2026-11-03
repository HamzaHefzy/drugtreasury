import copy
import json
import unittest
from pathlib import Path
from drugtreasury.core import Ledger
from drugtreasury.monitor import Monitor
F=Path(__file__).resolve().parents[1]/'fixtures'
class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.l=Ledger();self.addCleanup(self.l.close);self.m=Monitor(self.l)
        self.cases=json.loads((F/'monitor_initial.json').read_text())
    def test_alert_on_changed_risk_only(self):
        self.assertEqual(self.m.scan('one',self.cases)['alerts'],[])
        bad=json.loads((F/'monitor_deteriorated.json').read_text())
        r=self.m.scan('two',bad)
        self.assertEqual(r['alerts'][0]['kind'],'risk_started')
        self.assertEqual(self.m.scan('three',bad)['alerts'],[])
        self.assertEqual(self.m.scan('four',self.cases)['alerts'][0]['kind'],'risk_cleared')
    def test_replay_suppresses_notification_and_conflict_fails(self):
        bad=json.loads((F/'monitor_deteriorated.json').read_text())
        self.assertEqual(len(self.m.scan('one',bad)['alerts']),1)
        self.assertEqual(self.m.scan('one',bad)['alerts'],[])
        with self.assertRaises(ValueError):self.m.scan('one',self.cases)
    def test_material_deterioration_and_summary(self):
        first=self.m.scan('one',self.cases)
        self.assertEqual(first['summary']['purchase_cash_for_eligible_cases'],'800.00')
        changed=copy.deepcopy(self.cases);changed[0]['quotes'][1]['landed_cost_per_package']='830'
        self.assertEqual(self.m.scan('two',changed)['alerts'][0]['kind'],'contribution_deteriorated')
    def test_entire_scan_rolls_back_on_invalid_case(self):
        cases=copy.deepcopy(self.cases);bad=copy.deepcopy(cases[0]);bad['case_id']='bad';bad['quotes']=[];cases.append(bad)
        with self.assertRaises(ValueError):self.m.scan('invalid',cases)
        self.assertEqual(self.l.db.execute("SELECT count(*) FROM events WHERE kind='monitor_run'").fetchone()[0],0)
    def test_duplicates_rejected(self):
        with self.assertRaises(ValueError):self.m.scan('one',self.cases*2)
    def test_financing_deterioration_is_material_even_if_drug_spread_unchanged(self):
        self.m.scan('one',self.cases)
        changed=copy.deepcopy(self.cases)
        changed[0].update(annual_cost_of_capital='0.10',base_capital_days='180',downside_capital_days='180')
        alert=self.m.scan('two',changed)['alerts'][0]
        self.assertEqual(alert['kind'],'contribution_deteriorated')
        self.assertEqual(alert['base_contribution'],'200.00')
        self.assertEqual(alert['base_economic_contribution'],'160.55')
    def test_already_unsafe_case_alerts_if_loss_worsens_materially(self):
        cases=copy.deepcopy(self.cases)
        for quote in cases[0]['quotes']:quote['landed_cost_per_package']='1200'
        first=self.m.scan('one',cases)
        self.assertEqual(first['alerts'][0]['base_contribution'],'-200.00')
        for quote in cases[0]['quotes']:quote['landed_cost_per_package']='1300'
        r=self.m.scan('two',cases)
        self.assertEqual(r['alerts'][0]['kind'],'risk_deteriorated')
        self.assertIsNone(r['alerts'][0]['recommended_quote_id'])
        self.assertEqual(r['alerts'][0]['base_contribution'],'-300.00')
