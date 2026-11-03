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
    def test_quote_evaluation(self):
        case=json.loads((F/'market_case.json').read_text())
        status,result=self.request('POST','/v1/evaluate',{'case':case})
        self.assertEqual(status,200);self.assertEqual(result['recommended_quote_id'],'B')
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
