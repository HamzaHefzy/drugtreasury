import argparse
import csv
import json
from pathlib import Path
from .core import Ledger, margin
from .cms import import_zip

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
    a = p.parse_args()
    ledger = Ledger(a.db)
    try:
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
        service = ledger.remittance((a.fixtures/'remittance.835').read_text(),'SYNTHETIC-ERA-1')[0]
        mapping = ledger.lookup('mappings','ndc',invoice['ndc'],service['service_date'])
        if mapping['hcpcs'] != service['hcpcs']: raise ValueError('Code mismatch')
        price = ledger.lookup('prices','hcpcs',service['hcpcs'],service['service_date'])
        print(json.dumps({'synthetic':True, **margin(price['payment_limit'],service['units'],invoice['cost_per_package'],mapping['units_per_package'],'10',service['paid'])},indent=2))
    finally: ledger.close()

if __name__ == '__main__': main()
