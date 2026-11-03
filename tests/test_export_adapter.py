import copy
import hashlib
import json
import unittest
from drugtreasury.demo import demo_context
from drugtreasury.export_adapter import preview_export


class ExportAdapterTests(unittest.TestCase):
    def request(self):
        case = demo_context()['cases'][0]['case']
        return {'cases': [case], 'csv': 'Vendor SKU;Offer;Price;Date;Expiry;Arrival;Quantity\n00069023801;C;44;10/04/2026;10/10/2026;10/08/2026;20\n',
                'mapping': {'delimiter': ';', 'columns': {'Vendor SKU': 'ndc', 'Offer': 'quote_id', 'Price': 'landed_cost_per_package', 'Date': 'quoted_date', 'Expiry': 'valid_through', 'Arrival': 'available_date', 'Quantity': 'available_packages'},
                            'constants': {'case_id': case['case_id'], 'supplier': 'EXAMPLE'},
                            'date_formats': {k: '%m/%d/%Y' for k in ['quoted_date', 'valid_through', 'available_date']}}}

    def test_explicit_noncanonical_headers_constants_dates_and_provenance(self):
        req = self.request(); before = copy.deepcopy(req)
        r = preview_export(req)
        self.assertTrue(r['can_import'], r)
        self.assertIn('2026-10-04', r['normalized_csv'])
        self.assertEqual(r['source_sha256'], hashlib.sha256(req['csv'].encode()).hexdigest())
        self.assertEqual(r['source_rows'], [{'source_row': 1, 'source_line_start': 2, 'source_line_end': 2}])
        self.assertEqual(r['original_headers'][0], 'Vendor SKU')
        self.assertEqual(len(r['mapping_sha256']), 64)
        self.assertEqual(req, before)
        json.dumps(r, allow_nan=False)

    def test_malformed_or_blank_records_never_silently_drop(self):
        for extra in ['bad;row\n', '\n', '"unterminated\n']:
            req = self.request(); req['csv'] += extra
            r = preview_export(req)
            self.assertFalse(r['can_import']); self.assertNotIn('normalized_csv', r)
            self.assertTrue(r['diagnostics'])

    def test_mixed_valid_invalid_atomic_failure(self):
        req = self.request(); req['csv'] += '00069023801;D;not-money;10/04/2026;10/10/2026;10/08/2026;20\n'
        before = copy.deepcopy(req['cases'])
        r = preview_export(req)
        self.assertFalse(r['can_import']); self.assertNotIn('normalized_csv', r)
        self.assertEqual(r['source_row_count'], 2); self.assertEqual(req['cases'], before)

    def test_missing_ambiguous_or_unmapped_columns_block(self):
        for change in ['missing', 'ambiguous', 'unmapped', 'duplicate']:
            req = self.request()
            if change == 'missing': del req['mapping']['constants']['supplier']
            if change == 'ambiguous': req['mapping']['constants']['ndc'] = '00069023801'
            if change == 'unmapped': del req['mapping']['columns']['Price']
            if change == 'duplicate': req['csv'] = req['csv'].replace('Vendor SKU;', 'Offer;', 1)
            self.assertFalse(preview_export(req)['can_import'], change)

    def test_no_date_or_price_guessing(self):
        for change in ['date', 'price', 'ndc']:
            req = self.request()
            if change == 'date': req['mapping']['date_formats'] = {}
            if change == 'price': req['csv'] = req['csv'].replace(';44;', ';$44;')
            if change == 'ndc': req['csv'] = req['csv'].replace('00069023801', '69023801')
            self.assertFalse(preview_export(req)['can_import'], change)

    def test_hash_changes_and_explicit_ignored_column(self):
        req = self.request(); first = preview_export(req)
        req['mapping']['constants']['supplier'] = 'OTHER'
        second = preview_export(req)
        self.assertNotEqual(first['mapping_sha256'], second['mapping_sha256'])
        self.assertEqual(first['source_sha256'], second['source_sha256'])
        req['csv'] = req['csv'].replace('Quantity\n', 'Quantity;Comment\n').replace(';20\n', ';20;memo\n')
        self.assertFalse(preview_export(req)['can_import'])
        req['mapping']['ignored_columns'] = ['Comment']
        self.assertTrue(preview_export(req)['can_import'])
