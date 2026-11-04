import json
import sqlite3
import tempfile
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
