# How DrugTreasury makes a purchase review auditable

This project started with a question about timing. An infusion practice can buy a medication weeks before reimbursement arrives. A deal can look profitable and still leave the clinic short when the invoice is due. DrugTreasury turns that problem into checks a reviewer can reproduce, then gives the reviewer a way to connect the quote to the invoice and the payment evidence.

All numbers below come from the bundled fictional fixtures unless the section identifies the public CMS dataset.

## A price ceiling you can check by hand

The first purchase example uses 100 billable and consumed units, with 10 units per package and zero on hand. That means 10 packages. The downside collection assumption gives **$463.36** for the treatment. At **$45 per package**, the drug costs **$450** and the downside financing cost rounds to **$8.88**. The expected downside contribution is **$4.48** after those costs.

| Package offer | Cost for 10 packages | Downside financing | Downside contribution | Result |
| --- | ---: | ---: | ---: | --- |
| $45.00 | $450.00 | $8.88 | $4.48 | Eligible |
| $45.44 | $454.40 | $8.96 | $0.00 | Eligible at the floor |
| $45.45 | $454.50 | $8.97 | −$0.11 | Below the floor |

To find the ceiling, the engine searches integer cents and applies the same rounding, financing, and cash checks used for real quote evaluation. With capacity and case inputs fixed, a higher unit price cannot improve the contribution or upfront cash tests. That permits a binary search. Delivery, validity and supply are checked against the actual quote separately. [Calculation](../drugtreasury/algorithm.py) · [Fictional input](../fixtures/purchase_review.json) · [Boundary tests](../tests/test_walkthrough.py)

## Why the solver looks across the entire order

Reviewing one case at a time can double-count stock or consume a quote that a later treatment needs. The solver enumerates feasible whole-package allocations, tracks remaining supplier and inventory capacities, and finds a complete plan within its search limits. In the two-case example, an $80 offer expires before the later treatment. The solver uses it on the early case and reserves the $60 offer for the later case. A greedy choice of $60 first leaves the later case uncovered.

Dated cash adds another constraint. The search uses both expected and downside cash calendars. It can prune a partial plan when even the optimistic assumption that all scheduled receipts arrive as modeled cannot cover its cumulative commitments. A search limit returns a manual-review result. [Allocation search](../drugtreasury/portfolio.py) · [Funding prefix constraints](../drugtreasury/funding.py) · [Funded portfolio tests](../tests/test_funded_portfolio.py)

## Follow the evidence through the app

```mermaid
flowchart TD
    Quote["Quote and treatment inputs"] --> Match["Check product, units and dates"]
    Match -->|Comparable| Review["Calculate contribution and cash"]
    Match -->|Incomplete| Followup["Return reasons for review"]
    Review -->|Eligible| Plan["Check shared budget and dated funding"]
    Review -->|Floor missed| Followup
    Plan -->|Fundable| Saved["Save inputs and review"]
    Plan -->|Funding gap| Followup
    Saved --> Invoice["Compare invoice and documented credits"]
```

The import flow validates and stages data before a user commits it. A saved hosted review retains its engine and source-import references. The invoice check matches the selected quote or order on product, package, quantity, supplier, contract, site, currency, and applicable dates. The result separates the original discrepancy, issued credits and the amount still worth investigating. An assigned action can retain later evidence about what happened. [Data entry](CLINIC_DATA_ENTRY.md) · [Saved reviews](HOSTED_FINANCIAL_REVIEWS.md) · [Invoice contract](../INVOICE_VARIANCE.md) · [Action queue](HOSTED_ACTION_QUEUE.md)

The local ledger keeps receivables separate from posted payer cash. The showcase imports the same synthetic remittance under two names and posts the payment once. The ledger remains balanced. The browser demo and local engine use the same Python implementation for financial calculations. [Ledger and replay](../drugtreasury/core.py) · [Inventory and reconciliation tests](../tests/test_inventory.py) · [Engine kit parity check](../scripts/check_engine_kit.py)

## What the forecast experiment found

The public-data comparison used revised CMS payment-limit histories. It selected one of ten candidates on **2024** forecasts and compared it with a no-change baseline on **112 observations across 14 codes in 2025–2026**. The warning rule was developed after earlier work examined the data. Its results are exploratory.

| Method | Code-equal MAPE | Declines of at least 5% caught | False alarms |
| --- | ---: | ---: | ---: |
| Carry forward the previous quarter | 7.6381% | 0 of 22 | 0 |
| Damped median return over four quarters | 7.3149% | 1 of 22 | 1 |
| Historical tail warning | — | 19 of 22 | 53 |

The point model improved average percentage error by about **0.32 percentage points**, yet missed **21 of 22** material drops. The tail rule caught many more drops, at the cost of **53** false alarms. Its stress downside was exceeded **11** times, so it cannot support a coverage guarantee. Historical revisions and correlated observations limit what these results establish. Public CMS payment limits are a different target from supplier quotes or what a payer actually remits.

```sh
python3 -m drugtreasury compare-models data/public/cms_history.csv /tmp/drugtreasury-cms-comparison
python3 -m drugtreasury decline-research data/public/cms_history.csv /tmp/drugtreasury-decline-research.json
```

The supplier-price experiments run separately. They compare against the last available quote, use chronological splits, freeze prospective predictions before new outcomes arrive, and retain missing outcomes and abstentions in reporting. The purchase engine uses explicit documented quotes and collection assumptions. [CMS comparison code](../drugtreasury/tournament.py) · [Tail rule](../drugtreasury/decline_guard.py) · [Supplier experiments](PROBABILISTIC_QUOTE_RESEARCH.md) · [Prospective protocol](ML_PROSPECTIVE_TRIAL.md)

[Run the walkthrough](../DEMO.md) · [Read the project history](PROJECT_HISTORY.md) · [Browse the documentation](README.md)
