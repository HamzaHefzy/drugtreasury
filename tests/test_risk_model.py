import csv
import unittest
from pathlib import Path
from drugtreasury.risk_model import features,samples,fit,score,retrospective
class RiskModelTests(unittest.TestCase):
    def history(self):
        with (Path(__file__).resolve().parents[1]/'data/public/cms_history.csv').open() as f:return list(csv.DictReader(f))
    def test_features_are_scale_invariant_and_flat_is_finite(self):
        self.assertEqual(features(['10']*9),[0.0]*8)
        self.assertEqual(features(['1','2','4','8','4']),features(['10','20','40','80','40']))
        with self.assertRaises(ValueError):features(['1']*3)
    def test_future_target_label_never_enters_current_classifier(self):
        h=self.history();a=retrospective(h)
        for r in h:
            if r['quarter']=='2026-10-01':r['payment_limit']='999'
        b=retrospective(h)
        for x,y in zip(a['rows'],b['rows']):
            self.assertEqual(x['warning'],y['warning']);self.assertEqual(x['score'],y['score']);self.assertLess(x['trained_through'],x['quarter'])
    def test_specificity_improvement_does_not_hide_new_misses(self):
        r=retrospective(self.history());self.assertEqual((r['true_positives'],r['false_positives'],r['false_negatives']),(17,32,5))
        self.assertFalse(r['operational_approval']);self.assertFalse(r['independent_validation'])
    def test_duplicates_gaps_units_and_insufficient_training(self):
        h=self.history()
        with self.assertRaises(ValueError):samples(h+[h[0]])
        with self.assertRaises(ValueError):fit(samples(h)[:5])
        before=len(samples(h));h[6]['dosage']='different';self.assertLess(len(samples(h)),before)
