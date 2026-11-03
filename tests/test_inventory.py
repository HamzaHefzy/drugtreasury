import csv
import json
import unittest
from pathlib import Path
from decimal import Decimal
from drugtreasury.core import Ledger
from drugtreasury.inventory import Inventory
F=Path(__file__).resolve().parents[1]/'fixtures'
class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.l=Ledger();self.addCleanup(self.l.close);self.i=Inventory(self.l)
        for kind in ('prices','mappings'):
            self.l.import_csv(F/(kind+'.csv'),kind,'2026-10-01','2026-12-31','synthetic')
        with (F/'invoice.csv').open() as f: self.invoice=next(csv.DictReader(f))
        self.l.invoice(self.invoice);self.i.receive(self.invoice['invoice_line_id'])
        self.claim=json.loads((F/'claim.json').read_text())
    def test_allocation_and_journal(self):
        self.i.claim(**self.claim)
        b=self.i.balance(self.invoice['invoice_line_id'])
        self.assertEqual(Decimal(b['remaining_units']),0)
        self.assertEqual(Decimal(b['remaining_cost']),0)
        self.assertEqual(self.l.db.execute("SELECT sum(debit_cents-credit_cents) FROM entries WHERE account='inventory'").fetchone()[0],0)
        self.assertEqual(self.l.db.execute('SELECT sum(debit_cents-credit_cents) FROM entries').fetchone()[0],0)
    def test_replay_and_oversell(self):
        first=self.i.claim(**self.claim)
        self.assertEqual(self.i.claim(**self.claim),first)
        self.claim['line_id']='another'
        with self.assertRaises(ValueError): self.i.claim(**self.claim)
        self.assertEqual(len(self.i.claims()),1)
    def test_rounding_exhausts_inventory(self):
        self.invoice.update(invoice_line_id='fractional',packages='0.3',cost_per_package='3.333333')
        self.l.invoice(self.invoice);self.i.receive('fractional')
        costs=[]
        for n in range(3):
            c=dict(self.claim,line_id='fraction-'+str(n),billed_units='1',charge='2',allocations=[{'invoice_line_id':'fractional','consumed_units':'1'}])
            costs.append(Decimal(self.i.claim(**c)['cost']))
        self.assertEqual(costs,[Decimal('.33'),Decimal('.34'),Decimal('.33')])
        self.assertEqual(Decimal(self.i.balance('fractional')['remaining_cost']),0)
    def test_reconciliation(self):
        self.i.claim(**self.claim)
        self.assertIsNone(self.i.report(self.claim['claim_id'],self.claim['line_id'])['payer_cash'])
        self.l.remittance((F/'remittance.835').read_text(),'ERA')
        r=self.i.report(self.claim['claim_id'],self.claim['line_id'],'ERA:SYNTHETIC-CLAIM-1:SYNTHETIC-LINE-1')
        self.assertEqual(r['payer_cash_contribution'],'-100.00')
        self.assertEqual(r['patient_receivable'],'200.00')
        self.assertEqual(self.l.db.execute("SELECT sum(debit_cents-credit_cents) FROM entries WHERE account='billed_receivable'").fetchone()[0],0)
    def test_failed_allocation_atomic(self):
        self.claim['allocations'].append({'invoice_line_id':'missing','consumed_units':'1'})
        with self.assertRaises(ValueError): self.i.claim(**self.claim)
        self.assertEqual(self.i.claims(),[])
        self.assertEqual(Decimal(self.i.balance(self.invoice['invoice_line_id'])['remaining_units']),10)
