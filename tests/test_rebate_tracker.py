import copy
from decimal import Inexact, localcontext
import hashlib
import json
from pathlib import Path
import unittest
from drugtreasury.rebate_tracker import evaluate_rebates

FIXTURE = Path(__file__).resolve().parents[1] / 'fixtures/rebate_tracker.json'


class RebateTrackerTests(unittest.TestCase):
    def setUp(self):
        self.request = json.loads(FIXTURE.read_text())

    def codes(self, result, index=0):
        return {a['code'] for a in result['programs'][index]['actions']}

    def test_fixture_three_states_and_no_lifecycle_sum(self):
        before=copy.deepcopy(self.request)
        result=evaluate_rebates(self.request)
        self.assertEqual([p['administrative_state'] for p in result['programs']], ['earned_unclaimed','claimed_documented','received_entered'])
        self.assertEqual(result['totals'], {'potential_earned_amount':'295.00','programs_withheld':0,'documented_claimed_amount':'195.00','documented_issued_amount':'70.00','entered_received_amount':'70.00'})
        self.assertIn('claim_deadline_approaching',self.codes(result))
        self.assertIn('credit_overdue',self.codes(result,1))
        self.assertIn('issued_claim_discrepancy',self.codes(result,2))
        self.assertEqual(self.request,before)
        json.dumps(result,allow_nan=False)

    def test_source_hash_canonical_and_sensitive_to_terms(self):
        result=evaluate_rebates(self.request)
        encoded=json.dumps(self.request,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
        self.assertEqual(result['input_sha256'],hashlib.sha256(encoded).hexdigest())
        self.request['programs'][0]['deadline']='2026-11-11'
        self.assertNotEqual(evaluate_rebates(self.request)['input_sha256'],result['input_sha256'])

    def test_uncertain_eligibility_or_commitments_never_quantified(self):
        for field,value in [('eligibility_confirmed',None),('eligibility_confirmed',False),('aggregate_commitment','market_share'),('aggregate_commitment','portfolio_volume'),('terms_complete',False),('contract_source',''),('eligibility_source',''),('deadline_source','')]:
            request=copy.deepcopy(self.request);request['programs'][0][field]=value
            with self.subTest(field=field,value=value):
                result=evaluate_rebates(request)
                self.assertIsNone(result['programs'][0]['potential_earned_amount'])
                self.assertEqual(result['totals']['programs_withheld'],1)

    def test_one_missing_purchase_proof_blocks_entire_program(self):
        for field,value in [('eligible',None),('eligible',False),('net_of_returns',False),('payment_source',''),('eligibility_source',''),('source_reference','')]:
            request=copy.deepcopy(self.request)
            row=copy.deepcopy(request['programs'][0]['purchases'][0]);row['purchase_id']='other';row['source_reference']='other-line';row[field]=value
            request['programs'][0]['purchases'].append(row)
            with self.subTest(field=field):
                result=evaluate_rebates(request)
                self.assertIsNone(result['programs'][0]['potential_earned_amount'])
                self.assertIsNone(result['programs'][0]['qualifying_paid_packages'])

    def test_exact_context_mismatch_blocks(self):
        for field,value in [('site','different'),('supplier','different'),('contract_id','different'),('ndc','00069023802'),('units_per_package','11'),('package_unit','syringe')]:
            request=copy.deepcopy(self.request);request['programs'][0]['purchases'][0][field]=value
            with self.subTest(field=field):
                result=evaluate_rebates(request)
                self.assertIn('purchase_context_mismatch',self.codes(result))
                self.assertIsNone(result['programs'][0]['potential_earned_amount'])

    def test_minimum_tiers_and_spend_method(self):
        self.request['programs'][0]['purchases'][0]['paid_packages']='9'
        self.assertEqual(evaluate_rebates(self.request)['programs'][0]['potential_earned_amount'],'0.00')
        self.request['programs'][0]['purchases'][0]['paid_packages']='20'
        self.request['programs'][0]['tiers'][0].update(method='spend_rate',rate='0.05')
        self.assertEqual(evaluate_rebates(self.request)['programs'][0]['potential_earned_amount'],'50.00')
        self.request['programs'][0]['tiers'].append({'min_packages':'15','max_packages':'30','method':'per_package','rate':'1.00'})
        self.assertIn('ambiguous_tiers',self.codes(evaluate_rebates(self.request)))
        self.assertIsNone(evaluate_rebates(self.request)['programs'][0]['potential_earned_amount'])

    def test_unmapped_tier_and_excessive_rebate_withheld(self):
        self.request['programs'][0]['tiers'][0]['max_packages']='19'
        self.assertIn('no_exact_tier',self.codes(evaluate_rebates(self.request)))
        self.request['programs'][0]['tiers'][0].update(max_packages='100',rate='100.00')
        result=evaluate_rebates(self.request)
        self.assertIn('rebate_exceeds_spend',self.codes(result))
        self.assertIsNone(result['programs'][0]['potential_earned_amount'])

    def test_duplicate_purchase_ids_and_source_aliases_block_all_occurrences(self):
        for field in ('purchase_id','source_reference'):
            request=copy.deepcopy(self.request)
            request['programs'][1]['purchases'][0][field]=request['programs'][0]['purchases'][0][field]
            with self.subTest(field=field):
                result=evaluate_rebates(request)
                for index in (0,1):
                    self.assertIn('duplicate_purchase',self.codes(result,index))
                    self.assertIsNone(result['programs'][index]['potential_earned_amount'])

    def test_duplicate_claim_credit_receipt_aliases_never_count_twice(self):
        for category,identity in [('claim','claim_id'),('credits','credit_id'),('receipts','receipt_id')]:
            for alias in (False,True):
                request=copy.deepcopy(self.request);program=request['programs'][2]
                if category=='claim':
                    row=copy.deepcopy(program['claim'])
                    if alias:row[identity]='alias'
                    request['programs'][1]['claim']=row
                else:
                    row=copy.deepcopy(program[category][0])
                    if alias:row[identity]='alias'
                    program[category].append(row)
                with self.subTest(category=category,alias=alias):
                    result=evaluate_rebates(request)
                    self.assertIn('duplicate_'+category.rstrip('s'),self.codes(result,2))
                    if category=='credits':self.assertEqual(result['programs'][2]['documented_issued_amount'],'0.00')
                    if category=='receipts':self.assertEqual(result['programs'][2]['entered_received_amount'],'0.00')

    def test_as_of_and_contract_dates_gate_qualification(self):
        for field,value in [('period_end','2026-12-31'),('eligibility_through','2026-08-31'),('deadline','2026-09-01')]:
            request=copy.deepcopy(self.request);request['programs'][0][field]=value
            with self.subTest(field=field):self.assertIsNone(evaluate_rebates(request)['programs'][0]['potential_earned_amount'])
        for field,value in [('purchased_on','2026-06-30'),('paid_on','2026-11-05'),('paid_on','2026-08-01')]:
            request=copy.deepcopy(self.request);request['programs'][0]['purchases'][0][field]=value
            with self.subTest(field=field):self.assertIn('purchase_date_mismatch',self.codes(evaluate_rebates(request)))

    def test_deadline_on_date_and_late_filing_are_explicit(self):
        self.request['as_of_date']='2026-11-10'
        self.assertIn('claim_deadline_approaching',self.codes(evaluate_rebates(self.request)))
        self.request['as_of_date']='2026-11-11'
        self.assertIn('claim_deadline_overdue',self.codes(evaluate_rebates(self.request)))
        self.request['programs'][1]['claim']['submitted_on']='2026-10-16'
        self.assertIn('claim_submitted_late',self.codes(evaluate_rebates(self.request),1))

    def test_expired_unclaimed_and_late_claim_cannot_remain_earned(self):
        self.request['as_of_date']='2026-11-11'
        result=evaluate_rebates(self.request)
        row=result['programs'][0]
        self.assertEqual(row['administrative_state'],'expired_unclaimed')
        self.assertEqual(row['qualification'],'contingent')
        self.assertIsNone(row['potential_earned_amount'])
        self.assertFalse(row['evidence_complete'])
        # A late claim can still have real documentary credit/receipt amounts,
        # but those cannot establish contract entitlement in this bounded MVP.
        self.request['programs'][2]['deadline']='2026-10-09'
        result=evaluate_rebates(self.request)
        row=result['programs'][2]
        self.assertIn('claim_submitted_late',self.codes(result,2))
        self.assertIsNone(row['potential_earned_amount'])
        self.assertEqual(row['documented_issued_amount'],'70.00')
        self.assertEqual(row['entered_received_amount'],'70.00')

    def test_future_or_unmatched_lifecycle_evidence_excluded(self):
        for category,field,value in [('claim','submitted_on','2026-11-05'),('credits','issued_on','2026-11-05'),('credits','claim_id','unknown'),('credits','source_reference',''),('receipts','credit_id','unknown'),('receipts','received_on','2026-10-01')]:
            request=copy.deepcopy(self.request)
            row=request['programs'][2][category] if category=='claim' else request['programs'][2][category][0]
            row[field]=value
            with self.subTest(category=category,field=field):
                r=evaluate_rebates(request)['programs'][2]
                if category=='claim':self.assertIsNone(r['documented_claimed_amount'])
                elif category=='credits':self.assertEqual(r['documented_issued_amount'],'0.00')
                else:self.assertEqual(r['entered_received_amount'],'0.00')

    def test_receipt_over_credit_is_a_discrepancy_not_bank_proof(self):
        self.request['programs'][2]['receipts'][0]['amount']='90.00'
        result=evaluate_rebates(self.request)
        self.assertIn('receipt_exceeds_credit',self.codes(result,2))
        self.assertTrue(any('not bank proof' in b for b in result['boundaries']))

    def test_strict_schema_and_malformed_money_dates(self):
        for value in (1,1.0,True,'-1','NaN','1e2','1000000000000','1.001'):
            request=copy.deepcopy(self.request);request['programs'][0]['purchases'][0]['eligible_spend']=value
            with self.subTest(value=value),self.assertRaises(ValueError):evaluate_rebates(request)
        for change in ('extra','missing','date','ndc','boolean','currency'):
            request=copy.deepcopy(self.request)
            if change=='extra':request['unknown']=True
            if change=='missing':del request['programs'][0]['deadline_source']
            if change=='date':request['as_of_date']='20261104'
            if change=='ndc':request['programs'][0]['ndc']='0069-0238-01'
            if change=='boolean':request['programs'][0]['terms_complete']='true'
            if change=='currency':request['programs'][0]['currency']='EUR'
            with self.subTest(change=change),self.assertRaises(ValueError):evaluate_rebates(request)

    def test_private_decimal_context_and_half_up_rounding(self):
        p=self.request['programs'][0]
        p['tiers'][0].update(method='spend_rate',rate='0.000001')
        p['purchases'][0]['eligible_spend']='999999999999.99'
        expected=evaluate_rebates(self.request)
        with localcontext() as ctx:
            ctx.prec=2;ctx.traps[Inexact]=True
            self.assertEqual(evaluate_rebates(self.request),expected)
        self.assertEqual(expected['programs'][0]['potential_earned_amount'],'1000000.00')
        p['tiers'][0]['rate']='0.005';p['purchases'][0]['eligible_spend']='1.00'
        self.assertEqual(evaluate_rebates(self.request)['programs'][0]['potential_earned_amount'],'0.01')


if __name__=='__main__':
    unittest.main()
