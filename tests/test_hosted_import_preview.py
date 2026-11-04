import json
from pathlib import Path
import unittest
from drugtreasury.clinic_imports import preview_clinic_import

F = Path(__file__).resolve().parents[1] / 'fixtures'

class HostedImportPreviewTests(unittest.TestCase):
    def test_outcome_booleans_match_hosted_contract_preserving_validated_rows(self):
        result = preview_clinic_import({'kind':'outcomes','content':(F/'pilot_outcomes.csv').read_text()})
        self.assertEqual(result['status'],'validated')
        rows = json.loads(result['canonical_content'])
        self.assertTrue(all(isinstance(row['collections_complete'],bool) for row in rows))
        self.assertEqual(rows,result['rows'])

    def test_json_audit_is_object_not_array_and_duplicates_are_blocked(self):
        content = (F/'variance_demo.json').read_text()
        result = preview_clinic_import({'kind':'invoice','content':content})
        self.assertEqual(json.loads(result['canonical_content']),json.loads(content))
        blocked = preview_clinic_import({'kind':'invoice','content':'{"x":1,"x":2}'})
        self.assertEqual(blocked['status'],'blocked')
        self.assertIsNone(blocked['canonical_content'])

    def test_invalid_csv_emits_no_canonical_content(self):
        result = preview_clinic_import({'kind':'cases','content':'patient_name,cost\nExample,3\n'})
        self.assertEqual(result['status'],'blocked')
        self.assertIsNone(result['canonical_content'])
        with self.assertRaises(ValueError):
            preview_clinic_import({'kind':'cases','content':'','extra':True})
