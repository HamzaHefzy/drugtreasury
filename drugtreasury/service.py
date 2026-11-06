"""Local JSON API for the same tested persistent backend operations."""
import hmac
import json
import sqlite3
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from .audit_report import assemble_audit
from .underpayments import review_underpayments
from .rebate_tracker import evaluate_rebates
from .evidence_book import EvidenceBook
from .export_adapter import preview_export
from .invoice_variance import check_invoice
from .pilot_value import score_pilot
from .quote_trial import QuoteTrial
from .clinic_mapping import preview_clinic_csv
from .quote_ml import forecast as supplier_ml_forecast, MissingMLDependency
from .quote_probabilistic import evaluate as probabilistic_research
from .clinic_operations import plan_clinic_operations
from .supplier import forecast as supplier_forecast
from .procedure import estimate as procedure_estimate
from .algorithm import evaluate, evaluate_published_cms
from .contracts import ContractBook, FIELDS
from .core import Ledger
from .inventory import Inventory
from .monitor import Monitor
from .portfolio import plan_portfolio
from .treasury import cash_calendar
from .calibration import profile, evaluate_calibrated, backtest_calibrated
from .opportunities import review_batch
from .pilot import stock_position, reconcile_purchase, reconcile_payment, import_quotes, plan_purchase_batch

VERSION='0.5.0'
MAX_BODY=1024*1024
OPERATIONS={
 '/v1/audit-packet':({'request'},set()),
 '/v1/underpayment-review':({'request'},set()),
 '/v1/rebate-review':({'request'},set()),
 '/v1/pilot-evidence/intents':({'practice_id','event_id','counterfactual','advice_at'},set()),
 '/v1/pilot-evidence/cycles':({'practice_id','request','intent_ids'},set()),
 '/v1/pilot-evidence/report':({'practice_id'},{'cycle_id'}),
 '/v1/export-preview':({'request'},set()),
 '/v1/invoice-check':({'request'},set()),
 '/v1/pilot-value':({'request'},set()),
 '/v1/supplier-trial/freeze':({'request'},set()),
 '/v1/supplier-trial/outcome':({'prediction_id','observation'},set()),
 '/v1/supplier-trial/report':(set(),set()),
 '/v1/clinic-map-preview':({'request'},set()),
 '/v1/quote-ml-trial/freeze':({'request'},set()),
 '/v1/quote-ml-trial/outcome':({'prediction_id','observation'},set()),
 '/v1/quote-ml-trial/report':(set(),set()),
 '/v1/clinic-operations-plan':({'request'},set()),
 '/v1/supplier-probabilistic-research':({'request'},set()),
 '/v1/supplier-ml-forecast':({'request'},set()),
 '/v1/supplier-forecast':({'request'},set()),
 '/v1/procedure-estimate':({'request'},set()),
 '/v1/purchase-batch':({'request'},set()),
 '/v1/quote-import':({'request'},set()),
 '/v1/stock-position':({'request'},set()),
 '/v1/purchase-outcome':({'request'},set()),
 '/v1/payment-worksheet':({'request'},set()),
 '/v1/purchase-review':({'request'},set()),
 '/v1/cash-calendar':({'request'},set()),
 '/v1/collection-profile':({'episodes','payer_id','hcpcs','billing_unit','decision_date'},{'configuration'}),
 '/v1/evaluate-calibrated':({'case','episodes'},{'configuration'}),
 '/v1/backtest-collections':({'records','episodes','evaluation_date'},{'configuration'}),
 '/v1/evaluate':({'case'},set()),
 '/v1/evaluate-cms':({'case'},set()),
 '/v1/portfolio-plan':({'request'},set()),
 '/v1/portfolio-contract-plan':({'request'},set()),
 '/v1/contracts':(FIELDS,set()),
 '/v1/evaluate-contract':({'case'},set()),
 '/v1/reference/import-csv':({'kind','csv','start','end','origin'},{'quarantine'}),
 '/v1/invoices':({'invoice_line_id','invoice_date','ndc','packages','cost_per_package'},set()),
 '/v1/inventory/receive':({'invoice_line_id'},set()),
 '/v1/inventory/balance':({'invoice_line_id'},set()),
 '/v1/claims':({'claim_id','line_id','service_date','code','billed_units','charge','allocations'},set()),
 '/v1/remittances':({'text','source_id'},set()),
 '/v1/reports/claim':({'claim_id','line_id'},{'remittance_event_id'}),
 '/v1/monitor':({'run_id','cases'},{'material_change'}),
}


def execute(db_path,path,payload):
    if path not in OPERATIONS:raise LookupError('Unknown endpoint')
    required,optional=OPERATIONS[path]
    if not isinstance(payload,dict) or not required<=payload.keys() or payload.keys()-required-optional:
        raise ValueError('Request fields do not match endpoint schema')
    if path in ('/v1/collection-profile','/v1/evaluate-calibrated','/v1/backtest-collections'):
        configuration=payload.get('configuration',{})
        allowed={'minimum_cases','window_days','downside_quantile','shift_threshold'}
        if not isinstance(configuration,dict) or configuration.keys()-allowed:raise ValueError('Invalid calibration configuration')
    if path=='/v1/collection-profile':return profile(payload['episodes'],payload['payer_id'],payload['hcpcs'],payload['billing_unit'],payload['decision_date'],**configuration)
    if path.startswith('/v1/pilot-evidence/'):
        book=EvidenceBook(db_path)
        try:
            if path.endswith('/intents'):return book.freeze(**payload)
            if path.endswith('/cycles'):return book.record(**payload)
            return book.report(**payload)
        finally:book.close()
    if path.startswith('/v1/supplier-trial/'):
        trial=QuoteTrial(db_path)
        try:
            if path.endswith('/freeze'):return trial.freeze(payload['request'])
            if path.endswith('/outcome'):return trial.record(payload['prediction_id'],payload['observation'])
            return trial.report()
        finally:trial.close()
    if path=='/v1/audit-packet':return assemble_audit(payload['request'])
    if path=='/v1/underpayment-review':return review_underpayments(payload['request'])
    if path=='/v1/rebate-review':return evaluate_rebates(payload['request'])
    if path=='/v1/export-preview':return preview_export(payload['request'])
    if path=='/v1/invoice-check':return check_invoice(payload['request'])
    if path=='/v1/pilot-value':return score_pilot(payload['request'])
    if path.startswith('/v1/quote-ml-trial/'):
        from .quote_ml_trial import QuoteMLTrial
        trial=QuoteMLTrial(db_path)
        try:
            if path.endswith('/freeze'):return trial.freeze(payload['request'])
            if path.endswith('/outcome'):return trial.record(payload['prediction_id'],payload['observation'])
            return trial.report()
        finally:trial.close()
    if path=='/v1/clinic-map-preview':return preview_clinic_csv(payload['request'])
    if path=='/v1/clinic-operations-plan':return plan_clinic_operations(payload['request'])
    if path=='/v1/supplier-probabilistic-research':return probabilistic_research(payload['request'])
    if path=='/v1/supplier-ml-forecast':return supplier_ml_forecast(payload['request'])
    if path=='/v1/supplier-forecast':return supplier_forecast(payload['request'])
    if path=='/v1/procedure-estimate':return procedure_estimate(payload['request'])
    if path=='/v1/cash-calendar':return cash_calendar(payload['request'])
    if path=='/v1/evaluate':return evaluate(payload['case'])
    if path=='/v1/purchase-review':return review_batch(payload['request'])
    if path=='/v1/purchase-batch':return plan_purchase_batch(payload['request'])
    if path=='/v1/quote-import':return import_quotes(payload['request'])
    if path=='/v1/stock-position':return stock_position(payload['request'])
    if path=='/v1/purchase-outcome':return reconcile_purchase(payload['request'])
    if path=='/v1/payment-worksheet':return reconcile_payment(payload['request'])
    if path=='/v1/portfolio-plan':return plan_portfolio(payload['request'])
    ledger=Ledger(db_path)
    try:
        inventory=Inventory(ledger)
        if path=='/v1/evaluate-calibrated':return evaluate_calibrated(ledger,payload['case'],payload['episodes'],**configuration)
        if path=='/v1/backtest-collections':return backtest_calibrated(ledger,payload['records'],payload['episodes'],payload['evaluation_date'],**configuration)
        if path=='/v1/portfolio-contract-plan':return ContractBook(ledger).portfolio(payload['request'])
        if path=='/v1/evaluate-cms':return evaluate_published_cms(ledger,payload['case'])
        if path=='/v1/contracts':return ContractBook(ledger).save(payload)
        if path=='/v1/evaluate-contract':return ContractBook(ledger).evaluate(payload['case'])
        if path=='/v1/reference/import-csv':
            if not isinstance(payload.get('quarantine',False),bool):raise ValueError('quarantine must be boolean')
            with tempfile.TemporaryDirectory() as tmp:
                csv=Path(tmp)/'reference.csv';csv.write_text(payload['csv'])
                identity=ledger.import_csv(csv,payload['kind'],payload['start'],payload['end'],payload['origin'],payload.get('quarantine',False))
            return {'source_id':identity}
        if path=='/v1/invoices':return {'invoice_total':str(ledger.invoice(payload))}
        if path=='/v1/inventory/receive':return inventory.receive(payload['invoice_line_id'])
        if path=='/v1/inventory/balance':return inventory.balance(payload['invoice_line_id'])
        if path=='/v1/claims':return inventory.claim(**payload)
        if path=='/v1/remittances':return {'services':ledger.remittance(payload['text'],payload['source_id'])}
        if path=='/v1/reports/claim':return inventory.report(**payload)
        if path=='/v1/monitor':return Monitor(ledger).scan(**payload)
        raise LookupError('Unknown endpoint')
    finally:ledger.close()


def schema():
    return {'openapi':'3.1.0','info':{'title':'DrugTreasury local pilot API','version':VERSION},
        'components':{'securitySchemes':{'token':{'type':'http','scheme':'bearer'}}},
        'security':[{'token':[]}],
        'paths':{path:{'post':{'requestBody':{'required':True,'content':{'application/json':{'schema':{
            'type':'object','required':sorted(required),'additionalProperties':False,
            'properties':{name:{} for name in sorted(required|optional)}}}}},
            'responses':{'200':{'description':'Auditable backend result'},'422':{'description':'Invalid request'}}}}
            for path,(required,optional) in OPERATIONS.items()}}


def create_server(db_path,token,port=0):
    if not isinstance(token,str) or len(token)<32 or not token.isascii():
        raise ValueError('Set a random ASCII API token of at least 32 characters')
    # Initialize the persistent database before accepting concurrent requests.
    Ledger(db_path).close()
    expected=('Bearer '+token).encode()
    class Handler(BaseHTTPRequestHandler):
        server_version='DrugTreasury/'+VERSION
        def log_message(self,*args):pass  # No request bodies, credentials or identifiers in logs.
        def reply(self,status,payload):
            raw=json.dumps(payload,allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(raw)))
            self.send_header('Cache-Control','no-store')
            self.end_headers();self.wfile.write(raw)
        def authorized(self):
            return hmac.compare_digest(self.headers.get('Authorization','').encode(),expected)
        def do_GET(self):
            if self.path=='/healthz':self.reply(200,{'status':'ok','version':VERSION});return
            if not self.authorized():self.reply(401,{'error':'unauthorized'});return
            if self.path=='/v1/schema':self.reply(200,schema());return
            self.reply(404,{'error':'not_found'})
        def do_POST(self):
            if not self.authorized():self.reply(401,{'error':'unauthorized'});return
            if self.path not in OPERATIONS:self.reply(404,{'error':'not_found'});return
            if self.headers.get('Transfer-Encoding'):
                self.reply(400,{'error':'chunked_requests_not_supported'});return
            if self.headers.get('Content-Type','').split(';')[0].strip()!='application/json':
                self.reply(415,{'error':'application_json_required'});return
            try:length=int(self.headers['Content-Length'])
            except (TypeError,ValueError):self.reply(411,{'error':'content_length_required'});return
            if length<=0 or length>MAX_BODY:self.reply(413,{'error':'request_size_limit'});return
            self.connection.settimeout(10)
            try:
                raw=self.rfile.read(length)
                if len(raw)!=length:raise ValueError('Incomplete request')
                def reject_float(value):raise ValueError('Send decimals as strings')
                def unique_pairs(pairs):
                    result={}
                    for key,value in pairs:
                        if key in result:raise ValueError('Duplicate JSON key')
                        result[key]=value
                    return result
                payload=json.loads(raw,parse_float=reject_float,parse_constant=reject_float,object_pairs_hook=unique_pairs)
                result=execute(db_path,self.path,payload)
            except (ValueError,KeyError,TypeError,IndexError,OverflowError,UnicodeError):
                self.reply(422,{'error':'invalid_request','detail':'Check required fields, decimal strings, dates, reference data and documented domain constraints.'});return
            except MissingMLDependency:
                self.reply(503,{'error':'ml_dependency_unavailable','detail':'Install requirements-ml.txt in the backend environment.'});return
            except sqlite3.IntegrityError:
                self.reply(409,{'error':'conflicting_record'});return
            except sqlite3.OperationalError:
                self.reply(503,{'error':'database_busy_or_unavailable','retry':'Retry the same idempotent operation after checking local database availability.'});return
            except TimeoutError:
                self.reply(408,{'error':'request_timeout'});return
            except Exception:
                self.reply(500,{'error':'internal_error'});return
            self.reply(200,result)
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)
