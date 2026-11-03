import csv
import json
import tempfile
import unittest
from pathlib import Path
from drugtreasury.benchmarks import forecast,validate_history
from drugtreasury.intake import run_pilot,read_csv,CASE_FIELDS
F=Path(__file__).resolve().parents[1]/'fixtures'
class ResearchTests(unittest.TestCase):
    def test_flat_forecast(self):
        f=forecast(['10']*8)
        self.assertEqual(f['point'],10)
        self.assertEqual(f['downside'],10)
        with self.assertRaises(ValueError):forecast(['10']*7)
    def test_heldout_outcome_not_used_for_prediction(self):
        rows=[{'hcpcs':'J1745','quarter':f'{2022+i//4}-{(i%4)*3+1:02d}-01','dosage':'10 MG','payment_limit':'100'} for i in range(13)]
        a=validate_history(rows)
        rows[-1]['payment_limit']='1'
        b=validate_history(rows)
        self.assertEqual(a['predictions'][0]['predicted'],b['predictions'][0]['predicted'])
        self.assertNotEqual(a['predictions'][0]['actual'],b['predictions'][0]['actual'])
    def test_discontinuous_units_rejected(self):
        rows=[{'hcpcs':'J1745','quarter':f'{2022+i//4}-{(i%4)*3+1:02d}-01','dosage':'10 MG' if i<12 else '1 MG','payment_limit':'100'} for i in range(13)]
        with self.assertRaises(ValueError):validate_history(rows)
    def test_csv_pilot(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=run_pilot(F/'pilot_cases.csv',F/'pilot_quotes.csv',tmp,F/'pilot_outcomes.csv')
            self.assertEqual(r['outcomes_scored'],3)
            self.assertEqual(json.loads((Path(tmp)/'outcome_validation.json').read_text())['margin_mae'],'16.67')
    def test_unknown_quote_case(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'bad.csv';p.write_text((F/'pilot_quotes.csv').read_text().replace('SYNTHETIC-OUTCOME-1','UNKNOWN'))
            with self.assertRaises(ValueError):run_pilot(F/'pilot_cases.csv',p,Path(tmp)/'out')
            self.assertFalse((Path(tmp)/'out').exists())
    def test_bad_csv_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'bad.csv';p.write_text('patient_name,amount\nPerson,10\n')
            with self.assertRaises(ValueError):read_csv(p,CASE_FIELDS)
