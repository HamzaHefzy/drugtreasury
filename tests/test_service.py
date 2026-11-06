import csv
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from drugtreasury.service import create_server
F=Path(__file__).resolve().parents[1]/'fixtures'
TOKEN='x'*32
class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.server=create_server(str(Path(cls.tmp.name)/'api.db'),TOKEN)
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join();cls.tmp.cleanup()
    def request(self,method,path,payload=None,token=TOKEN,raw=None):
        conn=http.client.HTTPConnection(*self.server.server_address,timeout=15)
        body=raw if raw is not None else json.dumps(payload) if payload is not None else None
        headers={'Content-Type':'application/json'}
        if token is not None:headers['Authorization']='Bearer '+token
        conn.request(method,path,body,headers);r=conn.getresponse();result=json.loads(r.read());conn.close();return r.status,result
    def test_health_and_authentication(self):
        self.assertEqual(self.request('GET','/healthz',token=None)[0],200)
        self.assertEqual(self.request('GET','/v1/schema',token=None)[0],401)
        self.assertEqual(self.request('POST','/v1/evaluate',{},token='wrong')[0],401)
        self.assertEqual(self.request('GET','/v1/schema')[1]['openapi'],'3.1.0')
    def test_operations_plan_requires_auth_and_keeps_readiness_constraints(self):
        payload={'request':json.loads((F/'clinic_operations.json').read_text())}
        self.assertEqual(self.request('POST','/v1/clinic-operations-plan',payload,token=None)[0],401)
        status,result=self.request('POST','/v1/clinic-operations-plan',payload)
        self.assertEqual(status,200);self.assertEqual(result['objective']['completed_ready_appointments'],2)
        self.assertEqual(sorted(x['start_slot'] for x in result['assignments']),[0,2])
        self.assertFalse(result['operational_approval'])
        payload['request']['appointments'][0]['readiness']['clinical_release']['status']='pending'
        status,result=self.request('POST','/v1/clinic-operations-plan',payload)
        self.assertEqual(status,200);self.assertEqual(len(result['excluded']),1)
        payload['request']['slot_minutes']=True
        self.assertEqual(self.request('POST','/v1/clinic-operations-plan',payload)[0],422)

    def test_probabilistic_research_route_authentication_errors_and_low_data(self):
        from unittest.mock import patch
        from drugtreasury.quote_ml import MissingMLDependency
        payload={'request':{}}
        self.assertEqual(self.request('POST','/v1/supplier-probabilistic-research',payload,token=None)[0],401)
        self.assertEqual(self.request('POST','/v1/supplier-probabilistic-research',payload)[0],422)
        with patch('drugtreasury.service.probabilistic_research',side_effect=MissingMLDependency('missing')):
            self.assertEqual(self.request('POST','/v1/supplier-probabilistic-research',payload)[0],503)
        q=json.loads((F/'supplier_forecast.json').read_text());q['method']='probabilistic_tournament'
        status,result=self.request('POST','/v1/supplier-probabilistic-research',{'request':q})
        self.assertEqual(status,200);self.assertFalse(result['market_validated'])
        self.assertIsNone(result['prediction'])

    def test_ml_route_authentication_and_missing_dependency(self):
        from unittest.mock import patch
        from drugtreasury.quote_ml import MissingMLDependency
        payload={'request':{}}
        self.assertEqual(self.request('POST','/v1/supplier-ml-forecast',payload,token=None)[0],401)
        with patch('drugtreasury.service.supplier_ml_forecast',side_effect=MissingMLDependency('missing')):
            status,result=self.request('POST','/v1/supplier-ml-forecast',payload)
        self.assertEqual(status,503)
        self.assertEqual(result['error'],'ml_dependency_unavailable')

    def test_prospective_ml_trial_report_is_authenticated(self):
        self.assertEqual(self.request('POST','/v1/quote-ml-trial/report',{},token=None)[0],401)
        status,result=self.request('POST','/v1/quote-ml-trial/report',{})
        self.assertEqual(status,200)
        self.assertFalse(result.get('market_validated',False))
        self.assertEqual(self.request('POST','/v1/quote-ml-trial/freeze',{'request':{}})[0],422)

    def test_quote_evaluation(self):
        case=json.loads((F/'market_case.json').read_text())
        status,result=self.request('POST','/v1/evaluate',{'case':case})
        self.assertEqual(status,200);self.assertEqual(result['recommended_quote_id'],'B')
    def test_purchase_review_is_authenticated_and_does_not_count_unexecuted_savings(self):
        request=json.loads((F/'purchase_review.json').read_text())
        status,result=self.request('POST','/v1/purchase-review',{'request':request})
        self.assertEqual(status,200);self.assertEqual(result['modeled_purchase_cash_difference'],'670.00')
        self.assertEqual(result['verified_realized_savings'],'0.00')
        self.assertEqual(self.request('POST','/v1/purchase-review',{'request':request},token=None)[0],401)
    def test_http_full_invoice_to_cash_flow(self):
        for kind in ('prices','mappings'):
            status,_=self.request('POST','/v1/reference/import-csv',{'kind':kind,'csv':(F/(kind+'.csv')).read_text(),'start':'2026-10-01','end':'2026-12-31','origin':'SYNTHETIC HTTP test'})
            self.assertEqual(status,200)
        with (F/'invoice.csv').open() as f:invoice=next(csv.DictReader(f))
        self.assertEqual(self.request('POST','/v1/invoices',invoice)[0],200)
        self.assertEqual(self.request('POST','/v1/inventory/receive',{'invoice_line_id':invoice['invoice_line_id']})[0],200)
        self.assertEqual(self.request('POST','/v1/claims',json.loads((F/'claim.json').read_text()))[0],200)
        status,era=self.request('POST','/v1/remittances',{'text':(F/'remittance.835').read_text(),'source_id':'HTTP-ERA'})
        self.assertEqual(status,200)
        status,report=self.request('POST','/v1/reports/claim',{'claim_id':'SYNTHETIC-CLAIM-1','line_id':'SYNTHETIC-LINE-1','remittance_event_id':era['services'][0]['event_id']})
        self.assertEqual(status,200);self.assertEqual(report['payer_cash_contribution'],'-100.00')
    def test_rejects_malformed_float_duplicate_and_extra_fields(self):
        for raw in ('{','{"case":1.2}','{"case":{},"case":{}}','{"case":{},"extra":"x"}'):
            with self.subTest(raw=raw):self.assertEqual(self.request('POST','/v1/evaluate',raw=raw)[0],422)
    def test_body_size_limit_and_unknown_route(self):
        conn=http.client.HTTPConnection(*self.server.server_address,timeout=15)
        conn.putrequest('POST','/v1/evaluate')
        conn.putheader('Authorization','Bearer '+TOKEN)
        conn.putheader('Content-Type','application/json')
        conn.putheader('Content-Length','1048577')
        conn.endheaders()
        response=conn.getresponse()
        self.assertEqual(response.status,413)
        response.read();conn.close()
        self.assertEqual(self.request('POST','/v1/not-real',{})[0],404)
    def test_requires_nontrivial_token(self):
        with self.assertRaises(ValueError):create_server('unused.db','short')

    def test_calibrated_profile_decision_and_forward_replay_over_http(self):
        for kind in ('prices','mappings'):
            self.assertEqual(self.request('POST','/v1/reference/import-csv',{'kind':kind,'csv':(F/(kind+'.csv')).read_text(),'start':'2026-10-01','end':'2026-12-31','origin':'SYNTHETIC HTTP test'})[0],200)
        episodes=json.loads((F/'collection_episodes.json').read_text())
        case=json.loads((F/'calibrated_case.json').read_text())
        status,result=self.request('POST','/v1/collection-profile',{'episodes':episodes,'payer_id':case['payer_id'],'hcpcs':case['hcpcs'],'billing_unit':case['billing_unit'],'decision_date':case['decision_date']})
        self.assertEqual(status,200);self.assertEqual(result['training_cases'],30)
        status,result=self.request('POST','/v1/evaluate-calibrated',{'case':case,'episodes':episodes})
        self.assertEqual(status,200);self.assertEqual(result['usage_status'],'shadow_test_only')
        self.assertEqual(result['quotes'][0]['base_collectible'],'960.98')
        records=json.loads((F/'collection_validation.json').read_text())
        status,result=self.request('POST','/v1/backtest-collections',{'records':records,'episodes':episodes,'evaluation_date':'2026-11-02'})
        self.assertEqual(status,200);self.assertEqual(result['scored_cases'],3)
        self.assertEqual(result['underwater_recall'],'0')
        self.assertFalse(result['counterfactual_savings_claim'])

    def test_dated_cash_calendar_over_http(self):
        request=json.loads((F/'cash_calendar.json').read_text())
        status,result=self.request('POST','/v1/cash-calendar',{'request':request})
        self.assertEqual(status,200)
        self.assertEqual(result['base']['additional_funding_to_preserve_reserve'],'0.00')
        self.assertEqual(result['downside']['additional_funding_to_preserve_reserve'],'3000.00')
        self.assertTrue(result['downside']['cash_conservation_check'])

    def test_funded_portfolio_over_http(self):
        request=json.loads((F/'funded_portfolio.json').read_text())
        status,result=self.request('POST','/v1/portfolio-plan',{'request':request})
        self.assertEqual(status,200)
        self.assertEqual(result['purchase_cash'],'110.00')
        self.assertEqual(result['funding']['cash_calendar']['downside']['unfunded_after_committed_credit'],'0.00')
        request['quotes'][1]['payment_terms_source']=''
        self.assertEqual(self.request('POST','/v1/portfolio-plan',{'request':request})[0],422)
    def test_portal_payment_worksheet_over_authenticated_api(self):
        status,result=self.request('POST','/v1/payment-worksheet',{'request':{'charge':'1500','payer_reported_cash':'800','patient_reported_cash':'0','remaining_receivable':'200','contractual_adjustment':'500','drug_cost':'900'}})
        self.assertEqual(status,200);self.assertEqual(result['reported_cash_less_drug_cost'],'-100.00')
        self.assertFalse(result['bank_confirmed'])
