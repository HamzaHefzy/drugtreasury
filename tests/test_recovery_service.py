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


class RecoveryServiceTests(unittest.TestCase):
    def test_stateless_service_cli_and_paired_audit_artifacts_share_calculations(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory)
            database = target / 'must-not-exist.sqlite3'
            for name, request, operation in workflows():
                with self.subTest(workflow=name):
                    expected = operation(request)
                    endpoint = '/v1/' + name
                    self.assertEqual(execute(database, endpoint, {'request': request}), expected)
                    for invalid in (request, {'case': request}, {'request': request, 'extra': True}, []):
                        with self.assertRaises(ValueError):
                            execute(database, endpoint, invalid)
                    input_path = target / (name + '-input.json')
                    input_path.write_text(json.dumps(request))
                    command = [sys.executable, '-m', 'drugtreasury', '--db', str(database), name, str(input_path)]
                    if name == 'audit-packet':
                        command.append(str(target / 'packet.html'))
                    completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True, timeout=20)
                    output = json.loads(completed.stdout)
                    if name == 'audit-packet':
                        self.assertEqual(Path(output['html']).read_text(), render_audit(expected))
                        self.assertEqual(json.loads(Path(output['json']).read_text()), expected)
                        self.assertEqual(output['input_sha256'], expected['input_sha256'])
                    else:
                        self.assertEqual(output, expected)
                    self.assertFalse(database.exists(), 'A stateless review opened a private ledger')

    def test_audit_escapes_labels_keeps_lifecycle_views_separate_and_rejects_mixed_evidence(self):
        request = workflows()[2][1]
        attack = '<img src=x onerror="alert(1)"> & <script>bad()</script>'
        request['prepared_for'] = attack
        report = assemble_audit(request)
        html = render_audit(report)
        self.assertIn(escape(attack, quote=True), html)
        self.assertNotIn(attack, html)
        self.assertNotIn('<script>bad()</script>', html)
        self.assertEqual(report['underpayment_report'], review_underpayments(request['underpayments']))
        self.assertEqual(report['rebate_report'], evaluate_rebates(request['rebates']))
        self.assertEqual(report['verified_recovery'], '0.00')
        self.assertFalse(report['market_validated'])
        for forbidden in ('combined_recovery', 'combined_recovery_total', 'total_recovery', 'total_savings'):
            self.assertNotIn(forbidden, report)
        self.assertTrue(any('no combined recovery total' in text for text in report['boundaries']))
        totals = report['rebate_report']['totals']
        self.assertEqual(totals['documented_issued_amount'], '70.00')
        self.assertEqual(totals['entered_received_amount'], '70.00')
        self.assertIn('Lifecycle amounts overlap and must not be added.', html)
        for child in ('underpayments', 'rebates'):
            mixed = copy.deepcopy(request)
            mixed[child]['evidence_type'] = 'clinic_entered'
            with self.subTest(child=child), self.assertRaises(ValueError):
                assemble_audit(mixed)
        mixed = copy.deepcopy(request)
        mixed['invoice_checks'][0]['evidence_type'] = 'clinic_entered'
        with self.assertRaises(ValueError):
            assemble_audit(mixed)

