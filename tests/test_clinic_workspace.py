import json
import sqlite3
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
import unittest
from pathlib import Path

from drugtreasury.clinic_workspace import Workspace, digest

FIXTURES = Path(__file__).parents[1] / 'fixtures'
PASSWORD = 'a long test password 123'


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = str(Path(self.temp.name) / 'clinic.sqlite')
        self.book = Workspace(self.path)
        self.users = []
        for email in ('one@example.test', 'two@example.test'):
            self.book.add_user(email, PASSWORD)
            token = self.book.login(email, PASSWORD)
            self.users.append(self.book.session(token)['user_id'])
        self.clinic = self.book.create(self.users[0], {'name':'Clinic', 'specialty':'Oncology', 'currency':'USD'})['clinic_id']

    def tearDown(self):
        self.book.close()
        self.temp.cleanup()

    def stage(self, kind, content=None):
        return self.book.preview(self.users[0], self.clinic, {'kind':kind, 'filename':kind+'.csv', 'content': content if content is not None else (FIXTURES / ('pilot_'+kind+'.csv')).read_text()})

    def test_membership_scope_for_every_operation(self):
        staged = self.stage('cases')
        self.assertEqual(self.book.clinics(self.users[1]), [])
        for operation in [lambda:self.book.overview(self.users[1],self.clinic), lambda:self.book.get_import(self.users[1],self.clinic,staged['import_id']), lambda:self.book.commit(self.users[1],self.clinic,staged['import_id']), lambda:self.book.review(self.users[1],self.clinic), lambda:self.book.preview(self.users[1],self.clinic,{}), lambda:self.book.invite_local_user(self.users[1],self.clinic,'two@example.test')]:
            with self.assertRaises(LookupError): operation()

    def test_full_fixture_review_restart_and_idempotence(self):
        for kind in ('cases','quotes','outcomes'):
            staged = self.stage(kind)
            self.assertEqual(staged['status'],'validated',staged)
            first = self.book.commit(self.users[0],self.clinic,staged['import_id'])
            self.assertEqual(first, self.book.commit(self.users[0],self.clinic,staged['import_id']))
        review = self.book.review(self.users[0],self.clinic)
        self.assertEqual(len(review['decisions']),3)
        self.assertEqual(review['outcome_validation']['cases'],3)
        self.book.close()
        self.book = Workspace(self.path)
        overview = self.book.overview(self.users[0],self.clinic)
        self.assertEqual(overview['record_counts'],{'cases':3,'quotes':6,'outcomes':3})
        self.assertEqual(overview['reviews'][0]['review_id'],review['review_id'])
        self.assertEqual(len(overview['imports']),3)

    def test_concurrent_preview_retries_return_one_import_and_event(self):
        ready = threading.Barrier(3)
        start = threading.Event()
        attempted = [threading.Event(), threading.Event()]
        payload = {'kind':'cases', 'filename':'cases.csv',
                   'content':(FIXTURES/'pilot_cases.csv').read_text()}

        def preview(index):
            book = Workspace(self.path)
            try:
                book.db.set_trace_callback(lambda sql: attempted[index].set()
                                           if sql.startswith('BEGIN') else None)
                ready.wait(timeout=5)
                if not start.wait(timeout=5):
                    raise TimeoutError('Preview never started')
                return book.preview(self.users[0], self.clinic, payload)
            finally:
                book.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(preview, i) for i in range(2)]
            ready.wait(timeout=5)
            # Both writers must reach their transaction while a third connection
            # holds the write lock. Before the fix both had read "absent" here.
            self.book.db.execute('BEGIN IMMEDIATE')
            try:
                start.set()
                for event in attempted:
                    self.assertTrue(event.wait(timeout=5))
            finally:
                self.book.db.rollback()
            results = [future.result(timeout=5) for future in futures]
        self.assertEqual(results[0], results[1])
        self.assertEqual(self.book.db.execute('SELECT count(*) FROM clinic_imports').fetchone()[0], 1)
        self.assertEqual(self.book.db.execute("SELECT count(*) FROM clinic_events WHERE action='import_previewed'").fetchone()[0], 1)

    def test_malformed_preview_is_rejected_before_storage(self):
        for kind, content in [([], 'x'), ({}, 'x'), ('unsupported', 'x'),
                              ('cases', '\ud800')]:
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                self.book.preview(self.users[0], self.clinic,
                                  {'kind':kind, 'filename':'cases.csv', 'content':content})
        self.assertEqual(self.book.overview(self.users[0],self.clinic)['imports'], [])
        self.assertFalse(self.book.db.in_transaction)

    def test_duplicate_batch_rolls_back_all_new_records(self):
        content = (FIXTURES/'pilot_cases.csv').read_text()
        lines = content.splitlines()
        original=self.stage('cases',lines[0]+'\n'+lines[1]+'\n')
        self.book.commit(self.users[0],self.clinic,original['import_id'])
        # A fresh record precedes the duplicate, so this proves transactional rollback.
        batch=self.stage('cases',lines[0]+'\n'+lines[2]+'\n'+lines[1]+'\n')
        with self.assertRaises(sqlite3.IntegrityError):self.book.commit(self.users[0],self.clinic,batch['import_id'])
        self.assertEqual(self.book.overview(self.users[0],self.clinic)['record_counts'],{'cases':1})
        self.assertEqual(self.book.get_import(self.users[0],self.clinic,batch['import_id'])['status'],'validated')

    def test_session_expiry_logout_and_password(self):
        with self.assertRaises(PermissionError):self.book.login('one@example.test','wrong')
        token=self.book.login('one@example.test',PASSWORD)
        self.book.logout(token)
        with self.assertRaises(PermissionError):self.book.session(token)
        token=self.book.login('one@example.test',PASSWORD)
        with self.book.db:self.book.db.execute('UPDATE clinic_sessions SET expires=? WHERE session_hash=?',('2000-01-01T00:00:00+00:00',digest(token)))
        with self.assertRaises(PermissionError):self.book.session(token)

    def test_cross_join_failures_commit_no_rows(self):
        quotes=self.stage('quotes')
        with self.assertRaises(ValueError):self.book.commit(self.users[0],self.clinic,quotes['import_id'])
        self.assertEqual(self.book.overview(self.users[0],self.clinic)['record_counts'],{})
        cases=self.stage('cases');self.book.commit(self.users[0],self.clinic,cases['import_id'])
        outcomes=(FIXTURES/'pilot_outcomes.csv').read_text().replace(',A,',',MISSING,')
        staged=self.stage('outcomes',outcomes)
        with self.assertRaises(ValueError):self.book.commit(self.users[0],self.clinic,staged['import_id'])
        self.assertEqual(self.book.overview(self.users[0],self.clinic)['record_counts'],{'cases':3})

    def test_pending_incomplete_outcomes_and_unquoted_cases(self):
        staged=self.stage('cases');self.book.commit(self.users[0],self.clinic,staged['import_id'])
        review=self.book.review(self.users[0],self.clinic)
        self.assertTrue(review['pending'])
        staged=self.stage('quotes');self.book.commit(self.users[0],self.clinic,staged['import_id'])
        content=(FIXTURES/'pilot_outcomes.csv').read_text().replace(',True,',',False,')
        staged=self.stage('outcomes',content);self.book.commit(self.users[0],self.clinic,staged['import_id'])
        review=self.book.review(self.users[0],self.clinic)
        self.assertIsNone(review['outcome_validation'])
        self.assertEqual(len(review['pending']),3)

    def test_financial_json_formatting_cannot_duplicate_committed_evidence(self):
        request=json.loads((FIXTURES/'underpayment_review.json').read_text())
        request['lines']=request['lines'][:1]
        first=self.stage('underpayments',json.dumps(request,separators=(',',':')))
        self.assertEqual(first['status'],'validated')
        self.book.commit(self.users[0],self.clinic,first['import_id'])
        reformatted=self.stage('underpayments',json.dumps(request,indent=4,sort_keys=True))
        self.assertNotEqual(first['import_id'],reformatted['import_id'])
        self.assertNotEqual(first['source_sha256'],reformatted['source_sha256'])
        self.assertEqual(reformatted['status'],'validated')
        with self.assertRaises(sqlite3.IntegrityError):
            self.book.commit(self.users[0],self.clinic,reformatted['import_id'])
        overview=self.book.overview(self.users[0],self.clinic)
        self.assertEqual(overview['record_counts'],{'underpayments':1})
        self.assertEqual(self.book.get_import(self.users[0],self.clinic,reformatted['import_id'])['status'],'validated')
        self.assertEqual(self.book.get_import(self.users[0],self.clinic,first['import_id'])['status'],'committed')

    def test_future_observed_quote_rejects_entire_outcome_batch(self):
        cases=self.stage('cases');self.book.commit(self.users[0],self.clinic,cases['import_id'])
        quotes=(FIXTURES/'pilot_quotes.csv').read_text()
        # Change the second case, so one valid outcome is inserted before the
        # invalid future-evidence outcome and must be rolled back with it.
        quotes=quotes.replace('SYNTHETIC-OUTCOME-2,A,SYNTHETIC-A,00000111122,2026-10-04',
                              'SYNTHETIC-OUTCOME-2,A,SYNTHETIC-A,00000111122,2026-10-06')
        staged=self.stage('quotes',quotes)
        self.assertEqual(staged['status'],'validated')
        self.book.commit(self.users[0],self.clinic,staged['import_id'])
        outcomes=self.stage('outcomes')
        self.assertEqual(outcomes['status'],'validated')
        with self.assertRaisesRegex(ValueError,'Future quote'):
            self.book.commit(self.users[0],self.clinic,outcomes['import_id'])
        self.assertEqual(self.book.overview(self.users[0],self.clinic)['record_counts'],{'cases':3,'quotes':6})
        self.assertEqual(self.book.get_import(self.users[0],self.clinic,outcomes['import_id'])['status'],'validated')
