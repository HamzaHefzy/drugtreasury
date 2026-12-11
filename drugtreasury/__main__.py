import argparse
import os
import csv
import json
from pathlib import Path
from datetime import datetime, timezone
from .audit_report import assemble_audit, render_audit
from .underpayments import review_underpayments
from .rebate_tracker import evaluate_rebates
from .evidence_book import EvidenceBook
from .export_adapter import preview_export
from .invoice_variance import check_invoice
from .pilot_value import score_pilot
from .quote_trial import QuoteTrial
from .supplier import forecast as supplier_forecast, load_csv as load_supplier_csv
from .procedure import estimate as procedure_estimate
from .core import Ledger
from .inventory import Inventory
from .monitor import Monitor
from .portfolio import plan_portfolio
from .contracts import ContractBook
from .service import create_server
from .showcase import showcase
from .tournament import run_tournament
from .demo import build_demo, create_demo_server
from .treasury import cash_calendar
from .calibration import profile, load_episodes, evaluate_calibrated, backtest_calibrated
from .cms import import_zip
from .algorithm import evaluate, backtest, evaluate_published_cms
from .benchmarks import build_public_research
from .intake import run_pilot
from .opportunities import review_batch
from .decline_guard import save_research
from .market import monitor as monitor_market
from .walkthrough import render_walkthrough, run_walkthrough

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--db', default='drugtreasury.sqlite3')
    sub = p.add_subparsers(dest='command', required=True)
    d = sub.add_parser('demo')
    d.add_argument('--fixtures', type=Path, default=Path('fixtures'))
    i = sub.add_parser('import-cms')
    i.add_argument('kind', choices=['prices','mappings'])
    i.add_argument('file')
    for name in ('start','end','origin'): i.add_argument('--'+name, required=True)
    c = sub.add_parser('record-claim')
    c.add_argument('file', type=Path)
    r = sub.add_parser('claim-report')
    r.add_argument('claim_id')
    r.add_argument('line_id')
    r.add_argument('--remittance-event-id')
    b = sub.add_parser('inventory-balance')
    b.add_argument('invoice_line_id')
    for command in ('evaluate', 'backtest'):
        parser = sub.add_parser(command)
        parser.add_argument('file', type=Path)
    research = sub.add_parser('public-research')
    research.add_argument('manifest')
    research.add_argument('output_dir')
    pilot = sub.add_parser('pilot')
    pilot.add_argument('cases')
    pilot.add_argument('quotes')
    pilot.add_argument('output_dir')
    pilot.add_argument('--outcomes')
    cms_eval = sub.add_parser('evaluate-cms')
    cms_eval.add_argument('file',type=Path)
    monitoring = sub.add_parser('monitor')
    monitoring.add_argument('run_id')
    monitoring.add_argument('file',type=Path)
    monitoring.add_argument('--material-change',default='25.00')
    planning=sub.add_parser('plan-portfolio')
    planning.add_argument('file',type=Path)
    contracts=sub.add_parser('save-contract')
    contracts.add_argument('file',type=Path)
    contract_eval=sub.add_parser('evaluate-contract')
    contract_eval.add_argument('file',type=Path)
    serve=sub.add_parser('serve')
    serve.add_argument('--port',type=int,default=8000)
    presentation=sub.add_parser('showcase')
    presentation.add_argument('output_dir',type=Path)
    presentation.add_argument('--fixtures',type=Path,default=Path('fixtures'))
    walkthrough = sub.add_parser('walkthrough', help='run the bundled fictional examples')
    walkthrough.add_argument('--json', action='store_true', help='emit machine-readable results')
    contract_plan=sub.add_parser('plan-portfolio-contracts')
    contract_plan.add_argument('file',type=Path)
    comparison=sub.add_parser('compare-models')
    comparison.add_argument('history',type=Path)
    comparison.add_argument('output_dir',type=Path)
    browser=sub.add_parser('web-demo')
    browser.add_argument('--port',type=int,default=8765)
    build=sub.add_parser('build-demo')
    build.add_argument('directory',type=Path)
    calibration=sub.add_parser('calibrate-collections')
    calibration.add_argument('episodes',type=Path)
    for key in ['payer-id','hcpcs','billing-unit','decision-date']:calibration.add_argument('--'+key,required=True)
    calibration_commands=[calibration]
    for command in ['evaluate-calibrated','backtest-collections']:
        parser=sub.add_parser(command);parser.add_argument('file',type=Path);parser.add_argument('episodes',type=Path);calibration_commands.append(parser)
        if command=='backtest-collections':parser.add_argument('--as-of',required=True)
    for parser in calibration_commands:
        for key,default in [('minimum-cases','20'),('window-days','365'),('downside-quantile','0.10'),('shift-threshold','0.10')]:parser.add_argument('--'+key,default=default)
    calendar=sub.add_parser('cash-calendar');calendar.add_argument('file',type=Path)
    review=sub.add_parser('purchase-review');review.add_argument('file',type=Path)
    stress=sub.add_parser('decline-research');stress.add_argument('history',type=Path);stress.add_argument('output',type=Path)
    market=sub.add_parser('market-monitor');market.add_argument('--history',type=Path,default=Path('data/public/cms_history.csv'));market.add_argument('--state-dir',type=Path,default=Path('data/market'))
    for command in ('clinic-operations-plan','supplier-probabilistic-research','supplier-ml-forecast','supplier-forecast','procedure-estimate','export-preview','invoice-check','pilot-value','underpayment-review','rebate-review'):
        parser=sub.add_parser(command);parser.add_argument('file',type=Path)
        if command=='supplier-forecast':parser.add_argument('--history',type=Path)
    freeze=sub.add_parser('freeze-supplier');freeze.add_argument('file',type=Path);freeze.add_argument('--decision-now',action='store_true')
    outcome=sub.add_parser('record-supplier-outcome');outcome.add_argument('prediction_id');outcome.add_argument('file',type=Path)
    sub.add_parser('supplier-trial-report')
    ml_freeze=sub.add_parser('freeze-ml-quote');ml_freeze.add_argument('file',type=Path)
    ml_outcome=sub.add_parser('record-ml-quote-outcome');ml_outcome.add_argument('prediction_id');ml_outcome.add_argument('file',type=Path)
    sub.add_parser('ml-quote-trial-report')
    for command in ('freeze-purchase-intent','record-pilot-cycle'):
        parser=sub.add_parser(command);parser.add_argument('file',type=Path)
    evidence_report=sub.add_parser('pilot-evidence-report');evidence_report.add_argument('practice_id');evidence_report.add_argument('--cycle-id')
    audit=sub.add_parser('audit-packet');audit.add_argument('file',type=Path);audit.add_argument('output',type=Path)
    clinic_user=sub.add_parser('clinic-user')
    clinic_user.add_argument('email')
    clinic_serve=sub.add_parser('clinic-serve')
    clinic_serve.add_argument('--port',type=int,default=8766)
    for name in ('clinic-backup','clinic-restore'):
        recovery=sub.add_parser(name)
        recovery.add_argument('file',type=Path)
        if name=='clinic-restore':recovery.add_argument('--sha256',required=True)
    a = p.parse_args()
    if a.command == 'walkthrough':
        fixtures = Path(__file__).resolve().parents[1] / 'fixtures'
        if not fixtures.is_dir():
            p.error('the walkthrough needs the bundled fixtures in a source checkout')
        report = run_walkthrough(fixtures)
        print(json.dumps(report, indent=2) if a.json else render_walkthrough(report))
        return
    if a.command in ('clinic-backup','clinic-restore'):
        from .clinic_backup import backup,restore
        result=backup(a.db,a.file) if a.command=='clinic-backup' else restore(a.file,a.db,a.sha256)
        print(json.dumps(result,indent=2));return
    if a.command=='clinic-user':
        import getpass
        from .clinic_workspace import Workspace
        password=getpass.getpass('New local user password (at least 14 characters): ')
        if password!=getpass.getpass('Confirm password: '):
            raise ValueError('Passwords do not match')
        workspace=Workspace(a.db)
        try: print(json.dumps(workspace.add_user(a.email,password)))
        finally: workspace.close()
        return
    if a.command=='clinic-serve':
        from .clinic_server import create_clinic_server
        server=create_clinic_server(a.db,a.port)
        print(f'DrugTreasury clinic workspace: http://127.0.0.1:{server.server_port}',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
        return
    if a.command=='audit-packet':
        if a.output.suffix.lower() not in ('.html','.htm') or a.output.resolve()==a.file.resolve():raise ValueError('Choose a separate HTML output file')
        result=assemble_audit(json.loads(a.file.read_text()))
        a.output.write_text(render_audit(result),encoding='utf-8')
        a.output.with_suffix('.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({'html':str(a.output),'json':str(a.output.with_suffix('.json')),'input_sha256':result['input_sha256']},indent=2));return
    if a.command in ('freeze-purchase-intent','record-pilot-cycle','pilot-evidence-report'):
        book=EvidenceBook(a.db)
        try:
            if a.command=='pilot-evidence-report':result=book.report(a.practice_id,a.cycle_id)
            else:
                payload=json.loads(a.file.read_text())
                expected={'practice_id','event_id','counterfactual','advice_at'} if a.command=='freeze-purchase-intent' else {'practice_id','request','intent_ids'}
                if not isinstance(payload,dict) or set(payload)!=expected:raise ValueError('Evidence request fields do not match operation schema')
                result=(book.freeze if a.command=='freeze-purchase-intent' else book.record)(**payload)
        finally:book.close()
        print(json.dumps(result,indent=2));return
    if a.command in ('freeze-supplier','record-supplier-outcome','supplier-trial-report'):
        trial=QuoteTrial(a.db)
        try:
            if a.command=='freeze-supplier':
                request=json.loads(a.file.read_text())
                if a.decision_now:request['decision_at']=datetime.now(timezone.utc).isoformat()
                result=trial.freeze(request)
            elif a.command=='record-supplier-outcome':result=trial.record(a.prediction_id,json.loads(a.file.read_text()))
            else:result=trial.report()
        finally:trial.close()
        print(json.dumps(result,indent=2));return
    if a.command in ('export-preview','invoice-check','pilot-value','underpayment-review','rebate-review'):
        operation={'underpayment-review':review_underpayments,'rebate-review':evaluate_rebates,'export-preview':preview_export,'invoice-check':check_invoice,'pilot-value':score_pilot}[a.command]
        print(json.dumps(operation(json.loads(a.file.read_text())),indent=2));return
    if a.command in ('freeze-ml-quote','record-ml-quote-outcome','ml-quote-trial-report'):
        from .quote_ml_trial import QuoteMLTrial
        trial=QuoteMLTrial(a.db)
        try:
            if a.command=='freeze-ml-quote':result=trial.freeze(json.loads(a.file.read_text()))
            elif a.command=='record-ml-quote-outcome':result=trial.record(a.prediction_id,json.loads(a.file.read_text()))
            else:result=trial.report()
        finally:trial.close()
        print(json.dumps(result,indent=2));return
    if a.command=='clinic-operations-plan':
        from .clinic_operations import plan_clinic_operations
        print(json.dumps(plan_clinic_operations(json.loads(a.file.read_text())),indent=2));return
    if a.command=='supplier-probabilistic-research':
        from .quote_probabilistic import evaluate as probabilistic_research
        print(json.dumps(probabilistic_research(json.loads(a.file.read_text())),indent=2));return
    if a.command=='supplier-ml-forecast':
        from .quote_ml import forecast
        print(json.dumps(forecast(json.loads(a.file.read_text())),indent=2));return
    if a.command in ('supplier-forecast','procedure-estimate'):
        request=json.loads(a.file.read_text())
        if a.command=='supplier-forecast' and a.history:request['observations']=load_supplier_csv(a.history.read_text())
        operation=supplier_forecast if a.command=='supplier-forecast' else procedure_estimate
        print(json.dumps(operation(request),indent=2));return
    if a.command=='market-monitor':
        result=monitor_market(a.history,a.state_dir)
        print(json.dumps({k:v for k,v in result.items() if k not in ['predictions','sources']},indent=2));return
    if a.command=='purchase-review':
        print(json.dumps(review_batch(json.loads(a.file.read_text())),indent=2));return
    if a.command=='decline-research':
        result=save_research(a.history,a.output)
        print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2));return
    if a.command=='cash-calendar':
        print(json.dumps(cash_calendar(json.loads(a.file.read_text())),indent=2));return
    if a.command in ['calibrate-collections','evaluate-calibrated','backtest-collections']:
        configuration={key:getattr(a,key) for key in ['minimum_cases','window_days','downside_quantile','shift_threshold']}
        episodes=load_episodes(a.episodes)
        if a.command=='calibrate-collections':
            result=profile(episodes,a.payer_id,a.hcpcs,a.billing_unit,a.decision_date,**configuration)
        else:
            ledger=Ledger(a.db)
            try:
                operation=evaluate_calibrated if a.command=='evaluate-calibrated' else backtest_calibrated
                extra={'evaluation_date':a.as_of} if a.command=='backtest-collections' else {}
                result=operation(ledger,json.loads(a.file.read_text()),episodes,**extra,**configuration)
            finally:ledger.close()
        print(json.dumps(result,indent=2));return
    if a.command == 'build-demo':
        print(json.dumps(build_demo(a.directory),indent=2));return
    if a.command == 'web-demo':
        server=create_demo_server(a.port)
        print(f'DrugTreasury example workspace at http://127.0.0.1:{server.server_address[1]}/demo.html#overview',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
        return
    if a.command == 'compare-models':
        print(json.dumps(run_tournament(a.history,a.output_dir),indent=2))
        return
    if a.command == 'showcase':
        print(json.dumps(showcase(a.output_dir,a.fixtures),indent=2))
        return
    if a.command == 'plan-portfolio':
        print(json.dumps(plan_portfolio(json.loads(a.file.read_text())),indent=2))
        return
    if a.command == 'serve':
        server=create_server(a.db,os.environ.get('DRUGTREASURY_API_TOKEN'),a.port)
        print(f'DrugTreasury local pilot API: http://127.0.0.1:{server.server_address[1]}',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
        return
    if a.command == 'pilot':
        print(json.dumps(run_pilot(a.cases,a.quotes,a.output_dir,a.outcomes),indent=2))
        return
    if a.command == 'public-research':
        print(json.dumps(build_public_research(a.manifest,a.output_dir),indent=2))
        return
    if a.command in ('evaluate','backtest'):
        operation = evaluate if a.command == 'evaluate' else backtest
        print(json.dumps(operation(json.loads(a.file.read_text())),indent=2))
        return
    ledger = Ledger(a.db)
    try:
        inventory = Inventory(ledger)
        if a.command == 'plan-portfolio-contracts':
            print(json.dumps(ContractBook(ledger).portfolio(json.loads(a.file.read_text())),indent=2))
            return
        if a.command == 'save-contract':
            print(json.dumps(ContractBook(ledger).save(json.loads(a.file.read_text())),indent=2))
            return
        if a.command == 'evaluate-contract':
            print(json.dumps(ContractBook(ledger).evaluate(json.loads(a.file.read_text())),indent=2))
            return
        if a.command == 'monitor':
            print(json.dumps(Monitor(ledger).scan(a.run_id,json.loads(a.file.read_text()),a.material_change),indent=2))
            return
        if a.command == 'evaluate-cms':
            print(json.dumps(evaluate_published_cms(ledger,json.loads(a.file.read_text())),indent=2))
            return
        if a.command == 'record-claim':
            print(json.dumps(inventory.claim(**json.loads(a.file.read_text())), indent=2))
            return
        if a.command == 'claim-report':
            print(json.dumps(inventory.report(a.claim_id,a.line_id,a.remittance_event_id), indent=2))
            return
        if a.command == 'inventory-balance':
            print(json.dumps(inventory.balance(a.invoice_line_id), indent=2))
            return
        if a.command == 'import-cms':
            if str(a.file).lower().endswith('.zip'):
                print(json.dumps(import_zip(ledger,a.file,a.kind,a.start,a.end,a.origin),indent=2))
            else:
                print(ledger.import_csv(a.file,a.kind,a.start,a.end,a.origin))
            return
        for kind in ('prices','mappings'):
            ledger.import_csv(a.fixtures/(kind+'.csv'),kind,'2026-10-01','2026-12-31','SYNTHETIC')
        with (a.fixtures/'invoice.csv').open() as f: invoice = next(csv.DictReader(f))
        ledger.invoice(invoice)
        inventory.receive(invoice['invoice_line_id'])
        claim = json.loads((a.fixtures/'claim.json').read_text())
        inventory.claim(**claim)
        ledger.remittance((a.fixtures/'remittance.835').read_text(),'SYNTHETIC-ERA-1')
        report = inventory.report(claim['claim_id'],claim['line_id'],
                                  'SYNTHETIC-ERA-1:'+claim['claim_id']+':'+claim['line_id'])
        print(json.dumps({'synthetic':True, **report},indent=2))
    finally: ledger.close()

if __name__ == '__main__': main()
