# Local pilot API v0.3

Start `python3 -m drugtreasury --db data/private/pilot.sqlite3 serve --port 8000` with a random `DRUGTREASURY_API_TOKEN` already set in your environment. Create the parent directory first. The API is local to this computer. Send `Authorization: Bearer <your token>` and `Content-Type: application/json`; do not place tokens in a URL or repository.

Money, units, rates and fractions must be decimal **strings**, not JSON floats. Dates use `YYYY-MM-DD`. `GET /healthz` is public and minimal; `GET /v1/schema` requires the token. The schema describes outer endpoint fields; fixture files below provide nested case examples.

| POST route | JSON payload | Result |
| --- | --- | --- |
| `/v1/evaluate` | `{"case": ...}` from `fixtures/market_case.json` | Exact quote economics |
| `/v1/evaluate-cms` | `{"case": ...}` from `fixtures/cms_demo_case.json` | Published-rate decision and source evidence |
| `/v1/portfolio-plan` | `{"request": ...}` from `fixtures/portfolio.json` | Complete shared allocation or review |
| `/v1/portfolio-contract-plan` | `{"request": ...}` from `fixtures/portfolio_contracts.json` | Contract-derived allocation and hashes |
| `/v1/contracts` | One object from `fixtures/payer_contracts.json` | Immutable saved contract |
| `/v1/evaluate-contract` | `{"case": ...}` from `fixtures/contract_case.json` | Contract-derived cash scenarios |
| `/v1/reference/import-csv` | `kind,csv,start,end,origin`; optional `quarantine` | Retained reference source ID |
| `/v1/invoices` | `invoice_line_id,invoice_date,ndc,packages,cost_per_package` | Invoice total and postings |
| `/v1/inventory/receive` | `invoice_line_id` | Receipt and unit balance |
| `/v1/inventory/balance` | `invoice_line_id` | Available inventory |
| `/v1/claims` | `claim_id,line_id,service_date,code,billed_units,charge,allocations` | Invoice-backed claim cost |
| `/v1/remittances` | `text,source_id` | Parsed services and canonical event IDs |
| `/v1/reports/claim` | `claim_id,line_id`; optional `remittance_event_id` | Cash/receivable reconciliation |
| `/v1/monitor` | `run_id,cases`; optional `material_change` | Persisted snapshots and deduplicated material alerts |

Invalid requests return 422; immutable identifier conflicts return 409. Every request opens its own SQLite connection. The API logs neither credentials nor request bodies. It has a 1 MiB body limit, a read timeout and no CORS permission. This is not a production identity, hosting or EDI service.

## Reproducible contract setup

Use the synthetic reference imports and ledger workflow first:

```sh
python3 -m drugtreasury --db /tmp/pilot.sqlite3 demo
python3 -m drugtreasury --db /tmp/pilot.sqlite3 save-contract fixtures/payer_contract.json
python3 -m drugtreasury --db /tmp/pilot.sqlite3 evaluate-contract fixtures/contract_case.json
```

`showcase /tmp/drugtreasury-showcase` sets up both contracts and demonstrates the two-case contract plan end to end.

Contracts carry `contract_id,payer_id,hcpcs,valid_from,valid_through,known_on,basis,rate,payer_share,payer_collection_fraction,patient_collection_fraction,downside_payer_collection_fraction,downside_patient_collection_fraction,source_reference`. Fractions are explicit, in [0,1], with downside no higher than base. `cms_limit_multiplier` multiplies the published payment limit; it is not raw ASP. Never add another automatic 6% to that rate.

Cases verify NDC/package conversion for the service date and require an operator-supplied mapping publication date. CMS-based contracts also require the price publication date. Sources unavailable at the decision date fail; overlapping contracts require explicit selection. Reference revisions may be pinned by source ID. The result retains hashes for the selected mapping, price and contract.

## Demonstration boundary

`web-demo` is a separate stateless server on port 8765 with only synthetic data and public reference snapshots. It cannot open the persistent pilot ledger. The hosted static demo similarly has no private database or upload endpoint.

## Experimental collection calibration

All three routes require the same authentication and return shadow-test results. `configuration` optionally accepts `minimum_cases`, `window_days`, `downside_quantile`, `shift_threshold` as decimal strings; see [CALIBRATION.md](CALIBRATION.md).

| POST route | Required JSON fields |
| --- | --- |
| `/v1/collection-profile` | `episodes,payer_id,hcpcs,billing_unit,decision_date` |
| `/v1/evaluate-calibrated` | `case,episodes` |
| `/v1/backtest-collections` | `records,episodes,evaluation_date` |

Profile availability uses both `finalized_on` and `available_on` strictly before the decision. An explicit evaluation date bounds held-out outcomes, and unavailable outcomes remain counted as abstentions. These routes do not write orders, replace payer coverage checks or promote the empirical model to production.

## Dated cash funding projection

`POST /v1/cash-calendar` accepts `{"request": ...}` matching `fixtures/cash_calendar.json`. `cash-calendar fixtures/cash_calendar.json` runs the same model from the CLI. Supply beginning-of-start-date opening cash, a reserve, outstanding supplier obligations, and remaining base/downside expected receipts with their dated sources. Optional committed credit is reported as funding capacity, never invented as a cash deposit.

The result includes daily balances, conservative within-day minima, peak reserve-preserving funding, first funding date, overdue obligations and amounts outside the horizon. Supplier obligations are assumed paid before same-day receipts. An already-overdue uncollected receipt estimate must be updated; it is not silently credited today. Keep paid invoices and previously received cash out of the event inputs because they are already reflected in opening cash. This projection does not draw credit, place orders, forecast bank settlement or include financing fees.

## Funding-constrained portfolio search

Both `/v1/portfolio-plan` and `/v1/portfolio-contract-plan` now accept `request.funding` plus the per-case collection dates and per-quote payment terms documented in [FUNDED_PLANNING.md](FUNDED_PLANNING.md). No new endpoint is needed. The solver enforces dated base/downside cash constraints while exploring allocations, retaining the existing contribution, shared-stock and purchase-budget checks. `fixtures/funded_portfolio.json` is a runnable example.

## Actionable purchase review

`POST /v1/purchase-review` accepts `{"request":{"items":[{"case":...,"baseline_quote_id":"A"}]}}`, matching `fixtures/purchase_review.json`. The CLI equivalent is `purchase-review fixtures/purchase_review.json`.

Each unique case requires an explicit baseline. Invalid/unavailable baselines are refreshed rather than counted; expired, unavailable, late or financially failing alternatives do not contribute a modeled purchase cash difference. Whole-package purchase cash is counted once per case, distinct from consumed COGS and financing. The output reports comparison, negotiation or retain-current actions, exact price ceilings and input hashes. It always reports $0 verified realized savings because this read-only operation has no matched execution evidence. These are independent case reviews, not a reservation of shared supply or cash; use the portfolio solver for a complete constrained basket.

## Pilot portal operations

All require the existing token and an outer `{"request":...}` payload:

| Route | Request | Boundary |
| --- | --- | --- |
| `/v1/quote-import` | `cases` (existing case objects), `csv` (exact template header) | Atomic validation; appends unique comparable planning quotes |
| `/v1/stock-position` | `case,baseline_quote_id,position` | Usable unreserved units, billing-unit cost, count date and source; returns recalculated planning case |
| `/v1/purchase-outcome` | `case,baseline_quote_id,outcome` | Entered comparable invoice/baseline evidence, credits, rebates and labor; provisional/final entered status, never system-verified cash |
| `/v1/payment-worksheet` | `charge,payer_reported_cash,patient_reported_cash,remaining_receivable,contractual_adjustment,drug_cost` | Preserves signed imbalance and drug cash contribution; does not post ledger entries |

See tests/test_pilot.py for complete synthetic requests. Clinical records remain in clinic control; these routes do not make this application a production EHR, full EDI processor or bank integration.

`POST /v1/purchase-batch` accepts `cases` (current single-case request objects), `capital_limit,opening_cash,minimum_reserve,supplier_due_date,terms_source_reference,collection_source_reference`. It returns the exact funded portfolio result and its complete constructed request. The adapter rejects duplicate NDCs, mixed decision dates, partial-package stock and imprecise invoice package costs rather than invent shared supply or precision. It is a portal planning adapter, not an order API.

## Supplier prediction, procedure economics and private quote trial — 0.4

All routes use the existing bearer token and strict outer JSON schema. Financial amounts are decimal strings.

| Route | Outer payload | Behavior |
| --- | --- | --- |
| `/v1/supplier-forecast` | `{"request":...}` matching `fixtures/supplier_forecast.json` | Stateless exact-cohort shadow forecast, chronology-based historical errors and last-quote comparison |
| `/v1/procedure-estimate` | `{"request":...}` matching `fixtures/procedure.json` | Stateless full procedure base/downside economics, quote checks, cash screen and conditional cent ceiling |
| `/v1/supplier-trial/freeze` | `{"request":...}` | Append-only original request/result; current timestamp and genuinely future target required |
| `/v1/supplier-trial/outcome` | `{"prediction_id":"...","observation":...}` | One supplier-history observation; first comparable received target quote stays primary |
| `/v1/supplier-trial/report` | `{}` | Separate protocol/cohort/horizon/evidence groups and frozen baseline errors |

The trial uses the configured local database. These endpoints do not obtain or verify supplier quotes. Browser drafts are not trial freezes. See [SUPPLIER_PROCEDURE.md](SUPPLIER_PROCEDURE.md) for all required context fields, evidence boundaries and CLI equivalents.


## Evidence workflows (0.5)

These authenticated stateless endpoints use the same functions as the CLI and hosted example worker. Each requires exactly `{"request": {...}}`; none opens or changes the configured financial ledger.

| Endpoint | Input guide | Purpose |
| --- | --- | --- |
| `POST /v1/export-preview` | [Export adapter](EXPORT_ADAPTER.md) | Explicitly map original CSV columns/constants/dates; return atomic diagnostics and source/mapping/normalized hashes. |
| `POST /v1/invoice-check` | [Invoice audit](INVOICE_VARIANCE.md) | Match selected quote/order to invoice by exact purchasing context, dates, tier and eligibility evidence; separate potential variance from issued credits. |
| `POST /v1/pilot-value` | [Pilot scorecard](PILOT_VALUE.md) | Calculate entered cycle cost value after staff time, fees and setup; exclude missing evidence and duplicate credit references. |

CLI equivalents: `python3 -m drugtreasury export-preview request.json`, `invoice-check fixtures/variance_demo.json`, and `pilot-value fixtures/pilot_value_example.json`. Decimal inputs are strings; invoice whole-package counts are JSON integers. Input schemas differ deliberately and are documented in their guides. Source references and hashes provide traceability, not external document verification. A stateless scorecard is not a persistent cross-cycle ledger: retain original records and canonical identities locally.


## Frozen local pilot evidence

`POST /v1/pilot-evidence/intents` accepts exactly `practice_id`, `event_id`, `counterfactual`, and future `advice_at`. The backend records receipt time and freezes the intended purchase; callers cannot supply its `recorded_at`.

`POST /v1/pilot-evidence/cycles` accepts exactly `practice_id`, a completed scorecard `request`, and `intent_ids` mapping purchase event IDs to their frozen intents. The backend uses those immutable counterfactuals and atomically stores the original inputs/report and cross-cycle purchase/credit reservations. A conflicting reuse is rejected; identical replay returns the stored snapshot.

`POST /v1/pilot-evidence/report` requires `practice_id`, with optional `cycle_id`. These persistent operations use the configured local SQLite database and require the existing API token. Practice IDs scope records; the local token is an administrator credential, not production per-user tenant authorization. This registry is not exposed through the hosted example worker.

CLI equivalents: `--db pilot.sqlite3 freeze-purchase-intent intent.json`, `--db pilot.sqlite3 record-pilot-cycle cycle.json`, and `--db pilot.sqlite3 pilot-evidence-report PRACTICE_ID [--cycle-id CYCLE_ID]`. See [Evidence registry](EVIDENCE_BOOK.md) for exact identity, chronology, replay and correction rules. Local clock/source references are not external attestations, and historical records cannot be retroactively turned into frozen pre-advice intents.


## Contract-payment, rebate and audit MVPs

All are authenticated stateless operations with the exact wrapper `{"request": {...}}`, executed before opening a ledger:

- `POST /v1/underpayment-review`: [full contract/payment input guide](UNDERPAYMENTS.md). Compares explicitly scoped final allowance with a documented applicable contract. Patient responsibility and payer-reported cash stay separate.
- `POST /v1/rebate-review`: [rebate input guide](REBATE_TRACKER.md). Tracks eligibility, tiers, deadlines and separate claim/credit/receipt stages. Unfulfilled filing conditions withhold earned potential.
- `POST /v1/audit-packet`: [MVP catalog](MVP_CATALOG.md). Packages invoice, contract-payment and rebate results without an additive recovery total.

CLI examples: `python3 -m drugtreasury underpayment-review fixtures/underpayment_review.json`; `python3 -m drugtreasury rebate-review fixtures/rebate_tracker.json`; `python3 -m drugtreasury audit-packet fixtures/audit_packet.json /path/to/example-audit.html`. The last writes a standalone printable HTML report and paired JSON evidence report. Choose a separate HTML output path. These are evidence-review tools, not a complete 835 receiver or automatic appeal/rebate service.

## Probabilistic supplier research

`POST /v1/supplier-probabilistic-research` accepts `{"request":...}` with the supplier schema and `method="probabilistic_tournament"`. CLI: `supplier-probabilistic-research request.json`. Optional `requirements-ml.txt` is required once sufficient comparable data exists. Fits nine candidate forecast families with disjoint fitting/selection/calibration/evaluation blocks; reports raw failure metrics, an experimental support/rolling-calibration policy and a separate calibrated decline-event model. Insufficient evidence or current out-of-training-support inputs withhold predictions; missing optional dependencies return 503. This local authenticated research operation does not place orders, persist requests, grant operational approval or run inside the hosted browser. See [the protocol](docs/PROBABILISTIC_QUOTE_RESEARCH.md).

## Ready-appointment operations planning

`POST /v1/clinic-operations-plan` accepts `{"request":...}` from `fixtures/clinic_operations.json`. The CLI equivalent is `clinic-operations-plan fixtures/clinic_operations.json`. The review-only bounded solver allocates ready appointments across entered chair/time/staff-capacity limits, preserves missing prerequisites and reports incomplete search honestly. It does not update bookings, infer safe staffing or authorize care. It is a stateless local operation; `clinic_id` is an audit reference, not hosted tenant authorization. See [schema, objective and limits](docs/CLINIC_OPERATIONS_PLANNER.md).
