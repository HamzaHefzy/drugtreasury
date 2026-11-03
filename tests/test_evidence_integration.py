"""Evidence workflows stay stateless and share identical engines across entry points."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

from drugtreasury.demo import build_demo, create_demo_server, demo_context
from drugtreasury.export_adapter import preview_export
from drugtreasury.invoice_variance import check_invoice
from drugtreasury.pilot_value import score_pilot
from drugtreasury.service import execute

ROOT = Path(__file__).resolve().parents[1]


def requests():
    context = demo_context()
    case = context['cases'][0]['case']
    export = {
        'cases': [case],
        'csv': 'SKU;Offer;Price;Quoted;Expires;Arrives;Count\n00069023801;C;44;2026-10-04;2026-10-10;2026-10-08;20\n',
        'mapping': {'delimiter': ';',
                    'columns': {'SKU': 'ndc', 'Offer': 'quote_id', 'Price': 'landed_cost_per_package',
                                'Quoted': 'quoted_date', 'Expires': 'valid_through',
                                'Arrives': 'available_date', 'Count': 'available_packages'},
                    'constants': {'case_id': case['case_id'], 'supplier': 'SYNTHETIC'},
                    'date_formats': {}, 'ignored_columns': []}}
    return [('export-preview', export, preview_export),
            ('invoice-check', context['variance_request'], check_invoice),
            ('pilot-value', context['value_request'], score_pilot)]


class EvidenceIntegrationTests(unittest.TestCase):
    def test_service_wrapper_and_cli_share_engine_without_creating_ledger(self):
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / 'must-not-exist.sqlite3'
            for name, payload, operation in requests():
                with self.subTest(operation=name):
                    expected = operation(payload)
                    self.assertEqual(execute(db, '/v1/' + name, {'request': payload}), expected)
                    for invalid in (payload, {'request': payload, 'extra': True}, {'case': payload}, []):
                        with self.assertRaises(ValueError):
                            execute(db, '/v1/' + name, invalid)
                    input_path = Path(directory) / (name + '.json')
                    input_path.write_text(json.dumps(payload))
                    completed = subprocess.run([sys.executable, '-m', 'drugtreasury', '--db', str(db), name, str(input_path)],
                                               cwd=ROOT, check=True, text=True, capture_output=True, timeout=15)
                    self.assertEqual(json.loads(completed.stdout), expected)
                    self.assertFalse(db.exists(), 'Stateless evidence workflow created a private ledger')
            self.assertTrue(preview_export(requests()[0][1])['can_import'])

    def test_static_build_preserves_source_hashes_fonts_and_evidence_labels(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            build_demo(target)
            sources = json.loads((target / 'engine.json').read_text())
            manifest = json.loads((target / 'engine-manifest.json').read_text())
            for name in ('intake.py', 'export_adapter.py', 'invoice_variance.py', 'pilot_value.py'):
                original = (ROOT / 'drugtreasury' / name).read_text()
                self.assertEqual(sources[name], original)
                self.assertEqual(manifest['source_sha256'][name], hashlib.sha256(original.encode()).hexdigest())
            for font in (ROOT / 'web' / 'fonts').iterdir():
                if font.is_file():
                    self.assertEqual((target / 'fonts' / font.name).read_bytes(), font.read_bytes())
            for name in ('intake.js', 'invoice.js', 'value.js'):
                self.assertEqual((target / name).read_bytes(), (ROOT / 'web' / name).read_bytes())
            context = json.loads((target / 'bootstrap.json').read_text())
            self.assertEqual(context['variance_report'], check_invoice(context['variance_request']))
            self.assertEqual(context['variance_report']['evidence_type'], 'synthetic')
            self.assertEqual(context['variance_report']['source_verification'], 'caller_supplied_unverified')
            self.assertEqual(context['value_report'], score_pilot(context['value_request']))
            self.assertIs(context['value_report']['synthetic'], True)
            self.assertIs(context['value_report']['market_validation'], False)
            self.assertEqual(context['value_report']['decision'], 'needs_evidence')

    def test_live_demo_new_routes_match_direct_calculations(self):
        server = create_demo_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = 'http://127.0.0.1:' + str(server.server_address[1])
        try:
            for name, payload, operation in requests():
                with self.subTest(operation=name):
                    request = Request(base + '/api/' + name, json.dumps(payload).encode(),
                                      {'Content-Type': 'application/json'})
                    with urlopen(request, timeout=10) as response:
                        self.assertEqual(response.status, 200)
                        self.assertEqual(json.load(response), operation(payload))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=10)


if __name__ == '__main__':
    unittest.main()
