import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path

from drugtreasury.clinic_server import create_clinic_server
from drugtreasury.clinic_workspace import Workspace


class ClinicServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.path=str(Path(cls.temp.name)/'clinic.sqlite')
        book=Workspace(cls.path)
        for email in ('one@example.test','two@example.test'):book.add_user(email,'a long test password 123')
        book.close()
        cls.server=create_clinic_server(cls.path,0)
        cls.port=cls.server.server_port
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join()
        cls.temp.cleanup()

    def request(self, method, path, payload=None, cookie=None, csrf=None, origin=None, host=None):
        headers={}
        if payload is not None:headers['Content-Type']='application/json'
        if cookie:headers['Cookie']=cookie
        if csrf:headers['X-CSRF-Token']=csrf
        if origin:headers['Origin']=origin
        if host:headers['Host']=host
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        connection.request(method,path,json.dumps(payload) if payload is not None else None,headers)
        response=connection.getresponse()
        status=response.status;response_headers=dict(response.getheaders());body=response.read()
        connection.close()
        return status,json.loads(body),response_headers

    def login(self,email):
        status,body,headers=self.request('POST','/clinic-api/login',{'email':email,'password':'a long test password 123'})
        self.assertEqual(status,200)
        cookie=headers['Set-Cookie'].split(';')[0]
        self.assertIn('HttpOnly',headers['Set-Cookie']);self.assertIn('SameSite=Strict',headers['Set-Cookie'])
        status,session,_=self.request('GET','/clinic-api/session',cookie=cookie)
        self.assertEqual(status,200)
        return cookie,session['csrf_token']

    def test_auth_csrf_origin_logout(self):
        self.assertEqual(self.request('GET','/clinic-api/session')[0],401)
        cookie,csrf=self.login('one@example.test')
        self.assertEqual(self.request('POST','/clinic-api/logout',{},cookie=cookie)[0],403)
        self.assertEqual(self.request('POST','/clinic-api/logout',{},cookie=cookie,csrf='wrong')[0],403)
        self.assertEqual(self.request('GET','/clinic-api/session',cookie=cookie,origin='https://evil.example')[0],403)
        self.assertEqual(self.request('GET','/clinic-api/session',cookie=cookie,host='evil.example')[0],403)
        self.assertEqual(self.request('POST','/clinic-api/logout',{},cookie=cookie,csrf=csrf)[0],200)
        self.assertEqual(self.request('GET','/clinic-api/session',cookie=cookie)[0],401)

    def test_http_cross_user_import_review_isolation(self):
        cookie,csrf=self.login('one@example.test')
        second,second_csrf=self.login('two@example.test')
        status,clinic,_=self.request('POST','/clinic-api/clinics',{'name':'Private Clinic','specialty':'Oncology','currency':'USD'},cookie,csrf)
        self.assertEqual(status,201)
        base='/clinic-api/clinics/'+clinic['clinic_id']
        content=(Path(__file__).parents[1]/'fixtures/pilot_cases.csv').read_text()
        status,staged,_=self.request('POST',base+'/imports',{'kind':'cases','filename':'cases.csv','content':content},cookie,csrf)
        self.assertEqual(status,201)
        for method,path,payload in [('GET',base,None),('GET',base+'/readiness',None),('GET',base+'/imports/'+staged['import_id'],None),('POST',base+'/imports/'+staged['import_id']+'/commit',{}),('POST',base+'/reviews',{}),('POST',base+'/imports',{'kind':'cases','filename':'cases.csv','content':content})]:
            self.assertEqual(self.request(method,path,payload,second,second_csrf)[0],404)
        self.assertEqual(self.request('POST',base+'/imports/'+staged['import_id']+'/commit',{},cookie,csrf)[0],200)
        self.assertEqual(self.request('GET',base,cookie=second)[0],404)

    def test_readiness_requires_committed_payloads(self):
        cookie,csrf=self.login('one@example.test')
        status,clinic,_=self.request('POST','/clinic-api/clinics',{'name':'Readiness Clinic','specialty':'Rheumatology','currency':'USD'},cookie,csrf)
        base='/clinic-api/clinics/'+clinic['clinic_id']
        status,result,_=self.request('GET',base+'/readiness',cookie=cookie)
        self.assertEqual(status,200)
        self.assertEqual(result['gates']['purchasing']['status'],'blocked')
        self.assertFalse(result['verified_market_value'])
