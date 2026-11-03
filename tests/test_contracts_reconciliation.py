import copy
import json
import tempfile
import unittest
from pathlib import Path
from drugtreasury.core import Ledger
from drugtreasury.contracts import ContractBook
F=Path(__file__).resolve().parents[1]/'fixtures'
def contract():
    return {'contract_id':'contract-1','payer_id':'payer-1','hcpcs':'J9999','valid_from':'2026-10-01','valid_through':'2026-12-31','known_on':'2026-09-01','basis':'fixed_per_unit','rate':'100','payer_share':'0.8','payer_collection_fraction':'1','patient_collection_fraction':'0.5','downside_payer_collection_fraction':'0.95','downside_patient_collection_fraction':'0','source_reference':'SYNTHETIC signed schedule'}
class ContractTests(unittest.TestCase):
    def setUp(self):
        self.l=Ledger();self.addCleanup(self.l.close);self.b=ContractBook(self.l)
        self.l.import_csv(F/'mappings.csv','mappings','2026-10-01','2026-12-31','synthetic')
        self.case=json.loads((F/'market_case.json').read_text());self.case.update(payer_id='payer-1',hcpcs='J9999',mapping_published_date='2026-09-17')
    def test_known_effective_contract_and_collection_components(self):
        self.b.save(contract());r=self.b.evaluate(self.case)
        self.assertEqual(r['quotes'][0]['base_collectible'],'900.00')
        self.assertEqual(r['quotes'][0]['downside_collectible'],'760.00')
        self.assertEqual(r['contract_evidence']['rate_basis'],'fixed_per_unit')
    def test_future_and_overlap_fail_closed(self):
        c=contract();c['known_on']='2026-10-06';self.b.save(c)
        with self.assertRaises(ValueError):self.b.evaluate(self.case)
        c=contract();c['contract_id']='contract-2';self.b.save(c)
        c['contract_id']='contract-3';self.b.save(c)
        with self.assertRaises(ValueError):self.b.evaluate(self.case)
        self.case['contract_id']='contract-2';self.assertEqual(self.b.evaluate(self.case)['contract_evidence']['contract_id'],'contract-2')
    def test_cms_is_published_limit_basis_not_raw_asp(self):
        self.l.import_csv(F/'prices.csv','prices','2026-10-01','2026-12-31','synthetic')
        c=contract();c.update(basis='cms_limit_multiplier',rate='1');self.b.save(c)
        self.case['price_published_date']='2026-09-17'
        self.assertEqual(self.b.evaluate(self.case)['contract_evidence']['allowed_per_unit'],'120.123')
    def test_invalid_scenarios(self):
        c=contract();c['downside_patient_collection_fraction']='0.6'
        with self.assertRaises(ValueError):self.b.save(c)
        c=contract();c['payer_share']='1.1'
        with self.assertRaises(ValueError):self.b.save(c)
    def test_explicit_revision_source_selection(self):
        first=self.l.import_csv(F/'prices.csv','prices','2026-10-01','2026-12-31','first')
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'p.csv';p.write_text('hcpcs,payment_limit\nJ9999,150\n')
            second=self.l.import_csv(p,'prices','2026-10-01','2026-12-31','second')
        self.assertEqual(self.l.lookup('prices','hcpcs','J9999','2026-10-01',first)['payment_limit'],'120.123')
        self.assertEqual(self.l.lookup('prices','hcpcs','J9999','2026-10-01',second)['payment_limit'],'150')
        with self.assertRaises(ValueError):self.l.lookup('prices','hcpcs','J9999','2026-10-01')

class RemittanceDedupTests(unittest.TestCase):
    def setUp(self):
        self.l=Ledger();self.addCleanup(self.l.close);self.text=(F/'remittance.835').read_text()
    def test_renaming_source_does_not_duplicate_cash(self):
        first=self.l.remittance(self.text,'first')[0]
        second=self.l.remittance(self.text,'renamed')[0]
        self.assertEqual(first['event_id'],second['event_id'])
        self.assertEqual(self.l.db.execute("SELECT sum(debit_cents) FROM entries WHERE account='payer_cash'").fetchone()[0],80000)
    def test_conflicting_primary_remittance_rolls_back(self):
        self.l.remittance(self.text,'first')
        changed=self.text.replace('*800*','*900*').replace('*500*','*400*')
        with self.assertRaises(ValueError):self.l.remittance(changed,'second')
        self.assertEqual(self.l.db.execute('SELECT count(*) FROM events').fetchone()[0],1)
    def test_duplicate_ref_within_transaction_rejected(self):
        text='ST*835*1~CLP*C*1*20*20*0~SVC*HC:J9999*10*10**1~DTM*472*20261015~REF*6R*A~SVC*HC:J9999*10*10**1~DTM*472*20261015~REF*6R*A~SE*9*1~'
        with self.assertRaises(ValueError):self.l.remittance(text,'duplicate')
        self.assertEqual(self.l.db.execute('SELECT count(*) FROM events').fetchone()[0],0)

class ContractPortfolioTests(unittest.TestCase):
    def test_end_to_end_contract_derived_global_plan(self):
        ledger=Ledger()
        try:
            ledger.import_csv(F/'mappings.csv','mappings','2026-10-01','2026-12-31','synthetic')
            book=ContractBook(ledger)
            for c in json.loads((F/'payer_contracts.json').read_text()):book.save(c)
            request=json.loads((F/'portfolio_contracts.json').read_text())
            result=book.portfolio(request)
            self.assertEqual(result['purchase_cash'],'140.00')
            self.assertEqual(len(result['contract_evidence_by_case']),2)
            request['cases'][0]['units_per_package']='1'
            with self.assertRaises(ValueError):book.portfolio(request)
        finally:ledger.close()


class ContractFundingTests(unittest.TestCase):
    def test_cash_receipts_come_from_resolved_contract_not_spoofed_case_rates(self):
        ledger=Ledger()
        try:
            ledger.import_csv(F/'mappings.csv','mappings','2026-10-01','2026-12-31','synthetic')
            book=ContractBook(ledger)
            for c in json.loads((F/'payer_contracts.json').read_text()):book.save(c)
            request=json.loads((F/'portfolio_contracts.json').read_text())
            request['funding']={'start_date':request['decision_date'],'end_date':'2026-11-30','opening_cash':'140','minimum_reserve':'0','obligations':[],'receipts':[]}
            for c in request['cases']:
                c.update(base_collection_date='2026-10-30',downside_collection_date='2026-11-15',collection_source_reference='SYNTHETIC payment timing',net_collectible_per_unit='999999',downside_net_collectible_per_unit='999999')
            for q in request['quotes']:q.update(payment_due_date='2026-10-05',payment_terms_source='SYNTHETIC upfront terms')
            result=book.portfolio(request)
            self.assertEqual(result['purchase_cash'],'140.00')
            self.assertEqual(result['funding']['cash_calendar']['base']['expected_collections_in_horizon'],'170.00')
            self.assertEqual(len(result['contract_evidence_by_case']),2)
        finally:ledger.close()
