# DrugTreasury

[![Backend tests](https://github.com/HamzaHefzy/drugtreasury/actions/workflows/test.yml/badge.svg)](https://github.com/HamzaHefzy/drugtreasury/actions/workflows/test.yml)

Financial operations for infusion practices. **Pilot software.**

The DrugTreasury backend provides deterministic drug economics, effective-dated CMS reference data, and a balanced financial subledger. Includes an interactive browser demo, a local authenticated API, effective-dated payer contracts and a shared purchasing planner. Python 3.11+; the deterministic backend uses the standard library. The optional probabilistic ML research uses scikit-learn. A bounded ready-appointment planner adds chair/time/staff-capacity analysis; it is a review proposal, not a complete clinic operating system.

## Choose the right workspace

- **Company website and fictional demo:** [DrugTreasury](https://drugtreasury-marginguard.hz321.chatgpt.site/). Current audience is restricted; a live URL does not establish anonymous access.
- **Clinic financial records:** [hosted pilot sign-in](https://drugtreasury-marginguard.hz321.chatgpt.site/login) or the separately installed [local workspace](CLINIC_WORKSPACES.md). [Entry instructions](docs/CLINIC_DATA_ENTRY.md) distinguish hosted imports/manual entry from local mapping. Start with fictional records while live acceptance remains incomplete; names, charts and patient identifiers are outside the pilot scope.
- **Follow-through:** [Review work queue](docs/CLINIC_WORK_QUEUE.md) with assignment and evidence history; task closure is not verified recovery.
- **Predictive models:** [Probabilistic model comparison and limits](docs/PROBABILISTIC_QUOTE_RESEARCH.md), [prospective frozen trial](docs/ML_PROSPECTIVE_TRIAL.md).
- **Operations planning:** [Ready-appointment capacity planner](docs/CLINIC_OPERATIONS_PLANNER.md), with source-backed constraints and honest search limits.
- **Platform strategy:** [Clinic optimization research, buyer economics and staged roadmap](docs/strategy/clinic-platform/README.md).
- **New engineer:** [Start here](docs/ENGINEER_START_HERE.md). Hosted release remains gated by [live migration, authentication and integration checks](docs/HOSTED_RELEASE_CHECKLIST.md).

## Open the live product demo

From the repository, run:

```sh
python3 -m drugtreasury web-demo
```

Open http://127.0.0.1:8765. The workspace includes editable treatment economics, exact shared-supply purchasing, invoice-to-cash reconciliation and source evidence. See [DEMO.md](DEMO.md) for a three-minute walkthrough. All practice data is fictional; CMS benchmark rates and NDC conversions are real frozen Q4 2026 references.

The local demo runs the Python engine directly. `build-demo` produces a hosted static version that executes the **same Python source** through Pyodide in a browser worker; there is no separate JavaScript financial calculator. Initial figures are Python-generated snapshots until the runtime connects. Hosted loading needs the pinned Pyodide CDN; calculations then occur in the browser. The demo cannot open a practice ledger. Quote intake is for example data; keep private practice files in the approved local backend.

## Evidence workflow · 0.5

Start with a supplier export, review a same-product purchase, then reconcile its evidence and cost. Financial calculations run in shared Python using decimal amounts.

| Task | Portal location | Backend guide |
| --- | --- | --- |
| Map an original CSV and validate the full batch | Clinic setup → Export preview | [Explicit export adapter](EXPORT_ADAPTER.md) |
| Compare selected quote/order with invoice and issued credits | Payments → Invoice audit | [Invoice evidence checks](INVOICE_VARIANCE.md) |
| Measure cycle value after staff time and fees | Payments → Pilot value | [Pilot scorecard](PILOT_VALUE.md) |
| Evaluate price, collections, operating cost and cash | Treatment economics | [Procedure and supplier guide](SUPPLIER_PROCEDURE.md) |

[Open the owner-private demo](https://drugtreasury-marginguard.hz321.chatgpt.site/demo.html#dashboard) · [Exact clinic data request](CLINIC_MEETING_BRIEF.md) · [Business test](BUSINESS_ASSESSMENT.md) · [Change history](CHANGELOG.md)

Track scoped work in [Issues](https://github.com/HamzaHefzy/drugtreasury/issues) and [pull requests](https://github.com/HamzaHefzy/drugtreasury/pulls?q=is%3Apr). The initial foundation is merged; subsequent backend, portal and process work has separate PRs. Real-clinic value remains open in [#3](https://github.com/HamzaHefzy/drugtreasury/issues/3). Read [contribution guidance](CONTRIBUTING.md), [security reporting](SECURITY.md), and [release readiness](docs/RELEASE_READINESS.md) before contributing or making production claims.

## Three bounded audit MVPs

The [MVP catalog](MVP_CATALOG.md) provides executable commands and exact data gates for quote-to-invoice review, documented contract-payment exceptions, and rebate closeout. A standalone HTML/JSON audit packet makes the results reviewable outside the portal. [Opportunity research](docs/OPPORTUNITY_RESEARCH_2026-11.md) documents competitors and failure conditions; [paid-pilot offers](docs/PAID_PILOT_OFFERS.md) define hypothetical packaging and pricing experiments, not proven demand.

## Freeze the intended order before advice

The local [evidence registry](EVIDENCE_BOOK.md) preserves immutable purchase intents and completed cycle inputs/results. It uses server receipt time and reserves evidenced invoice-line and credit identities across cycles, so replay or a different credit ID cannot reuse the same memo. Corrections are not silent edits. The hosted example portal does not write this database; authenticated local API and CLI operations do. The local administrator token does not provide production tenant roles.

## Supplier prediction and procedure economics

Pilot 0.4 adds an exact-context supplier quote predictor, a procedure economics workbench and an append-only local supplier trial. The calculator reports expected/downside profit, full-package waste, staff/supplies/overhead, financing, cash reserve and a conditional package-price ceiling. Quote forecasts remain exploratory and require actual supplier history. See [SUPPLIER_PROCEDURE.md](SUPPLIER_PROCEDURE.md) for runnable examples, clinic CSV fields and prospective test instructions. [MODEL_RESEARCH.md](MODEL_RESEARCH.md) documents the CatBoost/LightGBM research order; neither is a trained or deployed model.

## Run now

From this repository:

```sh
python3 -m unittest discover -s tests -v
python3 -m drugtreasury --db demo.sqlite3 demo
```

The synthetic example purchases a $900 package, bills 10 units against a $120.123 per-unit benchmark, and receives $800 payer cash. It reports $301.23 benchmark contribution and **-$100.00 cash contribution**. The $200 patient responsibility is a receivable, not cash. All fixture identifiers and amounts are fictional.

For an isolated development environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m unittest discover -s tests -v
```

No database server, cloud account, API key, or paid subscription is needed. SQLite persists locally. GitHub Actions runs tests and the demo on Python 3.11 and 3.14.

## Official CMS imports

Download quarterly payment-limit and ASP NDC-HCPCS ZIP files from:
https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files

```sh
python3 -m drugtreasury --db reference.sqlite3 import-cms prices /path/to/prices.zip --start 2026-10-01 --end 2026-12-31 --origin https://www.cms.gov/files/zip/october-2026-medicare-part-b-payment-limit-files-final.zip
python3 -m drugtreasury --db reference.sqlite3 import-cms mappings /path/to/crosswalk.zip --start 2026-10-01 --end 2026-12-31 --origin https://www.cms.gov/files/zip/october-2026-ndc-hcpcs-crosswalk-final.zip
```

The ZIP adapter selects the accessible payment-limit CSV or **ASP** crosswalk CSV; it does not conflate AWP, OPPS, or PrEP files. Handles UTF-8/Windows-1252, preambles, numeric CPT codes, annual crosswalk headers and BILLUNITSPKG. It stores CSV SHA-256, source URL/member, effective interval and all rejected row contents/reasons. Output also reports archive SHA-256. Effective dates are explicit operator inputs and must match the source release.

Direct CSV input is also accepted and defaults to strict validation. Normalized columns: prices `hcpcs,payment_limit`; mappings `ndc,hcpcs,units_per_package`. ZIP ingestion quarantines invalid records visibly; it never substitutes a guessed price or NDC. Repeated identical imports are idempotent. Overlapping releases cause ambiguous lookups to fail unless a specific retained source ID is explicitly selected. Source evidence records that selection.

Live verification against October 2026 CMS downloads loaded **917 prices and 7,402 crosswalk rows**. One N/A payment limit (A9606) and one 12-digit NDC (J7331) were retained as rejected records. These exceptions are not usable numeric rates/mappings.

CMS file presence does not establish coverage. Payment limits are already published benchmark amounts: do not multiply them again by 1.06. The backend does not infer payer contracts, sequestration, coinsurance collection, or clinical suitability.

## Modules and accounting boundaries

- `drugtreasury/core.py`: decimal validation, NDC normalization, SQLite imports, append-only journal, invoice/835 ingestion, margin calculations.
- `drugtreasury/cms.py`: official ZIP member selection and import reports.
- `drugtreasury/__main__.py`: demo and import commands.
- `fixtures/`: synthetic invoice, price, mapping and 835 transaction.
- `tests/`: meaningful checks for arithmetic, cash vs receivable, waste, idempotency, conflicts, persistence, atomic rollback, immutable records, malformed data and source dates.

Money uses Decimal with half-up cent rounding at calculation boundaries. Fractional package allocation uses HCPCS billing units per purchased package, including consumed but unbilled waste. Package acquisition UOM must match the crosswalk's package UOM; invoice adapters must verify this before real use. Gross drug contribution excludes administration, overhead, financing and taxes.

Invoice postings debit inventory and credit accounts payable. Remittance postings debit payer cash, patient receivable and adjustment accounts and credit billed receivable. Explicit invoice-to-claim allocation now posts claim receivables/revenue and inventory consumption/COGS; quantity overdraw is rejected and cumulative rounding exhausts invoice cost exactly. Cash bank reconciliation, credit notes and journal reversal workflows are not implemented. Append-only triggers protect against application-level updates/deletes, not a database administrator.

835 parsing intentionally accepts only the documented synthetic ST/SE subset, one positive primary claim, service-level CAS, service date and REF*6R line identifiers. Full ISA/GS envelopes, production reconciliation, BPR/TRN, PLB, reversals, secondary claims and payer-specific variations are rejected. It is not a production EDI receiver. Postings are atomic across a transaction and conflicting duplicate identifiers fail.

## Repository and next integration

Target: https://github.com/HamzaHefzy/drugtreasury (private).

The connected GitHub app has write access. Local shell Git authentication is separate; if using the terminal, run `gh auth login --hostname github.com`, then `gh auth setup-git`. Never put tokens in source files.

Implemented next layers: effective-dated payer-contract assumptions, explicit source revision selection, authenticated local JSON API, payment deduplication across renamed sources, and exact shared purchasing allocation. Remaining integration work: production invoice/835 adapters using practice-approved samples, reversals, bank reconciliation and prospective pilot validation. No predictive risk score or proprietary advantage is claimed by this foundation.

## MarginGuard algorithm and market pilot

The quote-evaluation algorithm, outcome backtest, inventory allocation and CSV pilot intake are implemented. See [MARKET_TEST.md](MARKET_TEST.md) for the exact algorithm, public-data research results and practice export method.

```sh
python3 -m drugtreasury evaluate fixtures/market_case.json
python3 -m drugtreasury backtest fixtures/backtest.json
python3 -m drugtreasury pilot fixtures/pilot_cases.csv fixtures/pilot_quotes.csv data/public/synthetic-pilot --outcomes fixtures/pilot_outcomes.csv
```

Public research: 20 CMS quarters, 280 watchlist observations, and a 112-observation retrospective benchmark replay. These are real published benchmark data, not actual clinic margins. Quotes and collections in `fixtures/` remain synthetic. Files in `data/intake/` are blank pilot templates; put completed practice exports only in ignored `data/private/`.

Monitoring snapshots persist locally and suppress unchanged alerts:

```sh
python3 -m drugtreasury --db monitor.sqlite3 monitor initial fixtures/monitor_initial.json
python3 -m drugtreasury --db monitor.sqlite3 monitor changed fixtures/monitor_deteriorated.json
```

`evaluate-cms` evaluates a case against imported official service-quarter rates. JSON quote evaluations also support explicit financing scenarios. See `MARKET_TEST.md` for assumptions and boundaries.

## Contracts, shared purchasing and authenticated API

```sh
python3 -m drugtreasury plan-portfolio fixtures/portfolio.json
python3 -m drugtreasury showcase /tmp/drugtreasury-showcase
python3 -m drugtreasury compare-models data/public/cms_history.csv /tmp/drugtreasury-research
```

The planner covers every scheduled case or returns `manual_review`. It shares quote capacities, unopened inventory and a cash budget. Opened packages are dedicated to a single case and their excess units are fully costed as waste. Search is bounded; exhausted searches return `search_limit_reached`, never a false optimal result. Random small cases are checked against an independent exhaustive oracle.

Contracts preserve payer, code, effective interval, decision-time availability and source reference. `fixed_per_unit` and `cms_limit_multiplier` are explicit rate bases; separate payer/patient collection fractions generate base/downside cash scenarios. Missing evidence, overlapping unpinned contracts and inconsistent package units fail closed. These are supplied financial assumptions, not inferred coverage or benefit determinations.

For the persistent pilot API, set a random `DRUGTREASURY_API_TOKEN` of at least 32 ASCII characters in your environment, then run:

```sh
python3 -m drugtreasury --db data/private/pilot.sqlite3 serve --port 8000
```

Create the ignored `data/private/` directory first. Requests require `Authorization: Bearer ...`. The service binds only to loopback and rejects non-JSON, oversized, duplicate-key or invalid requests. `GET /v1/schema` exposes endpoint fields. [API.md](API.md) documents the routes and reproducible contract setup. This API remains a local pilot service, without production identity management or a production EDI receiver.

The ten-model CMS research tournament is **research only**. Its selection model missed 21 of 22 evaluation declines of at least 5%, despite a modest average-error improvement. These forecasts do not drive purchase eligibility. Known published rates and explicit collection assumptions drive the operational calculation.

## Payment outcomes and further algorithm development

The experimental collection-calibration layer now derives exact payer/code/unit base and downside ratios from completed episodes captured before each decision. It rejects sparse or mixed data, flags recent collection shifts, retains source hashes and exposes a forward evaluator with an explicit evaluation date. Later outcomes cannot alter earlier predictions. It remains `shadow_test_only`; no predictive savings are claimed. See [CALIBRATION.md](CALIBRATION.md) for the exact export method and runnable examples.

## Research implemented: price limits and dated funding

MarginGuard 1.1 computes the exact highest cent-denominated landed package price that satisfies both contribution floors and the purchase-cash limit, using the same inventory allocation and cent rounding as quote evaluation. The treatment worksheet shows this ceiling; quote results expose price headroom. Sixty seeded scenarios are compared with independent cent-by-cent enumeration. A favorable price still fails eligibility when supply, timing or source requirements fail.

```sh
python3 -m drugtreasury cash-calendar fixtures/cash_calendar.json
```

The new treasury model projects dated outstanding supplier obligations and base/downside collections. It shows first funding date, peak reserve shortfall, intraday exposure and amounts beyond the horizon. Its synthetic example needs no extra funding under base timing but $3,000 under delayed collections, despite a positive base closing cash balance. Forty randomized projections verify conservation and event-order invariance. The API exposes the same operation. Cash events are explicit practice inputs, not inferred from CMS prices or bank access.

## Purchasing that also fits dated cash availability

The exact planner now supports optional funding constraints **inside its allocation search**. It can select a more expensive quote with feasible payment terms when the cheapest supplier's bill comes due before cash is available. Base/downside receipt amounts come from the same per-case collection model; quote payment terms are explicit. The result includes a reconciled daily cash projection and respects the supplied reserve/committed-credit limits. See [FUNDED_PLANNING.md](FUNDED_PLANNING.md).

```sh
python3 -m drugtreasury plan-portfolio fixtures/funded_portfolio.json
```

This is available through both existing portfolio API routes, including contract-derived planning. It is a backend capability; no browser workflow or supplier ordering is added by this change.

## Purchase-review pilot

The pilot now starts with five simple case cards and one purchase decision at a time. Run `python3 -m drugtreasury web-demo`, or reproduce the engine with `python3 -m drugtreasury purchase-review fixtures/purchase_review.json`. The synthetic example identifies $670 of modeled purchase cash difference across three eligible alternatives and two cases requiring new quotes; verified realized savings remain $0. Its cash-planning screen runs the dated funding solver and responds to opening cash changes.

See [DEMO.md](DEMO.md) for the walkthrough, [PURCHASE_REVIEW_BUSINESS.md](PURCHASE_REVIEW_BUSINESS.md) for the evidence-based buyer/value experiment, and [FORECAST_RESEARCH.md](FORECAST_RESEARCH.md) for the new downside-warning results and limitations. Research does not set operational purchase assumptions.

## Pilot portal 0.3 and prospective test

Open the nine-section portal at `http://127.0.0.1:8765/#dashboard` after running `python3 -m drugtreasury web-demo`. Add/import comparable quotes, update planning stock, recalculate purchases, test dated funding, enter invoice outcomes and staff cost, check payment balances, prepare the clinic meeting, and inspect market evidence. The build version appears in the portal header. See [PORTAL.md](PORTAL.md), [CLINIC_CHECKLIST.md](CLINIC_CHECKLIST.md), and [PROSPECTIVE_TEST.md](PROSPECTIVE_TEST.md).

`python3 -m drugtreasury market-monitor` runs the actual CMS source check, preserving immutable original predictions and source vintages. `data/market/report.json` holds the public scorecard; `state.json` restores an empty registry from the retained public evidence. Initial November 3 records contain fourteen Q1 2027 predictions awaiting actual publication. The scheduled Codex check runs Fridays for ten runs. No real clinic data, private ledger, token or patient information is published in the portal.

## Persistent clinic workspace

Individual local accounts, separate clinic profiles, validated file staging, explicit atomic commits and saved financial reviews are available with `clinic-user` and `clinic-serve`. See [CLINIC_WORKSPACES.md](CLINIC_WORKSPACES.md) for setup, supported formats and the production deployment boundary. The hosted public demo does not receive clinic uploads.
