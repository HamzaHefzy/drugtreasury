"""Shared recovery engines, stateless boundaries and safe audit deliverables."""
import copy
import hashlib
from html import escape
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

from drugtreasury.audit_report import assemble_audit, render_audit
from drugtreasury.demo import build_demo, create_demo_server
from drugtreasury.rebate_tracker import evaluate_rebates
from drugtreasury.service import execute
from drugtreasury.underpayments import review_underpayments

ROOT = Path(__file__).resolve().parents[1]


def workflows():
    specifications = [('underpayment-review', 'underpayment_review.json', review_underpayments),
                      ('rebate-review', 'rebate_tracker.json', evaluate_rebates),
                      ('audit-packet', 'audit_packet.json', assemble_audit)]
    return [(name, json.loads((ROOT / 'fixtures' / fixture).read_text()), operation)
            for name, fixture, operation in specifications]


class RecoveryPortalTests(unittest.TestCase):
    def test_static_demo_preserves_exact_recovery_sources_assets_and_synthetic_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            build_demo(target)
            sources = json.loads((target / 'engine.json').read_text())
            manifest = json.loads((target / 'engine-manifest.json').read_text())
            for name in ('underpayments.py', 'rebate_tracker.py'):
                original = (ROOT / 'drugtreasury' / name).read_text()
                self.assertEqual(sources[name], original)
                self.assertEqual(manifest['source_sha256'][name], hashlib.sha256(original.encode()).hexdigest())
            for name in ('recovery.js', 'recovery.css'):
                self.assertEqual((target / name).read_bytes(), (ROOT / 'web' / name).read_bytes())
            bootstrap = json.loads((target / 'bootstrap.json').read_text())
            for key, operation in [('underpayment', review_underpayments), ('rebate', evaluate_rebates)]:
                request, report = bootstrap[key + '_request'], bootstrap[key + '_report']
                self.assertEqual(request['evidence_type'], 'synthetic')
                self.assertEqual(report, operation(request))
                self.assertEqual(report['evidence_type'], 'synthetic')
            self.assertFalse(bootstrap['underpayment_report']['market_validation'])

    def test_live_demo_recovery_routes_match_python_and_serve_assets(self):
        server = create_demo_server(0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = 'http://127.0.0.1:' + str(server.server_address[1])
        try:
            for name, request, operation in workflows()[:2]:
                with self.subTest(route=name):
                    message = Request(base + '/api/' + name, json.dumps(request).encode(),
                                      {'Content-Type': 'application/json'})
                    with urlopen(message, timeout=10) as response:
                        self.assertEqual(json.load(response), operation(request))
            for name in ('recovery.js', 'recovery.css'):
                with urlopen(base + '/' + name, timeout=10) as response:
                    self.assertEqual(response.read(), (ROOT / 'web' / name).read_bytes())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=10)
