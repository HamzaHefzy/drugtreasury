"""Isolated, synthetic browser demonstration using the real Python engine."""
import csv
import hashlib
import json
import mimetypes
import shutil
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .underpayments import review_underpayments
from .rebate_tracker import evaluate_rebates
from .audit_report import assemble_audit,render_audit
from .export_adapter import preview_export
from .invoice_variance import check_invoice
from .pilot_value import score_pilot
from .supplier import forecast as supplier_forecast
from .procedure import estimate as procedure_estimate
from .algorithm import evaluate, VERSION
from .portfolio import plan_portfolio
from .core import Ledger
from .clinic_mapping import preview_clinic_csv
from .opportunities import review_batch
from .pilot import stock_position, reconcile_purchase, reconcile_payment, import_quotes, plan_purchase_batch

ROOT=Path(__file__).resolve().parent.parent
WEB=ROOT/'web'


def demo_context():
    reference=json.loads((ROOT/'data/public/demo_reference.json').read_text())
    with (ROOT/'data/public/cms_history.csv').open() as f:
        history=list(csv.DictReader(f))
    specs=[('DT-1042','Ruxience','rituximab-pvvr','Q5119','00069023801','100','80','45','Oct 15 · 09:00','Infusion suite A'),
           ('DT-1043','Orencia','abatacept','J0129','00003218713','75','1080','970','Oct 15 · 10:30','Infusion suite B'),
           ('DT-1044','Remicade','infliximab','J1745','57894003001','40','225','215','Oct 16 · 09:00','Infusion suite A'),
           ('DT-1045','Actemra','tocilizumab','J3262','50242013501','320','395','325','Oct 16 · 11:00','Infusion suite B'),
           ('DT-1046','Benlysta','belimumab','J0490','49401010101','72','585','550','Oct 19 · 09:30','Infusion suite A')]
    cases=[]
    for identity,name,generic,code,product,units,cost,alternative,slot,suite in specs:
        ref=reference['products'][product]
        case={'case_id':identity,'decision_date':'2026-10-05','service_date':'2026-10-'+('15' if identity in ['DT-1042','DT-1043'] else '16' if identity in ['DT-1044','DT-1045'] else '19'),
              'ndc':product,'billable_units':units,'consumed_units':units,'units_per_package':ref['units_per_package'],
              'available_inventory_units':'0','inventory_cost_per_unit':'0','minimum_contribution':'0','capital_limit':'15000',
              'net_collectible_per_unit':str(Decimal(ref['payment_limit'])*Decimal('.95')),
              'downside_net_collectible_per_unit':str(Decimal(ref['payment_limit'])*Decimal('.80')),
              'annual_cost_of_capital':'.08','base_capital_days':'45','downside_capital_days':'90',
              'quotes':[{'quote_id':q,'supplier':'Illustrative supplier '+q,'ndc':product,'quoted_date':'2026-10-04',
                  'valid_through':'2026-10-10','available_date':'2026-10-08','available_packages':'50',
                  'landed_cost_per_package':value} for q,value in [('A',cost),('B',alternative)]]}
        cases.append({'id':identity,'name':name,'generic':generic,'hcpcs':code,'slot':slot,'suite':suite,'case':case,
            'reference':ref,'report':evaluate(case),'history':[r for r in history if r['hcpcs']==code]})
    plan=json.loads((ROOT/'fixtures/portfolio.json').read_text())
    funded=json.loads((ROOT/'fixtures/funded_portfolio.json').read_text())
    temporary_ledger=Ledger()
    try:remittance=temporary_ledger.remittance((ROOT/'fixtures/remittance.835').read_text(),'DEMO')[0]
    finally:temporary_ledger.close()
    procedure_examples=[]
    for c in cases:
        sample=json.loads((ROOT/'fixtures/procedure.json').read_text())
        sample.update(procedure_id='EXAMPLE-'+c['id'],ndc=c['case']['ndc'],units_required=c['case']['consumed_units'],units_per_package=c['case']['units_per_package'])
        sample['pricing'].update(ndc=sample['ndc'],units_per_package=sample['units_per_package'],price_per_package=c['case']['quotes'][1]['landed_cost_per_package'])
        sample['collections'].update(base_drug_cash=str((Decimal(c['case']['billable_units'])*Decimal(c['case']['net_collectible_per_unit'])).quantize(Decimal('.01'))),downside_drug_cash=str((Decimal(c['case']['billable_units'])*Decimal(c['case']['downside_net_collectible_per_unit'])).quantize(Decimal('.01'))))
        procedure_examples.append({'name':c['name'],'id':c['id'],'request':sample,'report':procedure_estimate(sample)})
    return {'title':'DrugTreasury · MarginGuard','scenario_date':'2026-10-05','data_type':'Demonstration — synthetic practice data, real CMS benchmarks',
        'cases':cases,'public_history':history,'portfolio_request':plan,'portfolio_report':plan_portfolio(plan),
        'purchase_review':review_batch({'items':[{'case':c['case'],'baseline_quote_id':'A'} for c in cases]}),
        'funded_request':funded,'funded_report':plan_portfolio(funded),
        'decline_guard':json.loads((ROOT/'data/public/decline_guard.json').read_text()),
        'challenger':json.loads((ROOT/'data/public/risk_challenger.json').read_text()),
        'market':json.loads((ROOT/'data/market/report.json').read_text()),
        'procedure_examples':procedure_examples,
        'supplier_request':json.loads((ROOT/'fixtures/supplier_forecast.json').read_text()),
        'supplier_report':supplier_forecast(json.loads((ROOT/'fixtures/supplier_forecast.json').read_text())),
        'procedure_request':json.loads((ROOT/'fixtures/procedure.json').read_text()),
        'procedure_report':procedure_estimate(json.loads((ROOT/'fixtures/procedure.json').read_text())),
        'underpayment_request':json.loads((ROOT/'fixtures/underpayment_review.json').read_text()),
        'underpayment_report':review_underpayments(json.loads((ROOT/'fixtures/underpayment_review.json').read_text())),
        'rebate_request':json.loads((ROOT/'fixtures/rebate_tracker.json').read_text()),
        'rebate_report':evaluate_rebates(json.loads((ROOT/'fixtures/rebate_tracker.json').read_text())),
        'variance_request':json.loads((ROOT/'fixtures/variance_demo.json').read_text()),
        'variance_report':check_invoice(json.loads((ROOT/'fixtures/variance_demo.json').read_text())),
        'value_request':json.loads((ROOT/'fixtures/pilot_value_example.json').read_text()),
        'value_report':score_pilot(json.loads((ROOT/'fixtures/pilot_value_example.json').read_text())),
        'build_version':'0.5 · Evidence pilot · November 3, 2026',
        'research':json.loads((ROOT/'data/public/model_tournament.json').read_text()),
        'frequency':json.loads((ROOT/'data/public/price_change_frequency.json').read_text()),
        'reconciliation':json.loads((ROOT/'data/public/showcase/showcase.json').read_text())['invoice_to_cash'],
        'remittance_evidence':remittance,'remittance_sha256':hashlib.sha256((ROOT/'fixtures/remittance.835').read_bytes()).hexdigest(),
        'source_evidence':reference['sources'],'engine_version':VERSION+' / portfolio-exact-1.1'}


def build_demo(directory):
    target=Path(directory);target.mkdir(parents=True,exist_ok=True)
    for name in ['brand.css','index.html','app.css','desk.css','app.js','portal.js','economics.js','logo.svg','engine-worker.js','intake.js','intake.css','invoice.js','value.js','recovery.js','recovery.css']:
        shutil.copyfile(WEB/name,target/name)
    shutil.copyfile(WEB/'index.html',target/'demo.html')
    for name in ('home.html','home.css','entry.css','home-route.js','portal-entry.html','data-entry.html','product.html','for-practices.html','how-it-works.html','security.html','contact.html'):
        shutil.copyfile(WEB/name,target/name)
    shutil.copyfile(WEB/'home.html',target/'index.html')
    shutil.copyfile(ROOT/'CLINIC_WORKSPACES.md',target/'clinic-workspace-guide.md')
    shutil.copyfile(ROOT/'docs/CLINIC_DATA_ENTRY.md',target/'clinic-data-entry.md')
    shutil.copytree(WEB/'fonts',target/'fonts',dirs_exist_ok=True)
    for source,name in [('CLINIC_CHECKLIST.md','clinic-meeting-checklist.md'),('PROSPECTIVE_TEST.md','prospective-market-test.md'),('PORTAL.md','portal-guide.md'),('CLINIC_MEETING_BRIEF.md','clinic-meeting-data-request.md'),('SUPPLIER_PROCEDURE.md','supplier-procedure-guide.md'),('MODEL_RESEARCH.md','model-research.md'),('BUSINESS_ASSESSMENT.md','business-test.md'),('EXPORT_ADAPTER.md','export-adapter.md'),('INVOICE_VARIANCE.md','invoice-audit.md'),('PILOT_VALUE.md','pilot-value.md'),('UNDERPAYMENTS.md','underpayments-guide.md'),('REBATE_TRACKER.md','rebate-guide.md'),('docs/PAID_PILOT_OFFERS.md','pilot-offers.md'),('CLINIC_MVP_DATA.md','clinic-audit-data-request.md')]:shutil.copyfile(ROOT/source,target/name)
    audit=assemble_audit(json.loads((ROOT/'fixtures/audit_packet.json').read_text()))
    (target/'example-audit.html').write_text(render_audit(audit))
    (target/'example-audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    context=demo_context();context['runtime_mode']='browser'
    (target/'bootstrap.json').write_text(json.dumps(context,indent=2)+'\n')
    # These exact source files also execute in browser Python for the hosted demo.
    sources={name:(ROOT/'drugtreasury'/name).read_text() for name in ['__init__.py','arithmetic.py','algorithm.py','portfolio.py','funding.py','treasury.py','opportunities.py','pilot.py','supplier.py','procedure.py','intake.py','export_adapter.py','invoice_variance.py','pilot_value.py','underpayments.py','rebate_tracker.py','clinic_imports.py','clinic_mapping.py','clinic_review.py']}
    (target/'engine.json').write_text(json.dumps(sources)+'\n')
    hashes={name:hashlib.sha256(text.encode()).hexdigest() for name,text in sources.items()}
    (target/'engine-manifest.json').write_text(json.dumps({'source_sha256':hashes,'runtime':'Python Decimal, shared with backend'},indent=2)+'\n')
    return {'directory':str(target),'cases':5,'engine_sources':hashes}


def create_demo_server(port=8765):
    """Loopback-only, stateless public-data demo. Cannot open a private ledger."""
    context=demo_context();context['runtime_mode']='server'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def setup(self):
            super().setup();self.connection.settimeout(10)
        def respond(self,status,body,kind='application/json; charset=utf-8'):
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)))
            self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(body)
        def host_ok(self):return self.headers.get('Host') in [f'127.0.0.1:{self.server.server_address[1]}',f'localhost:{self.server.server_address[1]}']
        def do_GET(self):
            if not self.host_ok():return self.respond(403,b'{}')
            path=self.path.split('?')[0]
            if path=='/bootstrap.json':return self.respond(200,json.dumps(context).encode())
            documents={'/clinic-meeting-checklist.md':'CLINIC_CHECKLIST.md','/prospective-market-test.md':'PROSPECTIVE_TEST.md','/portal-guide.md':'PORTAL.md','/clinic-meeting-data-request.md':'CLINIC_MEETING_BRIEF.md','/supplier-procedure-guide.md':'SUPPLIER_PROCEDURE.md','/model-research.md':'MODEL_RESEARCH.md','/business-test.md':'BUSINESS_ASSESSMENT.md','/export-adapter.md':'EXPORT_ADAPTER.md','/invoice-audit.md':'INVOICE_VARIANCE.md','/pilot-value.md':'PILOT_VALUE.md','/underpayments-guide.md':'UNDERPAYMENTS.md','/rebate-guide.md':'REBATE_TRACKER.md','/pilot-offers.md':'docs/PAID_PILOT_OFFERS.md','/clinic-audit-data-request.md':'CLINIC_MVP_DATA.md','/clinic-workspace-guide.md':'CLINIC_WORKSPACES.md'}
            if path in documents:return self.respond(200,(ROOT/documents[path]).read_bytes(),'text/markdown; charset=utf-8')
            if path in ('/example-audit.html','/example-audit.json'):
                audit=assemble_audit(json.loads((ROOT/'fixtures/audit_packet.json').read_text()))
                return self.respond(200,(render_audit(audit) if path.endswith('.html') else json.dumps(audit,indent=2)).encode(),'text/html; charset=utf-8' if path.endswith('.html') else 'application/json; charset=utf-8')
            if path=='/api/health':return self.respond(200,b'{"engine":"python","data":"synthetic"}')
            name={'/product':'product.html','/product.html':'product.html','/for-practices':'for-practices.html','/for-practices.html':'for-practices.html','/how-it-works':'how-it-works.html','/how-it-works.html':'how-it-works.html','/security':'security.html','/security.html':'security.html','/contact':'contact.html','/contact.html':'contact.html','/':'home.html','/index.html':'home.html','/home.html':'home.html','/brand.css':'brand.css','/home.css':'home.css','/entry.css':'entry.css','/home-route.js':'home-route.js','/portal-entry.html':'portal-entry.html','/demo.html':'index.html','/app.css':'app.css','/desk.css':'desk.css','/app.js':'app.js','/portal.js':'portal.js','/economics.js':'economics.js','/logo.svg':'logo.svg','/engine-worker.js':'engine-worker.js','/intake.js':'intake.js','/intake.css':'intake.css','/invoice.js':'invoice.js','/value.js':'value.js','/recovery.js':'recovery.js','/recovery.css':'recovery.css'}.get(path)
            if path in ('/fonts/newsreader-latin.woff2','/fonts/ibm-plex-sans-latin.woff2'):
                name=path[1:]
            if name is None:return self.respond(404,b'{}')
            self.respond(200,(WEB/name).read_bytes(),mimetypes.guess_type(name)[0] or 'application/octet-stream')
        def do_POST(self):
            if not self.host_ok():return self.respond(403,b'{}')
            if self.headers.get('Origin') not in [None,f'http://127.0.0.1:{self.server.server_address[1]}',f'http://localhost:{self.server.server_address[1]}']:
                return self.respond(403,b'{}')
            try:
                length=int(self.headers.get('Content-Length','0'))
                if length<1 or length>100000:return self.respond(413,b'{}')
                data=json.loads(self.rfile.read(length))
                if self.path=='/api/clinic-map-preview':result=preview_clinic_csv(data)
                elif self.path=='/api/underpayment-review':result=review_underpayments(data)
                elif self.path=='/api/rebate-review':result=evaluate_rebates(data)
                elif self.path=='/api/export-preview':result=preview_export(data)
                elif self.path=='/api/invoice-check':result=check_invoice(data)
                elif self.path=='/api/pilot-value':result=score_pilot(data)
                elif self.path=='/api/supplier-forecast':result=supplier_forecast(data)
                elif self.path=='/api/procedure-estimate':result=procedure_estimate(data)
                elif self.path=='/api/evaluate':result=evaluate(data)
                elif self.path=='/api/portfolio':result=plan_portfolio(data)
                elif self.path=='/api/review':result=review_batch(data)
                elif self.path=='/api/stock':result=stock_position(data)
                elif self.path=='/api/outcome':result=reconcile_purchase(data)
                elif self.path=='/api/payment':result=reconcile_payment(data)
                elif self.path=='/api/import-quotes':result=import_quotes(data)
                elif self.path=='/api/batch-plan':result=plan_purchase_batch(data)
                else:return self.respond(404,b'{}')
                self.respond(200,json.dumps(result).encode())
            except (ValueError,KeyError,TypeError,ArithmeticError):self.respond(422,b'{"error":"Check the amounts, dates and required inputs."}')
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
