"""Browser-demo boundary and live Python calculation integration checks."""
import hashlib
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from drugtreasury.algorithm import evaluate
from drugtreasury.demo import build_demo, create_demo_server, demo_context
from drugtreasury.portfolio import plan_portfolio


class DemoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=create_demo_server(0)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.base=f'http://127.0.0.1:{cls.server.server_address[1]}'
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
    def post(self,path,data):
        request=Request(self.base+path,json.dumps(data).encode(),{'Content-Type':'application/json'})
        return json.load(urlopen(request))
    def test_mapping_inspection_uses_same_python_contract(self):
        from drugtreasury.clinic_mapping import preview_clinic_csv
        request = {'csv': (Path(__file__).resolve().parents[1] / 'fixtures/pilot_quotes.csv').read_text(), 'inspect': True}
        result = self.post('/api/clinic-map-preview', request)
        self.assertEqual(result, preview_clinic_csv(request))
        self.assertEqual(result['suggested_kind'], 'quotes')
        request['csv'] = 'case_id,patient_name\nC1,PRIVATE\n'
        self.assertFalse(self.post('/api/clinic-map-preview', request)['source_allowed'])

    def test_live_price_change_and_unsafe_fallback(self):
        case=demo_context()['cases'][0]['case']
        initial=self.post('/api/evaluate',case)
        self.assertEqual(initial['recommended_quote_id'],'B')
        case['quotes'][0]['landed_cost_per_package']='40'
        improved=self.post('/api/evaluate',case)
        self.assertEqual(improved,evaluate(case))
        self.assertEqual(improved['recommended_quote_id'],'A')
        self.assertEqual(improved['quotes'][0]['base_economic_contribution'],'146.29')
        case['quotes'][0]['landed_cost_per_package']='80';case['quotes'][1]['landed_cost_per_package']='60'
        unsafe=self.post('/api/evaluate',case)
        self.assertEqual(unsafe['decision'],'manual_review');self.assertIsNone(unsafe['recommended_quote_id'])
    def test_shared_budget_failure_and_complete_recovery(self):
        request=demo_context()['portfolio_request'];request['capital_limit']='100'
        self.assertEqual(self.post('/api/portfolio',request)['status'],'manual_review')
        request['capital_limit']='140'
        result=self.post('/api/portfolio',request)
        self.assertEqual(result,plan_portfolio(request))
        self.assertEqual(result['purchase_cash'],'140.00')
        self.assertEqual(result['plan'][0]['allocations'][0]['resource_id'],'quote:early-only')
    def test_purchase_review_recalculates_money_without_promoting_it_to_realized(self):
        context=demo_context();request={'items':[{'case':c['case'],'baseline_quote_id':'A'} for c in context['cases']]}
        result=self.post('/api/review',request)
        self.assertEqual(result['modeled_purchase_cash_difference'],'670.00')
        request['items'][0]['case']['quotes'][0]['landed_cost_per_package']='40'
        result=self.post('/api/review',request)
        self.assertEqual(result['modeled_purchase_cash_difference'],'320.00')
        self.assertEqual(result['verified_realized_savings'],'0.00')
    def test_funded_plan_changes_when_opening_cash_changes(self):
        request=demo_context()['funded_request']
        self.assertEqual(self.post('/api/portfolio',request)['purchase_cash'],'110.00')
        request['funding']['opening_cash']='100'
        self.assertEqual(self.post('/api/portfolio',request)['purchase_cash'],'100.00')
        request['funding']['opening_cash']='0'
        request['funding']['receipts'][0]['base_expected_cash']='0';request['funding']['receipts'][0]['downside_expected_cash']='0'
        self.assertEqual(self.post('/api/portfolio',request)['status'],'manual_review')
    def test_context_has_traceable_real_sources_and_explicit_synthetic_assumptions(self):
        context=json.load(urlopen(self.base+'/bootstrap.json'))
        self.assertIn('synthetic',context['data_type'])
        self.assertEqual(context['cases'][0]['reference']['payment_limit'],'5.792')
        for c in context['cases']:
            self.assertEqual(c['case']['ndc'],c['reference']['ndc'])
            self.assertEqual(c['case']['units_per_package'],c['reference']['units_per_package'])
            self.assertEqual(len(c['reference']['mapping_sha256']),64)
        self.assertEqual(context['research']['selected_model_evaluation']['drop_5pct_false_negatives'],21)
    def test_static_build_preserves_the_executed_engine_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=build_demo(tmp);sources=json.loads((Path(tmp)/'engine.json').read_text())
            for name,source in sources.items():
                self.assertEqual(hashlib.sha256(source.encode()).hexdigest(),report['engine_sources'][name])
            self.assertNotIn('sqlite3',sources['arithmetic.py'])
            self.assertIn('from .arithmetic import',sources['algorithm.py'])
            self.assertTrue((Path(tmp)/'index.html').exists())
    def test_demo_cannot_open_ledger_or_read_arbitrary_files(self):
        for path in ['/../README.md','/README.md','/api/contracts','/api/remittances','/data/private/cases.csv']:
            with self.assertRaises(HTTPError) as caught:urlopen(self.base+path)
            self.assertEqual(caught.exception.code,404);caught.exception.close()
        with self.assertRaises(HTTPError) as caught:self.post('/api/contracts',{})
        self.assertEqual(caught.exception.code,404);caught.exception.close()
    def test_host_and_origin_restrictions(self):
        for headers in [{'Host':'untrusted.example'},{'Origin':'https://untrusted.example'}]:
            request=Request(self.base+'/api/evaluate',b'{}',headers)
            with self.assertRaises(HTTPError) as caught:urlopen(request)
            self.assertEqual(caught.exception.code,403);caught.exception.close()
    def test_invalid_assumptions_fail_instead_of_recommending(self):
        case=demo_context()['cases'][0]['case']
        case['downside_net_collectible_per_unit']='1000'
        with self.assertRaises(HTTPError) as caught:self.post('/api/evaluate',case)
        self.assertEqual(caught.exception.code,422);caught.exception.close()
        case['quotes'][0]['landed_cost_per_package']=12.25
        with self.assertRaises(HTTPError) as caught:self.post('/api/evaluate',case)
        self.assertEqual(caught.exception.code,422);caught.exception.close()

    def test_portal_operations_share_python_calculations(self):
        case=demo_context()['cases'][0]['case']
        r=self.post('/api/stock',{'case':case,'baseline_quote_id':'A','position':{'ndc':case['ndc'],'usable_unreserved_units':'50','cost_per_billing_unit':'4.5','counted_on':'2026-10-05','source_reference':'SYNTHETIC count'}})
        self.assertEqual(r['review']['modeled_purchase_cash_difference'],'175.00')
        r=self.post('/api/payment',{'charge':'1500','payer_reported_cash':'800','patient_reported_cash':'0','remaining_receivable':'200','contractual_adjustment':'500','drug_cost':'900'})
        self.assertTrue(r['balanced']);self.assertFalse(r['bank_confirmed'])
        context=json.load(urlopen(self.base+'/bootstrap.json'))
        self.assertEqual(context['market']['frozen_predictions'],14)
        for asset in ['/logo.svg','/portal.js']:
            with urlopen(self.base+asset) as response:self.assertEqual(response.status,200)

if __name__=='__main__':unittest.main()
