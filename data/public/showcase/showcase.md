# DrugTreasury v0.2 backend demonstration

All practice prices, contracts and outcomes below are synthetic. This demonstration verifies calculations and workflow; it establishes no clinical or financial efficacy.

## Invoice to cash

A $900 acquired package yields $800 payer cash and $200 patient responsibility. Invoice-backed payer-cash contribution is -100.00; outstanding patient responsibility remains a receivable. Reimporting the remittance under another source name produces no additional cash. Journal debits and credits balance.

## Shared purchasing constraints

Two physician-selected treatments must both be covered. A $60 quote is the only affordable option for the later treatment; an $80 quote expires before that later service date. The exact planner allocates $80 to the early case and reserves the $60 quote for the later case. Total purchase cash is 140.00, within the $140 shared budget. Choosing the cheapest quote for the early case would fail to cover the later case. Rates come from explicitly saved synthetic payer contracts and verified NDC/package conversions.

## Material margin change

The monitor persists the decision inputs and flags a newly unsafe case after a quote changes. Repeated scans of an unchanged risk suppress repeat alerts. On a repeated showcase run, previously delivered alerts are suppressed by design; the original immutable snapshot remains in the ledger.

## How to inspect

See showcase.json for allocations, contract hashes, invoice attribution and reconciliation. The database is local and ignored by Git. The local authenticated JSON API exposes these same operations without a frontend. No drug order, clinical decision or external notification is issued by the backend.
