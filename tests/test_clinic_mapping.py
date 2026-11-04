import csv
import io
import unittest
from pathlib import Path

from drugtreasury.clinic_mapping import preview_clinic_csv, suggest_columns
from drugtreasury.intake import CASE_FIELDS, QUOTE_FIELDS


class MappingTests(unittest.TestCase):
    def request(self, kind='quotes'):
        path = 'fixtures/pilot_quotes.csv' if kind == 'quotes' else 'fixtures/pilot_cases.csv'
        fields = QUOTE_FIELDS if kind == 'quotes' else CASE_FIELDS
        return {'kind': kind, 'csv': Path(path).read_text(),
                'mapping': {'columns': {f: f for f in fields}}}

    def test_identity_and_hashes(self):
        request = self.request()
        result = preview_clinic_csv(request)
        self.assertTrue(result['can_import'], result['diagnostics'])
        self.assertEqual(len(result['source_sha256']), 64)
        self.assertEqual(len(result['mapping_sha256']), 64)
        self.assertEqual(len(result['normalized_sha256']), 64)
        self.assertEqual(result, preview_clinic_csv(request))

    def test_bom_tsv_and_quoted_multiline_ignored_column(self):
        request = self.request()
        records = list(csv.reader(io.StringIO(request['csv'])))
        target = io.StringIO(newline='')
        writer = csv.writer(target, delimiter='\t')
        writer.writerow(records[0] + ['notes'])
        for row in records[1:]:
            writer.writerow(row + ['a\nb'])
        request['csv'] = '\ufeff' + target.getvalue()
        request['mapping'].update(delimiter='\t', ignored_columns=['notes'])
        result = preview_clinic_csv(request)
        self.assertTrue(result['can_import'], result['diagnostics'])
        self.assertEqual(result['lineage'][0]['source_row'], 3)

    def test_bad_headers_mapping_and_strict_fields(self):
        for mutate in (
            lambda r: r.update(extra=True),
            lambda r: r.update(csv=r['csv'].replace('case_id,quote_id', 'case_id,case_id', 1)),
            lambda r: r['mapping']['columns'].update(quote_id='case_id'),
            lambda r: r['mapping'].update(constants={'case_id': 'x'}),
            lambda r: r['mapping'].update(ignored_columns=['supplier']),
            lambda r: r['mapping']['columns'].pop('supplier'),
        ):
            request = self.request()
            mutate(request)
            result = preview_clinic_csv(request)
            self.assertFalse(result['can_import'])
            self.assertEqual(result['rows'], [])
            self.assertIsNone(result['normalized_csv'])

    def test_explicit_date_format_and_atomic_failure(self):
        request = self.request()
        rows = list(csv.reader(io.StringIO(request['csv'])))
        index = rows[0].index('quoted_date')
        rows[1][index] = '01/02/2026'
        def save():
            target = io.StringIO()
            csv.writer(target).writerows(rows)
            request['csv'] = target.getvalue()
        save()
        result = preview_clinic_csv(request)
        self.assertFalse(result['can_import'])
        request['mapping']['date_formats'] = {'quoted_date': '%m/%d/%Y'}
        result = preview_clinic_csv(request)
        # Other ISO rows cannot silently switch format within one column.
        self.assertFalse(result['can_import'])
        for row in rows[1:]:
            row[index] = '01/02/2026'
        save()
        result = preview_clinic_csv(request)
        self.assertTrue(result['can_import'], result['diagnostics'])
        self.assertEqual(result['rows'][0]['quoted_date'], '2026-01-02')
        request['mapping']['date_formats']['quoted_date'] = '%d/%m/%Y'
        self.assertEqual(preview_clinic_csv(request)['rows'][0]['quoted_date'], '2026-02-01')

    def test_duplicate_identity_and_private_values_not_in_diagnostics(self):
        request = self.request()
        lines = request['csv'].splitlines()
        request['csv'] += '\n' + lines[1] + '\n'
        result = preview_clinic_csv(request)
        self.assertFalse(result['can_import'])
        self.assertEqual(result['rows'], [])
        request = self.request()
        request['csv'] = request['csv'].replace('00000111122', 'PRIVATE-INVALID')
        result = preview_clinic_csv(request)
        self.assertFalse(result['can_import'])
        self.assertNotIn('PRIVATE-INVALID', str(result['diagnostics']))

    def test_cross_field_validation(self):
        request = self.request('cases')
        rows = list(csv.reader(io.StringIO(request['csv'])))
        rows[1][rows[0].index('billable_units')] = '999999'
        target = io.StringIO()
        csv.writer(target).writerows(rows)
        request['csv'] = target.getvalue()
        result = preview_clinic_csv(request)
        self.assertFalse(result['can_import'])
        self.assertEqual(result['rows'], [])
        self.assertEqual(result['diagnostics'][0]['row'], 2)

    def test_suggestions_are_unambiguous_and_units_not_inferred(self):
        self.assertEqual(suggest_columns('quotes', ['NDC', 'NDC11']), [])
        result = suggest_columns('quotes', ['Case ID', 'SupplierPrice', 'Quantity', 'Vendor'])
        self.assertEqual({r['canonical'] for r in result}, {'case_id', 'supplier'})
        self.assertTrue(all(r['requires_confirmation'] for r in result))

    def test_constants_outcomes_and_invalid_unicode(self):
        fields = ['case_id', 'observed_quote_id', 'outcome_date', 'collections_complete',
                  'actual_consumed_cost', 'actual_collected_revenue', 'cms_payment_limit']
        request = {'kind': 'outcomes', 'csv': 'ID\nC1\n', 'mapping': {
            'columns': {'ID': 'case_id'}, 'constants': dict(zip(fields[1:],
                ['Q1', '2026-10-01', 'true', '10', '20', '30']))}}
        result = preview_clinic_csv(request)
        self.assertTrue(result['can_import'], result['diagnostics'])
        self.assertIs(result['rows'][0]['collections_complete'], True)
        request['mapping']['constants']['observed_quote_id'] = '\ud800'
        result = preview_clinic_csv(request)
        self.assertFalse(result['can_import'])
        self.assertNotIn('ud800', str(result['diagnostics']))

    def test_limits(self):
        request = self.request()
        request['csv'] = 'x' * (1024 * 1024 + 1)
        self.assertFalse(preview_clinic_csv(request)['can_import'])
        request = self.request()
        lines = request['csv'].splitlines()
        request['csv'] = lines[0] + '\n' + (lines[1] + '\n') * 5001
        result = preview_clinic_csv(request)
        self.assertFalse(result['can_import'])
        self.assertIn('5000', str(result['diagnostics']))


if __name__ == '__main__':
    unittest.main()
