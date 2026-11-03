import csv
import unittest
from decimal import Decimal
from pathlib import Path
from drugtreasury.tournament import predict,compare_models,MODELS
class TournamentTests(unittest.TestCase):
    def test_flat_series_all_models_agree(self):
        for model in MODELS:self.assertEqual(predict(model,['10']*12),10)
    def test_linear_and_robust_trend_on_exact_line(self):
        self.assertEqual(predict('linear_level_4',[str(i) for i in range(1,9)]),9)
        self.assertEqual(predict('theil_sen_damped_4',[str(i) for i in range(1,9)]),Decimal('8.5'))
    def test_model_selection_does_not_use_evaluation_outcomes(self):
        path=Path(__file__).resolve().parents[1]/'data/public/cms_history.csv'
        with path.open() as f:rows=list(csv.DictReader(f))
        before=compare_models(rows)
        for row in rows:
            if row['quarter']>='2025-01-01':row['payment_limit']=str(Decimal(row['payment_limit'])*3)
        after=compare_models(rows)
        self.assertEqual(before['selected_model'],after['selected_model'])
        self.assertEqual({r['model']:r['selection_2024'] for r in before['leaderboard']},{r['model']:r['selection_2024'] for r in after['leaderboard']})
    def test_unknown_model_and_insufficient_history_fail(self):
        with self.assertRaises(ValueError):predict('unrecognized',['1']*8)
        with self.assertRaises(ValueError):predict('no_change',['1']*7)
