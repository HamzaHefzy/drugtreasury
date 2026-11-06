"""Exercise the actual executable boundary, including lazy optional imports."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest import TestCase


class CLIDispatchTests(TestCase):
    def test_operations_command_runs_the_same_capacity_constraints(self):
        root=Path(__file__).resolve().parents[1]
        completed=subprocess.run([sys.executable,'-m','drugtreasury','clinic-operations-plan',
            'fixtures/clinic_operations.json'],cwd=root,capture_output=True,text=True,check=True)
        result=json.loads(completed.stdout)
        self.assertEqual(sorted(a['start_slot'] for a in result['assignments']),[0,2])
        self.assertTrue(result['review_only']);self.assertFalse(result['operational_approval'])

    def test_financial_evaluate_and_optional_research_commands_coexist(self):
        root = Path(__file__).resolve().parents[1]
        completed = subprocess.run([sys.executable, '-m', 'drugtreasury', 'evaluate',
            'fixtures/market_case.json'], cwd=root, capture_output=True, text=True, check=True)
        financial = json.loads(completed.stdout)
        self.assertEqual(financial['recommended_quote_id'], 'B')
        self.assertEqual(financial['purchase_price_limit']['max_landed_cost_per_package'], '850.00')
        request = json.loads((root/'fixtures/supplier_forecast.json').read_text())
        request['method'] = 'probabilistic_tournament'
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'request.json';path.write_text(json.dumps(request))
            completed = subprocess.run([sys.executable, '-m', 'drugtreasury',
                'supplier-probabilistic-research', str(path)], cwd=root,
                capture_output=True, text=True, check=True)
        research = json.loads(completed.stdout)
        self.assertIsNone(research['prediction'])
        self.assertFalse(research['market_validated'])
