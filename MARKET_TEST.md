# MarginGuard: run the first market test

## What exists now

MarginGuard v1 compares quotes for the exact NDC already selected by a physician. It does not choose therapies. It calculates units needed after available inventory, rounds purchases up to whole packages, separates purchase cash from consumed inventory cost, and evaluates base and downside net collections. Expired quotes, future quotes, late delivery, inadequate supply, capital limits and insufficient contribution produce explicit reasons for exclusion. It selects the eligible quote with the lowest consumed cost, then purchase cash, then quote ID. If none qualifies, it returns manual review.

Net collectible revenue is an explicit practice input. CMS rates are benchmarks, not assumed cash. No invented loss probabilities, automatic rebate assumptions, or guaranteed savings.

Run the synthetic evaluation and backtest:

```sh
python3 -m drugtreasury evaluate fixtures/market_case.json
python3 -m drugtreasury backtest fixtures/backtest.json
python3 -m drugtreasury pilot fixtures/pilot_cases.csv fixtures/pilot_quotes.csv data/public/synthetic-pilot --outcomes fixtures/pilot_outcomes.csv
```

The three synthetic outcomes demonstrate the pipeline; their metrics do not establish performance in the market.

## Public data already obtained

We downloaded 20 official CMS quarters, January 2022 through October 2026, and extracted 280 observations across 14 codes in the explicit rheumatology watchlist. See `data/public/cms_history.csv` and source URLs/hashes in `data/public/sources.json`.

A fixed forecast rule uses half the median of the last four quarterly returns. A downside scenario uses the empirical 20th-percentile return from up to eight previous changes, bounded at no increase. It requires at least eight contiguous quarters and unchanged dosage descriptors. This is a benchmark forecast, not a learned probability of practice loss.

The retrospective 2025–2026 replay scored 112 observations: model MAPE 7.3149%, versus 7.6381% for no change; downside scenario breached in 21.43% of observations. The improvement is small. No statistical significance or clinic savings claim is established. Downloaded historical files contain subsequent revisions; original publication vintages are not reconstructed. Thus these results are **revised-history research**, not a point-in-time trading-style backtest. No parameter search was performed against these observations. Keep future evaluation frozen rather than tuning until the same test looks good.

Rebuild with HTTPS certificate verification enabled:

```sh
python3 scripts/download_cms_history.py
python3 -m drugtreasury public-research data/raw/cms/download-manifest.json data/public
```

CMS page: https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files

We also queried 12 brand names in the official 2026 NADAC dataset. Five returned records: Orencia, Actemra, Cimzia, Remicade and Simponi; seven returned none. Exact-NDC joins to the October ASP crosswalk yielded 158 weekly records across five NDCs. Most are self-injected formulations. Remicade's matched records end in March 2026. Do not treat these as current supplier offers or infer that a crosswalk match proves coverage. Pricing units (EA/ML) must be reconciled independently to package quantities before any cost comparison. Raw matched records and query URLs/hashes are preserved in `data/public/nadac_matched.json` and `nadac-search-manifest.json`.

NADAC dataset: https://data.medicaid.gov/dataset/fbb83258-11c7-47f5-8b18-5f8e79f7e704
NADAC methodology: https://www.medicaid.gov/sites/default/files/2024-03/nadacmethodology.pdf

Other sources researched:

| Source | Useful for | Why it cannot replace practice exports |
| --- | --- | --- |
| CMS Part B spending and discarded-unit files | National utilization, spending and waste context | Aggregate claims spending is not this clinic's collections or acquisition cost |
| NADAC | Public retail-pharmacy survey invoice benchmarks | Limited infusion coverage; UOM and formulation mismatches; not clinic contract pricing |
| VA Federal Supply Schedule/NAC catalog | Federal contract comparison prices | Eligibility and contract terms differ from independent practices |
| California HCAI price transparency | Manufacturer WAC list-price changes | WAC excludes concessions and is not a landed purchase quote |
| HRSA 340B pricing | Eligible covered-entity price verification | Restricted pricing access; cannot substitute for an independent practice's price |
| McKesson/Cencora portals | Actual authorized customer quotes and invoices | Account access and practice-specific contracts are required |

Sources:
- https://www.cms.gov/data-research/statistics-trends-and-reports/cms-drug-spending
- https://department.va.gov/procurement-acquisition-and-logistics/national-acquisition-center/federal-supply-schedule-service/
- https://hcai.ca.gov/visualizations/prescription-drug-cost-transparency-public-reporting/
- https://www.hhs.gov/sites/default/files/hrsa-340b-opais-qtr2-2021-hrsa739861.pdf
- https://www.mckesson.com/logins/
- https://www.cencora.com/help

## Exact method to collect the missing practice data

Start with one independent rheumatology practice's administrator or revenue-cycle manager. Ask for a small shadow pilot: 30 completed drug claim lines for 2–3 products with reconciled final collections, plus upcoming quote snapshots for those same products. Thirty is an operational starting sample, not a statistically sufficient efficacy study. Continue care and purchasing through their existing process while recording our decisions.

1. **Purchasing export:** the administrator signs into their existing distributor account, opens invoice/order history and exports CSV or Excel for the selected drugs. Request NDC, invoice line reference, quantity, package UOM, invoice date, unit/package price, freight, credits, and realized rebates. Separately capture quotes with date, expiration, delivery availability and quoted package quantity. An old invoice is not evidence that an alternative supplier offered a price on that date.
2. **Billing export:** the billing manager exports drug claim lines from their practice-management system, plus payment/adjustment detail from their clearinghouse. Request a local case key, HCPCS, billed units, service date, billed charge, payer collections, patient collections, adjustments, payment dates, outstanding balance and final-status flag. Export only drug lines; exclude administration fees. They should link each claim line to the invoice/inventory lot and include consumed/discarded units.
3. **Remove identity fields:** the practice prepares the export before transfer. Omit patient names, DOB, addresses, member IDs, MRNs, chart notes, bank information and portal credentials. Use a newly generated case ID shared across the files; keep any identity lookup at the practice. Exact dates and linked transaction data may remain sensitive: have the practice approve the transfer method and access, and use an approved secure channel. Do not post real exports to GitHub.
4. **Fill the three CSV templates** in `data/intake/`. Keep completed files in ignored `data/private/`. A CSV can be filled using the institution's preferred spreadsheet software. The importer requires the provided exact headers and joins by case ID. No patient identifier is required.
5. **Run decisions, then score completed outcomes:**

```sh
python3 -m drugtreasury pilot data/private/cases.csv data/private/quotes.csv data/private/results
python3 -m drugtreasury pilot data/private/cases.csv data/private/quotes.csv data/private/results --outcomes data/private/outcomes.csv
```

For upcoming cases, save the input files and decisions before purchase, with the capture timestamp and source exports kept by the practice. Never replace these with information learned after treatment. The backtest checks quote dates but cannot independently verify when a contract assumption or source export became known.

## Template field meanings

`cases.csv`: one row per treatment line. `billable_units` and `consumed_units` are HCPCS units; consumed includes discarded inventory. `units_per_package` refers to the exact purchased package. Available inventory excludes stock already reserved for other treatments, expired stock and unusable leftovers. `inventory_cost_per_unit` is its recorded acquisition cost. `net_collectible_per_unit` is expected drug-only cash after payer terms, adjustments and expected patient collection; the downside input is a separate explicit scenario. `minimum_contribution` and `capital_limit` are practice-chosen policy values. Dollar values are decimal numbers without currency symbols.

`quotes.csv`: one or more rows per case, with quote ID and supplier, exact same NDC/package UOM, known quote dates, delivery date, available package quantity and landed acquisition price per package. Quotes must be obtainable by that practice. Use no speculative rebates. The current algorithm compares one supplier at a time and does not optimize split orders across suppliers or reserve stock across multiple cases; supply and inventory availability must be exclusive for each case.

`outcomes.csv`: actual consumed inventory cost including waste, final collected payer plus patient drug revenue, selected quote ID, final reconciliation date and `collections_complete=true`. Outstanding patient responsibility is not cash. `cms_payment_limit` is the applicable published per-unit rate, retained only for the baseline comparison. Actual savings against an unchosen supplier cannot be established from one observed purchase.

## Pilot assessment

Measure data join completeness, rejected records, forecast absolute margin error versus the CMS-only baseline, underwater precision/recall, reasons for abstention, and prospective quote availability. Manually verify every negative-margin flag and the first ten allocations. Report unmatched/incomplete cases separately. Outcome validation uses only cases marked fully collected; that selection can bias results, so also track the excluded population and time outstanding. Do not claim a demonstrated advantage from the public benchmark replay or synthetic pilot. Validate on a separate practice or later untouched period before claiming generalization.

## Published-rate evaluation, financing and monitoring

`evaluate-cms` obtains the service-quarter benchmark and exact package conversion from the ledger, checks operator-supplied publication dates against the decision date, and records the source hashes in the decision. Publication dates must be verified against the source release by the operator; the importer does not infer them from the effective quarter. Base and downside collection fractions are explicit scenarios, never inferred Medicare payment rules.

```sh
python3 -m drugtreasury --db reference.sqlite3 evaluate-cms fixtures/cms_demo_case.json
```

The CMS demonstration uses a real NDC/rate and **fictional supplier quotes and collection assumptions**. It is one-package economics, not a clinical treatment dose.

Optional JSON fields `annual_cost_of_capital`, `base_capital_days` and `downside_capital_days` must be supplied together. The financing rate is a decimal fraction; capital days measure the period that new-purchase cash is financed. Financing cost is purchase outlay times annual rate times days/365, rounded to cents. The minimum-contribution eligibility rule then applies after financing. Gross drug contribution and financing-adjusted economic contribution are both shown. Omitted financing fields mean financing is excluded, not that the practice has zero capital cost. These optional fields are supported in JSON; the initial CSV intake uses gross contribution.

The persistent monitor records input hashes and full decisions, flags newly unsafe cases, changed risk reasons, material economic-contribution deterioration and cleared risk, and suppresses unchanged alerts and repeated run IDs. There is no automatic order placement or external notification.

```sh
python3 -m drugtreasury --db monitor.sqlite3 monitor initial fixtures/monitor_initial.json
python3 -m drugtreasury --db monitor.sqlite3 monitor changed fixtures/monitor_deteriorated.json
```

Empirical frequency in the public 14-code watchlist: 265 of 266 same-dosage quarterly transitions changed; 208 changed by at least 1% in absolute terms; 62 declined at least 5%; 31 declined at least 10%. These are reimbursement limits, not measured acquisition prices. Full counts are in `data/public/price_change_frequency.json`.

Already-unsafe cases remain visible: the monitor shows the least-cost obtainable quote for review without recommending its purchase, retains its negative contribution, and emits a fresh alert when that loss deteriorates materially. Quote IDs with no obtainable supply remain unmatched rather than receiving invented cost estimates.

## v0.2 working product and additional validation

The browser workspace now supports editable per-treatment decisions, complete shared-supply purchase planning, invoice-to-cash explanation and inspectable research evidence. Its deployed build executes the backend Python source via Pyodide. Local `web-demo` executes that source directly. Practice assumptions remain synthetic.

The exact bounded planner adds finite supply, unopened inventory lots, arrival/expiry dates, a shared purchase-cash budget and per-case base/downside floors. Whole opened packages are dedicated to one case and fully costed, including waste. It returns no complete recommendation when cases cannot all be covered or its search bound is reached. Small randomized problems are compared with an independent exhaustive oracle.

Effective-dated payer contracts now separate allowed amounts from payer/patient collection fractions and retain decision-time source evidence. They do not establish eligibility, prior authorization, deductible status or guaranteed collections. The ledger also prevents duplicate cash posting when the same primary remittance is renamed.

A ten-model chronological tournament records 2024 selection and 2025–2026 evaluation. The selected half-median-return model missed **21 of 22 declines of at least 5%**. Its modest MAPE advantage is insufficient for an operational loss-warning model. No forecasting candidate drives current purchase decisions. Revised publication vintages and prior dataset exploration prevent an independent prospective accuracy claim. See `data/public/model_tournament.json` for all candidates, drop precision/recall and source/code hashes.

## Collection model to test next

`CALIBRATION.md` documents the new empirical payer/code/unit model, source-availability and completion cutoffs, recent-shift review, and forward replay against a captured practice baseline. It is shadow-only. The synthetic three-case evaluation intentionally shows a missed loss and an outcome below its downside scenario. Success on average error alone does not demonstrate an effective loss-warning product. Capture the full prospective case cohort and retain unavailable outcomes in reported counts.

## Additional product hypotheses now executable

Supplier-price ceilings and dated funding calculations are implemented. The ceiling uses a monotone search over cent-denominated offers and the actual rounded evaluator; it is tested against independent exhaustive price enumeration. The funding calendar distinguishes economic contribution from the timing of outstanding supplier obligations and remaining collections, including same-day debit-before-credit exposure and delayed receipts. Both are concrete workflows for prospective practice interviews and pilots. Neither feature is claimed to be exclusive or to establish verified savings.

## Dated funding now participates in purchasing search

The optional funded portfolio mode evaluates payment timing while searching, rather than finding the cheapest allocation and rejecting it afterward. Every complete selected plan must preserve the supplied reserve within committed funding capacity under both base and downside receipt scenarios, including debit-before-credit ordering on the same date. All usable quote due dates and planned downside receipt dates must fit the funding horizon. Expected cash is derived from the same case rates as the margin test; contract-derived planning retains its rate evidence.

The implementation is checked against independent exhaustive enumeration of 100 small funding problems, plus fixed timing, reserve, credit, stock, contract and API cases. The synthetic $100-upfront versus $110-deferred example demonstrates feasibility selection, not market savings. See FUNDED_PLANNING.md for assumptions, caller responsibilities and the exact schema.
