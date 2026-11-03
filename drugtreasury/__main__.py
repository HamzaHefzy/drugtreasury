import argparse
import csv
import json
from pathlib import Path
from .core import Ledger
from .inventory import Inventory
from .monitor import Monitor
from .cms import import_zip
from .algorithm import evaluate, backtest, evaluate_published_cms
from .benchmarks import build_public_research
from .intake import run_pilot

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
    a = p.parse_args()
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
