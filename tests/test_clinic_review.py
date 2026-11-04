import copy
import json
from pathlib import Path
import tempfile
import unittest

from drugtreasury.clinic_imports import validate_import
from drugtreasury.clinic_review import review_clinic_records
from drugtreasury.clinic_workspace import Workspace


class ClinicReviewTests(unittest.TestCase):
    def request(self, outcomes=True):
        records = []
        for kind, filename in [('cases', 'pilot_cases.csv'), ('quotes', 'pilot_quotes.csv'), ('outcomes', 'pilot_outcomes.csv')]:
            if kind == 'outcomes' and not outcomes:
                continue
            checked = validate_import(kind, Path('fixtures', filename).read_text())
            self.assertEqual(checked['status'], 'validated')
            records += [dict(kind=kind, payload=row, import_id='source-' + kind) for row in checked['rows']]
        return dict(financial_records=records, source_imports=sorted({r['import_id'] for r in records}))

    def test_engine_parity_with_workspace_and_exact_provenance(self):
        request = self.request()
        result = review_clinic_records(request)
        with tempfile.TemporaryDirectory() as directory:
            workspace = Workspace(Path(directory)/'local.sqlite3')
            try:
                workspace.add_user('review@example.test', 'a long test password 123')
                token = workspace.login('review@example.test', 'a long test password 123')
                user = workspace.session(token)['user_id']
                clinic = workspace.create(user, dict(name='Synthetic clinic', specialty='Rheumatology', currency='USD'))['clinic_id']
                for kind in ['cases', 'quotes', 'outcomes']:
                    staged = workspace.preview(user, clinic, dict(kind=kind, filename=kind+'.csv', content=Path('fixtures', 'pilot_'+kind+'.csv').read_text()))
                    workspace.commit(user, clinic, staged['import_id'])
                actual = workspace.review(user, clinic)
                for key in ['decisions', 'outcome_validation', 'pending', 'audits']:
                    self.assertEqual(result[key], actual[key])
            finally:
                workspace.close()
        self.assertEqual(result['source_imports'], request['source_imports'])
        self.assertEqual(len(result['source_provenance']), len(request['financial_records']))
        self.assertTrue(all(len(p['payload_sha256']) == 64 for p in result['source_provenance']))
        self.assertFalse(result['externally_verified'])
        self.assertFalse(result['verified_market_value'])
        self.assertLessEqual(len(result['engine_version']), 120)
        self.assertEqual(result, review_clinic_records(request))

    def test_pending_cases_and_incomplete_outcomes(self):
        request = self.request()
        for r in request['financial_records']:
            if r['kind'] == 'outcomes':
                r['payload']['collections_complete'] = False
        result = review_clinic_records(request)
        self.assertIsNone(result['outcome_validation'])
        self.assertTrue(all(p['reason'] == 'collections_incomplete' for p in result['pending']))
        request['financial_records'] = [r for r in request['financial_records'] if r['kind'] == 'cases']
        request['source_imports'] = ['source-cases']
        result = review_clinic_records(request)
        self.assertEqual(result['decisions'], [])
        self.assertTrue(all(p['reason'] == 'quotes_required' for p in result['pending']))

    def test_cross_file_and_duplicate_rejection_is_atomic(self):
        for change in ['missing_case', 'ndc', 'outcome_date', 'missing_quote', 'duplicate']:
            request = self.request()
            quote = next(r for r in request['financial_records'] if r['kind'] == 'quotes')
            outcome = next(r for r in request['financial_records'] if r['kind'] == 'outcomes')
            if change == 'missing_case': quote['payload']['case_id'] = 'OTHER'
            if change == 'ndc': quote['payload']['ndc'] = '11111111111'
            if change == 'outcome_date': outcome['payload']['outcome_date'] = '2000-01-01'
            if change == 'missing_quote': outcome['payload']['observed_quote_id'] = 'MISSING'
            if change == 'duplicate': request['financial_records'].append(copy.deepcopy(quote))
            with self.subTest(change=change), self.assertRaises(ValueError):
                review_clinic_records(request)

    def test_strict_envelope_fields_floats_and_sources(self):
        for change in ['extra', 'record_extra', 'payload_extra', 'float', 'bool', 'sources', 'duplicate_source']:
            request = self.request()
            if change == 'extra': request['externally_verified'] = True
            if change == 'record_extra': request['financial_records'][0]['result'] = {}
            if change == 'payload_extra': request['financial_records'][0]['payload']['quotes'] = []
            if change == 'float': request['financial_records'][0]['payload']['capital_limit'] = 1.5
            if change == 'bool': request['financial_records'][0]['payload']['capital_limit'] = True
            if change == 'sources': request['source_imports'].append('uncommitted')
            if change == 'duplicate_source': request['source_imports'].append(request['source_imports'][0])
            with self.subTest(change=change), self.assertRaises(ValueError):
                review_clinic_records(request)

    def test_recompute_audits_reject_verification_and_duplicates(self):
        records = []
        for kind, name in [('underpayments', 'underpayment_review.json'), ('rebates', 'rebate_tracker.json'), ('invoice', 'variance_demo.json')]:
            payload = json.loads(Path('fixtures', name).read_text())
            if kind == 'underpayments':
                payload['lines'] = payload['lines'][:1]
            checked = validate_import(kind, json.dumps(payload))
            self.assertEqual(checked['status'], 'validated', (kind, checked['diagnostics']))
            records.append(dict(kind=kind, payload=payload, import_id=kind))
        request = dict(financial_records=records, source_imports=[r['import_id'] for r in records])
        original = copy.deepcopy(request)
        result = review_clinic_records(request)
        self.assertEqual(request, original)
        self.assertEqual(len(result['audits']), 3)
        for audit in result['audits']:
            record = next(r for r in records if r['kind'] == audit['kind'])
            self.assertEqual(audit['result'], validate_import(audit['kind'], json.dumps(record['payload']))['result'])
            self.assertFalse(audit['externally_verified'])
        request['financial_records'].append(copy.deepcopy(records[0]))
        with self.assertRaises(ValueError): review_clinic_records(request)
        request = copy.deepcopy(original)
        request['financial_records'][0]['payload']['externally_verified'] = True
        with self.assertRaises(ValueError): review_clinic_records(request)

    def test_empty_review_and_limits(self):
        result = review_clinic_records(dict(financial_records=[], source_imports=[]))
        self.assertEqual(result['decisions'], [])
        request = self.request()
        request['financial_records'][0]['payload']['case_id'] = 'x' * (1024*1024)
        with self.assertRaises(ValueError): review_clinic_records(request)


    def test_manual_decision_and_future_outcome_quote_gate(self):
        request = self.request(outcomes=False)
        for record in request['financial_records']:
            if record['kind'] == 'cases':
                record['payload']['capital_limit'] = '0'
        result = review_clinic_records(request)
        self.assertTrue(all(row['decision'] == 'manual_review' for row in result['decisions']))
        request = self.request()
        for record in request['financial_records']:
            if record['kind'] == 'quotes':
                record['payload'].update(quoted_date='2026-10-06', valid_through='2026-12-31', available_date='2026-10-08')
        with self.assertRaises(ValueError):
            review_clinic_records(request)

    def test_unknown_nested_audit_field_and_row_limit(self):
        payload = json.loads(Path('fixtures/rebate_tracker.json').read_text())
        payload['programs'][0]['externally_verified'] = True
        request = dict(financial_records=[dict(kind='rebates', payload=payload, import_id='rebate')], source_imports=['rebate'])
        with self.assertRaises(ValueError):
            review_clinic_records(request)
        with self.assertRaises(ValueError):
            review_clinic_records(dict(financial_records=[{}]*5001, source_imports=[]))
