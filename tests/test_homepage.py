import tempfile
import unittest
from pathlib import Path
from drugtreasury.demo import build_demo

class HomepageTests(unittest.TestCase):
    def test_home_and_clinic_entry_ship_without_private_clinic_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);build_demo(root)
            self.assertIn('DrugTreasury',(root/'home.html').read_text())
            self.assertIn('/login',(root/'home.html').read_text())
            for page in ('product','for-practices','how-it-works','security','contact'):
                self.assertTrue((root/f'{page}.html').is_file())
                self.assertIn(f'/{page}.html',(root/'home.html').read_text())
            self.assertIn('/login',(root/'portal-entry.html').read_text())
            self.assertIn('/demo.html#invoice',(root/'portal-entry.html').read_text())
            self.assertTrue((root/'clinic-workspace-guide.md').is_file())
            self.assertFalse((root/'clinic.js').exists())
            self.assertFalse(list(root.rglob('*.sqlite3')))
