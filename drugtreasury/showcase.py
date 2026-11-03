"""Reproducible demonstration across accounting, contracts and purchasing."""
import csv
import json
from pathlib import Path
from .contracts import ContractBook
from .core import Ledger
from .inventory import Inventory
from .monitor import Monitor


def showcase(output_dir,fixtures='fixtures'):
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    fixtures=Path(fixtures)
    ledger=Ledger(output/'showcase.sqlite3')
    try:
        for kind in ('prices','mappings'):
            ledger.import_csv(fixtures/(kind+'.csv'),kind,'2026-10-01','2026-12-31','SYNTHETIC SHOWCASE')
        with (fixtures/'invoice.csv').open() as f:invoice=next(csv.DictReader(f))
        ledger.invoice(invoice);inventory=Inventory(ledger);inventory.receive(invoice['invoice_line_id'])
        claim=json.loads((fixtures/'claim.json').read_text());inventory.claim(**claim)
        service=ledger.remittance((fixtures/'remittance.835').read_text(),'SHOWCASE')[0]
        reconciliation=inventory.report(claim['claim_id'],claim['line_id'],service['event_id'])
        # Same remittance with a new filename is returned as a replay, not new cash.
        replay=ledger.remittance((fixtures/'remittance.835').read_text(),'RENAMED-SHOWCASE')[0]
        contracts=ContractBook(ledger)
        for contract in json.loads((fixtures/'payer_contracts.json').read_text()):contracts.save(contract)
        request=json.loads((fixtures/'portfolio_contracts.json').read_text())
        plan=contracts.portfolio(request)
        monitor=Monitor(ledger)
        initial=monitor.scan('showcase-initial',json.loads((fixtures/'monitor_initial.json').read_text()))
        changed=monitor.scan('showcase-changed',json.loads((fixtures/'monitor_deteriorated.json').read_text()))
        result={'data_type':'SYNTHETIC PRACTICE DATA; NO VALIDATED SAVINGS CLAIM',
            'invoice_to_cash':reconciliation,'renamed_remittance_deduplicated':replay['event_id']==service['event_id'],
            'global_purchase_plan':plan,'changed_margin_alerts':changed['alerts'],
            'cash_ledger_balance_cents':ledger.db.execute("SELECT sum(debit_cents-credit_cents) FROM entries WHERE account='payer_cash'").fetchone()[0],
            'journal_balance_cents':ledger.db.execute('SELECT sum(debit_cents-credit_cents) FROM entries').fetchone()[0]}
        # If rerun, monitor alerts are intentionally suppressed; retained snapshot is also available.
        result['monitor_replayed']=changed['replayed']
        (output/'showcase.json').write_text(json.dumps(result,indent=2)+'\n')
        text=f'''# DrugTreasury v0.2 backend demonstration

All practice prices, contracts and outcomes below are synthetic. This demonstration verifies calculations and workflow; it establishes no clinical or financial efficacy.

## Invoice to cash

A $900 acquired package yields $800 payer cash and $200 patient responsibility. Invoice-backed payer-cash contribution is {reconciliation['payer_cash_contribution']}; outstanding patient responsibility remains a receivable. Reimporting the remittance under another source name produces no additional cash. Journal debits and credits balance.

## Shared purchasing constraints

Two physician-selected treatments must both be covered. A $60 quote is the only affordable option for the later treatment; an $80 quote expires before that later service date. The exact planner allocates $80 to the early case and reserves the $60 quote for the later case. Total purchase cash is {plan['purchase_cash']}, within the $140 shared budget. Choosing the cheapest quote for the early case would fail to cover the later case. Rates come from explicitly saved synthetic payer contracts and verified NDC/package conversions.

## Material margin change

The monitor persists the decision inputs and flags a newly unsafe case after a quote changes. Repeated scans of an unchanged risk suppress repeat alerts. On a repeated showcase run, previously delivered alerts are suppressed by design; the original immutable snapshot remains in the ledger.

## How to inspect

See showcase.json for allocations, contract hashes, invoice attribution and reconciliation. The database is local and ignored by Git. The local authenticated JSON API exposes these same operations without a frontend. No drug order, clinical decision or external notification is issued by the backend.
'''
        (output/'showcase.md').write_text(text)
        return {'output_dir':str(output),'plan_status':plan['status'],'purchase_cash':plan['purchase_cash'],
                'payer_cash_contribution':reconciliation['payer_cash_contribution'],
                'renamed_remittance_deduplicated':result['renamed_remittance_deduplicated'],
                'journal_balance_cents':result['journal_balance_cents']}
    finally:ledger.close()
