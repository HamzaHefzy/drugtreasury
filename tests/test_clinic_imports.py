import csv
import hashlib
import io
import json
from pathlib import Path
import unittest

from drugtreasury.clinic_imports import validate_import
from drugtreasury.intake import CASE_FIELDS, QUOTE_FIELDS, OUTCOME_FIELDS


def upload(fields, rows):
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(fields)
    writer.writerows(rows)
    return stream.getvalue()


class ClinicImportTests(unittest.TestCase):
    def test_cases_validate_with_deferred_quotes(self):
        values = ['C1', '2026-01-01', '2026-01-02', '12345678901', '1', '1', '1', '0', '0', '100', '90', '0', '1000']
        content = upload(CASE_FIELDS, [values])
        result = validate_import('cases', content)
        self.assertEqual(result['status'], 'validated')
        self.assertEqual(result['source_sha256'], hashlib.sha256(content.encode()).hexdigest())
        values[10] = '101'
        self.assertEqual(validate_import('cases', upload(CASE_FIELDS, [values]))['status'], 'blocked')

    def test_quotes_atomic_and_no_sensitive_values_in_diagnostics(self):
        valid = ['C1', 'Q1', 'Supplier', '12345678901', '2026-01-01', '2026-01-02', '2026-01-01', '1', '100']
        bad = valid.copy()
        bad[1] = 'private patient name'
        result = validate_import('quotes', upload(QUOTE_FIELDS, [valid, bad]))
        self.assertEqual(result['status'], 'blocked')
        self.assertEqual(result['rows'], [])
        self.assertEqual(result['diagnostics'][0]['row'], 3)
        self.assertNotIn('private patient name', json.dumps(result['diagnostics']))

    def test_quotes_reject_bad_count_date_duplicate_and_decimal(self):
        valid = ['C1', 'Q1', 'Supplier', '12345678901', '2026-01-01', '2026-01-02', '2026-01-01', '1', '100']
        for index, value in [(7, '1.5'), (8, 'NaN'), (8, '-1'), (5, '2025-01-01'), (4, '20260101'), (3, '1234-5678-90')]:
            row = valid.copy()
            row[index] = value
            self.assertEqual(validate_import('quotes', upload(QUOTE_FIELDS, [row]))['status'], 'blocked')
        self.assertEqual(validate_import('quotes', upload(QUOTE_FIELDS, [valid, valid]))['status'], 'blocked')

    def test_fixture_quotes_are_unique_within_each_case(self):
        content = (Path(__file__).parents[1] / 'fixtures/pilot_quotes.csv').read_text()
        result = validate_import('quotes', content)
        self.assertEqual(result['status'], 'validated')
        self.assertEqual(result['row_count'], 6)

    def test_headers_rows_and_limits(self):
        for content in [upload(CASE_FIELDS + ['patient_name'], []), upload(CASE_FIELDS + [CASE_FIELDS[0]], []), upload(CASE_FIELDS, [['x']]), upload(CASE_FIELDS, [])]:
            self.assertEqual(validate_import('cases', content)['status'], 'blocked')
        for content in [None, b'hello', 'x' * (1024 * 1024 + 1)]:
            self.assertEqual(validate_import('cases', content)['status'], 'blocked')

    def test_outcome_boolean_and_values(self):
        row = ['C1', 'Q1', '2026-01-03', 'false', '10', '20', '30']
        result = validate_import('outcomes', upload(OUTCOME_FIELDS, [row]))
        self.assertEqual(result['status'], 'validated')
        self.assertIs(result['rows'][0]['collections_complete'], False)
        row[3] = 'yes'
        self.assertEqual(validate_import('outcomes', upload(OUTCOME_FIELDS, [row]))['status'], 'blocked')

    def test_rebate_and_invoice_nested_unknown_fields_rejected(self):
        for kind, filename, nested in [('rebates', 'rebate_tracker.json', 'programs'), ('invoice', 'variance_demo.json', 'selected')]:
            request = json.loads((Path(__file__).parents[1] / 'fixtures' / filename).read_text())
            self.assertEqual(validate_import(kind, json.dumps(request))['status'], 'validated')
            obj = request[nested][0] if nested == 'programs' else request[nested]
            obj['patient_name'] = 'sensitive'
            result = validate_import(kind, json.dumps(request))
            self.assertEqual(result['status'], 'blocked')
            self.assertNotIn('sensitive', json.dumps(result['diagnostics']))

    def test_json_strict_and_existing_fixture(self):
        fixture = json.loads((Path(__file__).parents[1] / 'fixtures/underpayment_review.json').read_text())
        fixture['lines'] = fixture['lines'][:1]
        result = validate_import('underpayments', json.dumps(fixture))
        self.assertEqual(result['status'], 'validated', result['diagnostics'])
        self.assertIn('result', result)
        fixture['patient_name'] = 'sensitive'
        self.assertEqual(validate_import('underpayments', json.dumps(fixture))['status'], 'blocked')
        for content in ['{"as_of":"x","as_of":"y"}', '{"amount":1.1}', '{"amount":NaN}']:
            result = validate_import('underpayments', content)
            self.assertEqual(result['status'], 'blocked')
            self.assertEqual(result['rows'], [])


if __name__ == '__main__':
    unittest.main()
