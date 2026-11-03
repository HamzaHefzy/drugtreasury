import tempfile
import unittest
from pathlib import Path
from drugtreasury.showcase import showcase
F=Path(__file__).resolve().parents[1]/'fixtures'
class ShowcaseTests(unittest.TestCase):
    def test_replayable_showcase_and_balanced_journal(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=showcase(tmp,F)
            self.assertEqual(result['plan_status'],'optimal')
            self.assertEqual(result['journal_balance_cents'],0)
            self.assertTrue(result['renamed_remittance_deduplicated'])
            self.assertEqual(showcase(tmp,F),result)
