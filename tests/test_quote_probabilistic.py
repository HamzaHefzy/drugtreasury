import copy
from datetime import date, datetime, timedelta, timezone
import importlib.util
import json
import math
from pathlib import Path
from unittest import TestCase, mock, skipUnless

from drugtreasury import quote_probabilistic as qp


def request(n=280):
    fixture = json.loads((Path(__file__).resolve().parents[1]/'fixtures/supplier_forecast.json').read_text())
    start = date(2025, 1, 1)
    rows = []
    for i in range(n):
        row = copy.deepcopy(fixture['observations'][0]); day = start+timedelta(days=i)
        row.update(observation_id=f'synthetic-{i}', observed_on=day.isoformat(),
            available_at=day.isoformat()+'T10:00:00Z', data_type='synthetic',
            landed_price_per_package=f'{100*math.exp(.08*math.sin(i*.45)):.2f}',
            source_reference='SYNTHETIC probabilistic test')
        rows.append(row)
    decision = start+timedelta(days=n-1)
    return dict(context=fixture['context'], observations=rows, packages='1',
        decision_at=decision.isoformat()+'T11:00:00Z',
        target_date=(decision+timedelta(days=7)).isoformat(), method='probabilistic_tournament')


class ProbabilisticTests(TestCase):
    def test_small_history_abstains_without_model_or_dependency(self):
        with mock.patch.object(qp.Distribution, 'fit', side_effect=AssertionError('no fitting')):
            self.assertEqual(qp.evaluate(request(15))['status'], 'insufficient_comparable_history')

    def test_split_purges_all_three_boundaries_and_keeps_days_whole(self):
        start = datetime(2025, 1, 1, tzinfo=timezone.utc)
        data = [dict(origin=start+timedelta(days=i), label_at=start+timedelta(days=i+10)) for i in range(200)]
        blocks = qp.split(data)
        for first, second in zip(blocks, blocks[1:]):
            self.assertLess(max(r['label_at'] for r in first), min(r['origin'] for r in second))
            self.assertTrue({r['origin'].date() for r in first}.isdisjoint(r['origin'].date() for r in second))

    def test_cqr_rank_crossing_and_tail_score(self):
        self.assertEqual(qp._finite_triples([(3, 1, 2)]), [(1., 2., 3.)])
        with self.assertRaises(ValueError):qp._finite_triples([(0, float('nan'), 1)])
        rows = [dict(y=i) for i in range(20)]
        self.assertEqual(qp.radius(rows, [(0, 0, 0)]*20), 18)
        self.assertEqual(qp.interval_score(5, 4, 6), 2)
        self.assertEqual(qp.interval_score(8, 4, 6), 42)
        bins=qp._binary_metrics([0]*6,[0.,.2,.4,.6,.8,1.])['reliability_bins']
        self.assertEqual(sum(b['count'] for b in bins),6)
        self.assertLess(qp._binary_metrics([1, 0], [.9, .1])['brier'],
                        qp._binary_metrics([1, 0], [.1, .9])['brier'])

    def test_provenance_and_no_synthetic_real_or_cross_clinic_pooling(self):
        for key, value in [('site_id', 'elsewhere'), ('data_type', 'real')]:
            q=request();q['observations'][0][key]=value
            with self.assertRaises(ValueError):qp.evaluate(q)

    def test_exact_context_cannot_inherit_other_suppliers_history(self):
        q=request();q['context']['supplier_id']='unseen'
        self.assertEqual(qp.evaluate(q)['status'], 'insufficient_history')

    def test_irregular_drift_uses_elapsed_days_not_quote_count(self):
        q=request(12); rows=qp.observations(q['observations'])
        for i, row in enumerate(rows):
            row['observed_on']=(date(2025, 1, 1)+timedelta(days=2*i)).isoformat()
            row['landed_price_per_package']=str(100*math.exp(.02*i))
        f=qp.features(rows, qp.stamp('2025-01-24T10:00:00Z'), 7)
        self.assertAlmostEqual(f[5], .01)

    @skipUnless(importlib.util.find_spec('sklearn'), 'optional scikit-learn')
    def test_actual_candidates_fit_probabilities_and_holdout_isolation(self):
        q=request();before=qp.evaluate(q)
        self.assertEqual(before['status'], 'shadow_research')
        self.assertEqual(len(before['leaderboard']), 9)
        self.assertFalse(before['market_validated']);self.assertFalse(before['operational_approval'])
        ids=[set(v['outcome_ids']) for v in before['split_audit'].values()]
        for i, first in enumerate(ids):
            for second in ids[i+1:]:self.assertFalse(first & second)
        first_test=before['evaluation_rows'][0]
        target_id=first_test['outcome_id']
        next(r for r in q['observations'] if r['observation_id']==target_id)['landed_price_per_package']='150.00'
        after=qp.evaluate(q)
        self.assertEqual(before['selected_model'], after['selected_model'])
        self.assertEqual([(r['model'], r['selection_score'], r['correction_log_return']) for r in before['leaderboard']],
                         [(r['model'], r['selection_score'], r['correction_log_return']) for r in after['leaderboard']])
        for field in ('prediction','range_low','range_high'):
            self.assertEqual(first_test[field], after['evaluation_rows'][0][field])
        self.assertNotEqual(first_test['actual'], after['evaluation_rows'][0]['actual'])
        self.assertEqual(before['decline_risk']['status'], 'shadow_probability')
        self.assertTrue(0 <= before['decline_risk']['probability'] <= 1)
        self.assertFalse(before['decline_risk']['automatic_warning'])
        q['observations'][-1]['landed_price_per_package']='50.00'
        shifted=qp.evaluate(q)
        self.assertEqual(shifted['status'],'out_of_training_support')
        self.assertIsNone(shifted['prediction']);self.assertIsNone(shifted['range_low'])
        self.assertIsNone(shifted['decline_risk']['probability'])

    def test_future_unavailable_rows_do_not_change_any_output(self):
        q=request(15); before=qp.evaluate(q)
        future=copy.deepcopy(q['observations'][-1]);future.update(observation_id='future',
            observed_on=q['target_date'],available_at=q['target_date']+'T10:00:00Z',landed_price_per_package='999')
        q['observations'].append(future)
        self.assertEqual(before,qp.evaluate(q))

    def test_sparse_events_return_no_probability_not_false_certainty(self):
        rows=[dict(y=0.,features=[0.]*8) for _ in range(30)]
        # The guard remains a standard-library-only calculation.
        self.assertEqual(qp._risk(rows,rows,rows,rows,rows[0])['status'],'insufficient_decline_events')

    def test_guard_falls_back_on_known_shift_and_never_uses_late_outcomes(self):
        start=datetime(2025,1,1,tzinfo=timezone.utc)
        def row(i, value=0., observed_after=1):
            return dict(features=[0.]*8, baseline=100., y=value, origin=start+timedelta(days=i),
                label_at=start+timedelta(days=i+observed_after),outcome_id=str(i))
        train=[row(i) for i in range(60)]
        calibration=[row(i) for i in range(70,90)]
        test=[row(100,observed_after=10),row(101,observed_after=10)]
        current=row(120);current['features'][0]=1.
        class Constant:
            def predict(self,x):return [(.01,.01,.01)]*len(x)
        before=qp.guarded_policy(train,calibration,test,current,start+timedelta(days=120),Constant())
        test[0]['y']=math.log(.5)
        after=qp.guarded_policy(train,calibration,test,current,start+timedelta(days=120),Constant())
        self.assertEqual(before['evaluation_rows'][1]['range_low'],after['evaluation_rows'][1]['range_low'])
        self.assertEqual(before['evaluation_rows'][1]['range_high'],after['evaluation_rows'][1]['range_high'])
        self.assertTrue(after['current_fallback_to_last_quote'])
        self.assertEqual(after['current_interval'][1],100.)
        self.assertNotIn('100',before['current_calibration_outcome_ids'][:20])

    def test_paired_diagnostic_is_reproducible_not_a_market_gate(self):
        rows=[dict(baseline=100.,y=math.log(1.01)) for _ in range(30)]
        policies=[dict(absolute_error=.1) for _ in rows]
        a=qp.paired_block_diagnostic(rows,policies,7)
        self.assertEqual(a,qp.paired_block_diagnostic(rows,policies,7))
        self.assertAlmostEqual(a['mean_advantage_usd'],.9)
        self.assertEqual(a['block_length_observations'],7)
