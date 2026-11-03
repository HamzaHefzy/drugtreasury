import copy
import json
import tempfile
import unittest
from datetime import date,timedelta
from pathlib import Path
from drugtreasury.calibration import profile,evaluate_calibrated,backtest_calibrated,load_episodes
from drugtreasury.core import Ledger
from drugtreasury.service import execute

F=Path(__file__).resolve().parents[1]/'fixtures'

class CollectionCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.episodes=json.loads((F/'collection_episodes.json').read_text())
        self.case=json.loads((F/'calibrated_case.json').read_text())
        self.records=json.loads((F/'collection_validation.json').read_text())
        self.ledger=Ledger()
        for kind in ['prices','mappings']:self.ledger.import_csv(F/(kind+'.csv'),kind,'2026-10-01','2026-12-31','SYNTHETIC')
    def tearDown(self):self.ledger.close()
    def train(self,episodes=None,**config):
        return profile(self.episodes if episodes is None else episodes,'SYNTHETIC-PAYER','J9999','SYNTHETIC UNIT','2026-10-05',**config)
    def test_profile_uses_only_prior_finalized_same_group_episodes(self):
        p=self.train()
        self.assertEqual(p['status'],'sufficient_history');self.assertEqual(p['training_cases'],30)
        self.assertEqual(p['excluded']['not_finalized_before_decision'],3)
        self.assertEqual(p['assumptions']['downside_nearest_rank'],3)
        self.assertLess(float(p['assumptions']['downside_cms_fraction']),float(p['assumptions']['base_cms_fraction']))
        self.assertEqual(p['last_finalized_on'],'2026-09-17')
    def test_future_and_same_day_outcomes_cannot_change_predictions(self):
        before=evaluate_calibrated(self.ledger,self.case,self.episodes)
        self.episodes[-1]['payer_cash']='999999'
        same_day={**self.episodes[0],'episode_id':'SYNTHETIC-SAME-DAY','finalized_on':'2026-10-05','available_on':'2026-10-05','payer_cash':'0'}
        self.episodes.append(same_day)
        after=evaluate_calibrated(self.ledger,self.case,self.episodes)
        self.assertEqual(before['quotes'],after['quotes'])
        self.assertEqual(before['calibration_evidence']['calibration']['training_sha256'],after['calibration_evidence']['calibration']['training_sha256'])
    def test_late_captured_snapshot_is_not_backdated_into_training(self):
        original=self.train()
        self.episodes[0]['available_on']='2026-10-06'
        changed=self.train()
        self.assertEqual(changed['training_cases'],29)
        self.assertEqual(changed['excluded']['not_available_before_decision'],1)
        self.assertNotEqual(original['training_sha256'],changed['training_sha256'])
    def test_as_of_date_counts_unavailable_outcomes(self):
        result=backtest_calibrated(self.ledger,self.records,self.episodes,'2026-10-31')
        self.assertEqual(result['scored_cases'],0);self.assertEqual(len(result['abstentions']),3)
        self.assertTrue(all(r['reason']=='outcome_not_available_as_of' for r in result['abstentions']))
    def test_reordering_records_does_not_change_profile(self):
        self.assertEqual(self.train(),self.train(list(reversed(self.episodes))))
    def test_incomplete_cash_is_excluded_not_treated_as_zero(self):
        self.episodes[0].update(collections_complete=False,finalized_on=None,payer_cash=None,patient_cash=None)
        p=self.train();self.assertEqual(p['training_cases'],29);self.assertEqual(p['excluded']['incomplete'],1)
    def test_exact_unit_and_payer_group_no_silent_fallback(self):
        for key,value in [('payer_id','OTHER'),('billing_unit','DIFFERENT UNIT'),('hcpcs','J0129')]:
            rows=copy.deepcopy(self.episodes)
            for r in rows[:20]:r[key]=value
            p=self.train(rows);self.assertEqual(p['status'],'insufficient_history');self.assertIsNone(p['assumptions'])
    def test_minimum_cases_and_service_date_diversity(self):
        with self.assertRaises(ValueError):self.train(minimum_cases='5')
        rows=copy.deepcopy(self.episodes)
        for r in rows[:30]:r['service_date']='2026-07-01'
        self.assertEqual(self.train(rows)['status'],'insufficient_history')
        p=self.train(self.episodes[:19]);self.assertEqual(p['status'],'insufficient_history')
    def test_recent_collection_shift_blocks_old_average(self):
        for r in self.episodes[25:30]:r['payer_cash']='480.49'
        p=self.train();self.assertEqual(p['status'],'recent_shift_review');self.assertIsNone(p['assumptions'])
        result=evaluate_calibrated(self.ledger,self.case,self.episodes)
        self.assertEqual(result['decision'],'manual_review');self.assertIsNone(result['recommended_quote_id'])
    def test_service_window_excludes_old_claims_closed_later(self):
        old={**self.episodes[0],'episode_id':'SYNTHETIC-OLD','service_date':'2024-01-01','finalized_on':'2026-10-01','available_on':'2026-10-01','payer_cash':'99999'}
        before=self.train();self.episodes.append(old);after=self.train()
        self.assertEqual(before['assumptions'],after['assumptions']);self.assertEqual(after['excluded']['outside_service_window'],1)
    def test_known_benchmark_and_crosswalk_required(self):
        for field,value in [('price_published_date','2026-10-06'),('mapping_published_date','2026-10-06'),('units_per_package','999'),('hcpcs','J0129')]:
            c={**self.case,field:value}
            with self.assertRaises(ValueError):evaluate_calibrated(self.ledger,c,self.episodes)
    def test_empirical_rates_replace_case_supplied_guesses(self):
        a=evaluate_calibrated(self.ledger,self.case,self.episodes)
        c={**self.case,'net_collectible_per_unit':'999999','downside_net_collectible_per_unit':'999999'}
        b=evaluate_calibrated(self.ledger,c,self.episodes)
        self.assertEqual(a['quotes'],b['quotes'])
        self.assertEqual(a['quotes'][0]['base_collectible'],'960.98')
    def test_mixed_synthetic_and_practice_training_rejected(self):
        self.episodes[0]['data_type']='practice_deidentified'
        with self.assertRaises(ValueError):self.train()
    def test_synthetic_training_cannot_silently_score_practice_case(self):
        self.case['data_type']='practice_deidentified'
        with self.assertRaises(ValueError):evaluate_calibrated(self.ledger,self.case,self.episodes)
    def test_duplicate_bad_dates_private_fields_and_ambiguous_flags_rejected(self):
        bads=[self.episodes+[self.episodes[0]],
              [{**self.episodes[0],'patient_name':'not allowed'}],
              [{**self.episodes[0],'collections_complete':'true'}],
              [{**self.episodes[0],'finalized_on':'2025-01-01'}],
              [{**self.episodes[0],'payer_cash':1.2}]]
        for rows in bads:
            with self.assertRaises(ValueError):self.train(rows)
    def test_forward_replay_preserves_predictions_when_holdout_changes(self):
        before=backtest_calibrated(self.ledger,self.records,self.episodes,'2026-11-02')
        self.assertEqual(before['scored_cases'],3);self.assertEqual(before['abstentions'],[])
        self.assertFalse(before['counterfactual_savings_claim'])
        self.episodes[-1]['payer_cash']='0'
        after=backtest_calibrated(self.ledger,self.records,self.episodes,'2026-11-02')
        self.assertEqual(before['rows'][-1]['predicted_contribution'],after['rows'][-1]['predicted_contribution'])
        self.assertNotEqual(before['rows'][-1]['actual_contribution'],after['rows'][-1]['actual_contribution'])
    def test_forward_replay_counts_abstentions(self):
        result=backtest_calibrated(self.ledger,self.records,self.episodes[15:],'2026-11-02')
        self.assertEqual(result['scored_cases'],0);self.assertEqual(len(result['abstentions']),3)
        self.assertIsNone(result['margin_mae'])
    def test_holdout_identity_future_baseline_and_duplicate_outcome_rejected(self):
        bads=[]
        for field,value in [('baseline_known_on','2026-10-06'),('baseline_source_reference','')]:
            records=copy.deepcopy(self.records);records[0][field]=value;bads.append(records)
        records=copy.deepcopy(self.records);records[1]['episode_id']=records[0]['episode_id'];bads.append(records)
        records=copy.deepcopy(self.records);records[0]['case']['billable_units']='9';bads.append(records)
        records=copy.deepcopy(self.records);records[0]['case']['quotes'][0]['quoted_date']='2026-10-06';bads.append(records)
        for records in bads:
            with self.assertRaises(ValueError):backtest_calibrated(self.ledger,records,self.episodes,'2026-11-02')
    def test_api_dispatch_and_csv_template(self):
        payload={'episodes':self.episodes,'payer_id':'SYNTHETIC-PAYER','hcpcs':'J9999','billing_unit':'SYNTHETIC UNIT','decision_date':'2026-10-05'}
        self.assertEqual(execute(':memory:','/v1/collection-profile',payload)['training_cases'],30)
        self.assertEqual(load_episodes(F.parent/'data/intake/collection_episodes.csv'),[])
        payload['configuration']={'not_supported':'value'}
        with self.assertRaises(ValueError):execute(':memory:','/v1/collection-profile',payload)

if __name__=='__main__':unittest.main()
