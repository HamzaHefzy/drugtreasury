"""Exercise portal rendering against actual model responses without a browser server."""
import csv
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from drugtreasury.algorithm import evaluate
from drugtreasury.underpayments import review_underpayments
from drugtreasury.rebate_tracker import evaluate_rebates
from drugtreasury.invoice_variance import check_invoice

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('node'), 'Node is required for portal rendering')
class ClinicPortalTests(unittest.TestCase):
    def test_real_model_outputs_render_with_pending_and_no_invented_values(self):
        def fixture(name):
            return json.loads((ROOT / 'fixtures' / name).read_text())
        with (ROOT / 'fixtures/pilot_cases.csv').open() as stream:
            case = next(csv.DictReader(stream))
        with (ROOT / 'fixtures/pilot_quotes.csv').open() as stream:
            case['quotes'] = [{k: v for k, v in row.items() if k != 'case_id'}
                              for row in csv.DictReader(stream) if row['case_id'] == case['case_id']]
        decision = evaluate(case)
        underpayments = review_underpayments(fixture('underpayment_review.json'))
        rebates = evaluate_rebates(fixture('rebate_tracker.json'))
        invoice = check_invoice(fixture('variance_demo.json'))
        review = {'review_id': 'review1', 'created_at': '2026-11-04', 'result': {
            'decisions': [decision], 'pending': [{'case_id': '<unsafe>', 'reason': 'quotes_required'},
                                               {'case_id': 'P2', 'reason': 'collections_incomplete'}],
            'audits': [{'kind': kind, 'import_id': kind, 'result': result} for kind, result in
                       [('underpayments', underpayments), ('rebates', rebates), ('invoice', invoice),
                        ('underpayments', {})]], 'source_imports': ['underpayments', 'rebates', 'invoice']}}
        script = r'''
const fs=require('fs'),vm=require('vm');const review=JSON.parse(fs.readFileSync(0,'utf8'));
const elements={};function element(key){return elements[key]||(elements[key]={innerHTML:'',value:key==='#kind'?'cases':'',querySelector:element,querySelectorAll:()=>[],addEventListener:()=>{}})}
global.document={querySelector:element};global.fetch=async url=>({ok:true,json:async()=>url.endsWith('/session')?{user:{email:'owner@example.test'},clinics:[{clinic_id:'c1',name:'Clinic'}],csrf_token:'token'}:{clinic:{clinic_id:'c1',name:'Clinic'},imports:[],reviews:[review]}});
vm.runInThisContext(fs.readFileSync('web/clinic.js','utf8'));setImmediate(()=>process.stdout.write(elements['#review-list'].innerHTML));
'''
        rendered = subprocess.run(['node', '-e', script], cwd=ROOT, input=json.dumps(review),
                                  text=True, capture_output=True, check=True).stdout
        for value in [underpayments['potential_underpayment'], rebates['totals']['potential_earned_amount'],
                      invoice['potential_overcharge'], invoice['remaining_potential_overcharge']]:
            self.assertIn('$' + value, rendered)
        self.assertIn('Eligible quote' if decision['decision'] == 'eligible_quote' else 'Manual review', rendered)
        self.assertIn('Import supplier quotes', rendered)
        self.assertIn('Complete collection evidence', rendered)
        self.assertIn('&lt;unsafe&gt;', rendered)
        self.assertNotIn('<unsafe>', rendered)
        self.assertIn('Unavailable lines require manual review', rendered)
