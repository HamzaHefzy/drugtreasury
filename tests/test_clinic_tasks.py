import http.client
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest

from drugtreasury.clinic_workspace import Workspace, now
from drugtreasury.clinic_server import create_clinic_server


class ClinicTaskTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=str(Path(self.temp.name)/'clinic.sqlite')
        self.book=Workspace(self.path)
        self.users=[]
        for email in ('one@example.test','two@example.test'):
            self.book.add_user(email,'a long test password 123')
            token=self.book.login(email,'a long test password 123')
            self.users.append(self.book.session(token)['user_id'])
        self.user=self.users[0]
        self.clinic=self.book.create(self.user,{'name':'Tasks','specialty':'Rheumatology','currency':'USD'})['clinic_id']

    def tearDown(self):
        self.book.close();self.temp.cleanup()

    def review(self):
        for kind,file in [('cases','pilot_cases.csv'),('invoice','variance_demo.json'),('rebates','rebate_tracker.json')]:
            staged=self.book.preview(self.user,self.clinic,{'kind':kind,'filename':file,'content':(Path(__file__).parents[1]/'fixtures'/file).read_text()})
            self.book.commit(self.user,self.clinic,staged['import_id'])
        return self.book.review(self.user,self.clinic)

    def test_real_saved_review_derivation_idempotence_and_restart(self):
        review=self.review()
        tasks=self.book.derive_tasks(self.user,self.clinic,review['review_id'])['tasks']
        self.assertEqual({t['kind'] for t in tasks},{'pending','invoice','rebates'})
        self.assertEqual(len(tasks),7)  # three unquoted cases, one invoice, three rebate programs
        self.assertEqual(tasks,self.book.derive_tasks(self.user,self.clinic,review['review_id'])['tasks'])
        invoice=next(t for t in tasks if t['kind']=='invoice')
        self.assertEqual(invoice['finding']['remaining_potential_overcharge'],'35.00')
        self.assertFalse(invoice['verified_recovery'])
        self.book.close();self.book=Workspace(self.path)
        self.assertEqual(tasks,self.book.tasks(self.user,self.clinic)['tasks'])
        other=self.book.review(self.user,self.clinic)
        self.book.derive_tasks(self.user,self.clinic,other['review_id'])
        self.assertEqual(len(self.book.tasks(self.user,self.clinic)['tasks']),14)

    def test_underpayment_queue_snapshot_not_recomputed(self):
        finding={'claim_id':'C1','line_id':'L1','status':'manual_review','reasons':['missing_contract'],'potential_underpayment':None}
        result={'audits':[{'kind':'underpayments','import_id':'source-test','result':{'exception_queue':[finding]}}]}
        with self.book.db:
            self.book.db.execute('INSERT INTO clinic_reviews VALUES(?,?,?,?)',('review-test',self.clinic,now(),json.dumps(result)))
        task=self.book.derive_tasks(self.user,self.clinic,'review-test')['tasks'][0]
        self.assertEqual(task['finding'],finding)
        self.assertEqual(task['source_import_id'],'source-test')

    def test_status_assignment_validation_and_immutable_events(self):
        task=self.book.derive_tasks(self.user,self.clinic,self.review()['review_id'])['tasks'][0]
        identity=task['task_id']
        for payload in ({'status':'paid'},{'recovered_amount':'100.00'},{'status':'resolved'},{'status':'dismissed'},{'assigned_to':self.users[1]},{'note':'x'*2001}):
            with self.assertRaises(ValueError):self.book.update_task(self.user,self.clinic,identity,payload)
        self.assertEqual(len(self.book.get_task(self.user,self.clinic,identity)['events']),1)
        self.book.invite_local_user(self.user,self.clinic,'two@example.test')
        updated=self.book.update_task(self.user,self.clinic,identity,{'status':'in_progress','assigned_to':self.users[1],'note':'Investigating'})
        self.assertEqual(updated['assigned_to'],self.users[1])
        updated=self.book.update_task(self.users[1],self.clinic,identity,{'status':'resolved','note':'Reviewed source discrepancy','evidence_reference':'local-evidence:review-1'})
        self.assertEqual(len(updated['events']),3)
        self.assertEqual(updated['finding'],task['finding'])
        self.assertFalse(updated['verified_recovery'])
        for statement in ('UPDATE clinic_task_events SET action="changed"','DELETE FROM clinic_task_events','UPDATE clinic_tasks SET finding="{}"','DELETE FROM clinic_tasks'):
            with self.assertRaises(sqlite3.IntegrityError),self.book.db:self.book.db.execute(statement)
        self.assertEqual(self.book.update_task(self.user,self.clinic,identity,{'status':'open','assigned_to':None})['status'],'open')

    def test_cross_clinic_review_and_task_isolation(self):
        review=self.review();task=self.book.derive_tasks(self.user,self.clinic,review['review_id'])['tasks'][0]
        other=self.book.create(self.users[1],{'name':'Other','specialty':'Rheumatology','currency':'USD'})['clinic_id']
        for operation in [lambda:self.book.tasks(self.users[1],self.clinic),lambda:self.book.get_task(self.users[1],self.clinic,task['task_id']),lambda:self.book.update_task(self.users[1],self.clinic,task['task_id'],{'note':'x'}),lambda:self.book.derive_tasks(self.users[1],self.clinic,review['review_id']),lambda:self.book.derive_tasks(self.users[1],other,review['review_id']),lambda:self.book.get_task(self.users[1],other,task['task_id'])]:
            with self.assertRaises(LookupError):operation()

    def test_http_auth_csrf_and_mapping_statelessness(self):
        review=self.review()
        server=create_clinic_server(self.path,0)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        def request(path,payload=None,cookie=None,csrf=None,method='POST'):
            connection=http.client.HTTPConnection('127.0.0.1',server.server_port,timeout=5)
            headers={'Content-Type':'application/json'}
            if cookie:headers['Cookie']=cookie
            if csrf:headers['X-CSRF-Token']=csrf
            connection.request(method,path,json.dumps(payload) if payload is not None else None,headers)
            response=connection.getresponse();status=response.status;response_headers=dict(response.getheaders());data=json.loads(response.read());connection.close()
            return status,data,response_headers
        try:
            _,_,headers=request('/clinic-api/login',{'email':'one@example.test','password':'a long test password 123'})
            cookie=headers['Set-Cookie'].split(';')[0]
            _,session,_=request('/clinic-api/session',cookie=cookie,method='GET');csrf=session['csrf_token']
            base='/clinic-api/clinics/'+self.clinic
            path=base+'/reviews/'+review['review_id']+'/tasks'
            self.assertEqual(request(path,{})[0],401)
            self.assertEqual(request(path,{},cookie)[0],403)
            status,queue,_=request(path,{},cookie,csrf);self.assertEqual(status,200)
            task_path=base+'/tasks/'+queue['tasks'][0]['task_id']
            self.assertEqual(request(task_path,{'note':'x'},cookie)[0],403)
            self.assertEqual(request(task_path,{'status':'in_progress'},cookie,csrf)[0],200)
            self.assertEqual(request(base+'/tasks',cookie=cookie,method='GET')[0],200)
            headers_payload={'kind':'cases','csv':'case id,ndc11\nC1,123\n','delimiter':','}
            before=self.book.db.execute('SELECT count(*) FROM clinic_imports').fetchone()[0]
            self.assertEqual(request(base+'/map-headers',headers_payload,cookie)[0],403)
            status,mapped,_=request(base+'/map-headers',headers_payload,cookie,csrf)
            self.assertEqual(status,200);self.assertEqual(mapped['headers'],['case id','ndc11']);self.assertEqual(len(mapped['suggestions']),2)
            self.assertEqual(request(base+'/map-headers',{**headers_payload,'csv':'a,a\n'},cookie,csrf)[0],422)
            status,preview,_=request(base+'/map-preview',{'kind':'cases','csv':'a\n1\n','mapping':{}},cookie,csrf)
            self.assertEqual(status,200);self.assertFalse(preview['can_import'])
            self.assertEqual(before,self.book.db.execute('SELECT count(*) FROM clinic_imports').fetchone()[0])
            _,_,second_headers=request('/clinic-api/login',{'email':'two@example.test','password':'a long test password 123'})
            second=second_headers['Set-Cookie'].split(';')[0]
            _,session2,_=request('/clinic-api/session',cookie=second,method='GET')
            for endpoint,payload in [(path,{}),(task_path,{'note':'x'}),(base+'/map-headers',headers_payload),(base+'/map-preview',{})]:
                self.assertEqual(request(endpoint,payload,second,session2['csrf_token'])[0],404)
        finally:
            server.shutdown();server.server_close();thread.join()
