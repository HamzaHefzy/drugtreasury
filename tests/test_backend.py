import sqlite3
import tempfile
import unittest
from pathlib import Path
from drugtreasury.core import Ledger, margin, ndc, number
F = Path(__file__).resolve().parents[1]/'fixtures'

class Tests(unittest.TestCase):
    def setUp(self):
        self.l = Ledger()
        self.addCleanup(self.l.close)
    def load(self, kind):
        return self.l.import_csv(F/(kind+'.csv'),kind,'2026-10-01','2026-12-31','SYNTHETIC')
    def test_ndc(self):
        self.assertEqual(ndc('1234-5678-90'),'01234567890')
        self.assertEqual(ndc('12345-678-90'),'12345067890')
        self.assertEqual(ndc('12345-6789-0'),'12345678900')
        with self.assertRaises(ValueError): ndc('1234567890')
    def test_import_dates_and_idempotency(self):
        self.assertEqual(self.load('prices'),self.load('prices'))
        self.assertEqual(self.l.lookup('prices','hcpcs','J9999','2026-10-01')['payment_limit'],'120.123')
        for day in ('2026-09-30','2027-01-01'):
            with self.assertRaises(ValueError): self.l.lookup('prices','hcpcs','J9999',day)
    def test_mapping(self):
        self.load('mappings')
        self.assertEqual(self.l.lookup('mappings','ndc','00000111122','2026-12-31')['units_per_package'],'10')
    def test_ambiguous(self):
        self.load('prices')
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.csv'; p.write_text('hcpcs,payment_limit\nJ9999,100\n')
            self.l.import_csv(p,'prices','2026-10-01','2026-12-31','revision')
        with self.assertRaises(ValueError): self.l.lookup('prices','hcpcs','J9999','2026-11-01')
    def test_import_rollback(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'p.csv'; p.write_text('hcpcs,payment_limit\nJ9999,100\nJ9999,200\n')
            with self.assertRaises(sqlite3.IntegrityError): self.l.import_csv(p,'prices','2026-10-01','2026-12-31','bad')
        self.assertEqual(self.l.db.execute('SELECT count(*) FROM sources').fetchone()[0],0)
    def test_margin(self):
        r=margin('120.123','10','900','10','10','800')
        self.assertEqual(r['benchmark_contribution'],'301.23')
        self.assertEqual(r['cash_contribution'],'-100.00')
        self.assertTrue(r['underwater_on_cash'])
    def test_waste(self):
        self.assertEqual(margin('120','8','900','10','10','960')['cash_contribution'],'60.00')
    def test_invalid_numbers(self):
        for x in ('NaN','Infinity','-1',0.1,True):
            with self.assertRaises(ValueError): number(x)
        with self.assertRaises(ValueError): margin('1','1','1','0','1')
        with self.assertRaises(ValueError): margin('1','2','1','1','1')
    def test_balanced_idempotent_journal(self):
        e=[('inventory','9','0'),('payable','0','9')]
        self.assertTrue(self.l.post('one','test',{},e))
        self.assertFalse(self.l.post('one','test',{},e))
        with self.assertRaises(ValueError): self.l.post('one','test',{'x':1},e)
        with self.assertRaises(ValueError): self.l.post('two','test',{},[('x','1','0')])
        self.assertEqual(self.l.db.execute('SELECT sum(debit_cents-credit_cents) FROM entries').fetchone()[0],0)
    def test_immutable(self):
        self.l.post('one','test',{},[('x','1','0'),('y','0','1')])
        with self.assertRaises(sqlite3.IntegrityError): self.l.db.execute('DELETE FROM events')
    def test_835(self):
        text=(F/'remittance.835').read_text()
        self.assertEqual(self.l.remittance(text,'ERA')[0]['paid'],'800')
        self.l.remittance(text,'ERA')
        self.assertEqual(self.l.db.execute('SELECT count(*) FROM events').fetchone()[0],1)
        self.assertEqual(self.l.db.execute("SELECT sum(debit_cents) FROM entries WHERE account='patient_receivable'").fetchone()[0],20000)
    def test_bad_835(self):
        text=(F/'remittance.835').read_text()
        for bad in (text.replace('800','801'),text.replace('CAS*CO','CAS*ZZ'),text.replace('SE*8','SE*9')):
            with self.assertRaises(ValueError): self.l.remittance(bad,'bad')
        self.assertEqual(self.l.db.execute('SELECT count(*) FROM events').fetchone()[0],0)
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as t:
            p=str(Path(t)/'db'); a=Ledger(p)
            a.post('one','test',{},[('x','1','0'),('y','0','1')]); a.close()
            b=Ledger(p)
            self.assertEqual(b.db.execute('SELECT count(*) FROM events').fetchone()[0],1)
            b.close()

class ImportAndAtomicTests(unittest.TestCase):
    def test_cms_zip_encoding_and_quarantine(self):
        import zipfile
        from drugtreasury.cms import import_zip
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'cms.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('section 508 Medicare Part B Payment Limit File test.csv',
                    'Preamble café\nHCPCS Code,Payment Limit\n90371,12.123\nA9606,N/A\n'.encode('cp1252'))
            l=Ledger()
            try:
                report=import_zip(l,p,'prices','2026-10-01','2026-12-31','official-test')
                self.assertEqual(report['rows'],1)
                self.assertEqual(len(report['rejected_rows']),1)
                self.assertEqual(l.lookup('prices','hcpcs','90371','2026-11-01')['payment_limit'],'12.123')
            finally: l.close()
    def test_multiline_835_rollback(self):
        text='ST*835*1~CLP*C*1*20*20*0~SVC*HC:J9999*10*10**1~DTM*472*20261015~REF*6R*A~SVC*HC:J9999*10*10**1~DTM*472*20261015~REF*6R*B~SE*9*1~'
        l=Ledger()
        try:
            l.post('ERA:C:B','other',{},[('x','1','0'),('y','0','1')])
            with self.assertRaises(ValueError): l.remittance(text,'ERA')
            self.assertEqual(l.db.execute('SELECT count(*) FROM events').fetchone()[0],1)
        finally: l.close()
