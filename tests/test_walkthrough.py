import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WalkthroughTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with TemporaryDirectory() as directory:
            result = subprocess.run(
                [sys.executable, "-B", "-m", "drugtreasury", "walkthrough", "--json"],
                cwd=directory,
                env={**os.environ, "PYTHONPATH": str(ROOT)},
                capture_output=True,
                text=True,
                check=True,
            )
            cls.created_files = list(Path(directory).iterdir())
        cls.report = json.loads(result.stdout)

    def test_checks_the_price_ceiling_to_the_cent(self):
        purchase = self.report["purchase_review"]
        self.assertEqual(purchase["ceiling"], "45.44")
        self.assertEqual(purchase["modeled_purchase_cash_difference"], "670.00")
        self.assertEqual(purchase["verified_realized_savings"], "0.00")
        scenarios = purchase["price_scenarios"]
        self.assertEqual([r["price_per_package"] for r in scenarios], ["45.00", "45.44", "45.45"])
        self.assertEqual([r["eligible"] for r in scenarios], [True, True, False])
        self.assertEqual(scenarios[1]["downside_economic_contribution"], "0.00")
        self.assertEqual(scenarios[2]["downside_economic_contribution"], "-0.11")
        self.assertIn("downside_below_minimum", scenarios[2]["reasons"])

    def test_distinguishes_later_receipts_from_available_cash(self):
        deferred, immediate, blocked = self.report["funding_scenarios"]
        self.assertEqual((deferred["quote_ids"], deferred["purchase_cash"]), (["deferred"], "110.00"))
        self.assertEqual((immediate["quote_ids"], immediate["purchase_cash"]), (["cheap-immediate"], "100.00"))
        self.assertEqual(blocked["quote_ids"], [])
        self.assertNotEqual(blocked["status"], "optimal")

    def test_preserves_the_credit_and_cash_evidence_boundaries(self):
        invoice = self.report["invoice_review"]
        self.assertEqual(invoice["signed_invoice_minus_expected"], "55.00")
        self.assertEqual(invoice["documented_issued_credit"], "20.00")
        self.assertEqual(invoice["remaining_potential_overcharge"], "35.00")
        self.assertEqual(invoice["source_verification"], "caller_supplied_unverified")
        ledger = self.report["ledger_check"]
        self.assertTrue(ledger["renamed_remittance_deduplicated"])
        self.assertEqual(ledger["payer_cash_contribution"], "-100.00")
        self.assertEqual(ledger["journal_balance_cents"], 0)

    def test_uses_fictional_inputs_and_leaves_no_files_in_the_working_directory(self):
        self.assertEqual(self.report["evidence_type"], "synthetic")
        self.assertEqual(self.created_files, [])
