import copy
import json
import unittest
from pathlib import Path

from drugtreasury.clinic_imports import validate_import
from drugtreasury.clinic_readiness import assess_readiness

FIXTURES = Path(__file__).parents[1] / 'fixtures'


class ReadinessTests(unittest.TestCase):
    def records(self):
        return {kind: validate_import(kind, (FIXTURES / ('pilot_' + kind + '.csv')).read_text())['rows']
                for kind in ('cases', 'quotes', 'outcomes')}

    def test_counts_and_previews_cannot_establish_eligibility(self):
        report = assess_readiness({'record_counts': {'cases': 999, 'invoice': 1},
                                   'imports': [{'status': 'validated'}], 'reviews': [{}]})
        self.assertTrue(all(g['status'] == 'blocked' for g in report['gates'].values()))
        self.assertTrue(any('previews' in w for w in report['operational_warnings']))

    def test_valid_linked_records_and_missing_workstreams(self):
        records = self.records()
        before = copy.deepcopy(records)
        report = assess_readiness({}, records)
        self.assertEqual(records, before)
        self.assertEqual(report['gates']['purchasing']['supported_units'], 3)
        self.assertEqual(report['gates']['outcome_validation']['supported_units'], 3)
        self.assertEqual(report['gates']['invoice']['status'], 'blocked')
        self.assertFalse(report['verified_market_value'])

    def test_incomplete_outcomes_and_missing_quotes(self):
        records = self.records()
        records['quotes'] = []
        records['outcomes'][0]['collections_complete'] = False
        report = assess_readiness({}, records)
        self.assertEqual(report['gates']['purchasing']['status'], 'blocked')
        self.assertEqual(report['gates']['outcome_validation']['status'], 'blocked')
        self.assertEqual(report['gates']['outcome_validation']['blocked_units'], 3)

    def test_json_engines_distinguish_manual_review_from_supported_lines(self):
        request = json.loads((FIXTURES / 'underpayment_review.json').read_text())
        report = assess_readiness({}, {'underpayments': [request], 'invoice': [{}], 'rebates': [{}]})
        self.assertGreater(report['gates']['underpayments']['supported_units'], 0)
        self.assertEqual(report['gates']['invoice']['status'], 'blocked')
        self.assertEqual(report['gates']['rebates']['status'], 'blocked')
        request['lines'] = [{'claim_id': 'missing-evidence', 'line_id': 'one'}]
        manual = assess_readiness({}, {'underpayments': [request]})
        self.assertEqual(manual['gates']['underpayments']['status'], 'blocked')
        self.assertGreater(manual['gates']['underpayments']['blocked_units'], 0)
        request['lines'] = []
        report = assess_readiness({}, {'underpayments': [request]})
        self.assertEqual(report['gates']['underpayments']['status'], 'blocked')
