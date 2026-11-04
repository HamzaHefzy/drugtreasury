# Supplier quotes and procedure economics — pilot 0.4

The two new workbenches answer different questions: what an exact supplier might quote at a future purchase date, and whether a physician-selected infusion meets explicit profit and cash assumptions. Practice inputs and quote history in this repository are synthetic. Neither tool has demonstrated a market edge or verified a practice's actual profit.

## Run the working examples

```sh
python3 -m drugtreasury supplier-forecast fixtures/supplier_forecast.json
python3 -m drugtreasury supplier-forecast fixtures/supplier_forecast.json --history fixtures/supplier_history.csv
python3 -m drugtreasury procedure-estimate fixtures/procedure.json
python3 -m drugtreasury web-demo --port 8765
```

Open `http://127.0.0.1:8765/#procedure` or `#supplier`. The hosted pilot executes the same Python financial source. Browser exports are editable drafts, not server-frozen prospective records. Public CMS monitoring is a separate experiment about reimbursement benchmarks, not a feed of supplier acquisition quotes.

## Supplier history: exact method for the clinic

Ask the purchasing manager for 6–12 months of historical supplier quote exports for the first selected drugs. Do not ask for patient records. Each row describes one quote the practice actually received, not a CMS limit, WAC, advertised price or an inferred invoice price. Keep invoices separately to measure execution and landed-cost differences.

Use `data/intake/supplier_history_template.csv`, with these columns in this exact order:

```text
observation_id,observed_on,available_at,supplier_id,site_id,contract_id,ndc,units_per_package,package_uom,currency,min_packages,max_packages,landed_price_per_package,source_reference,data_type
```

- `observation_id`: stable unique source quote/line identifier. A correction needs a new ID; an identical repeated import adds no observation.
- `observed_on`: quote date, `YYYY-MM-DD`. `available_at`: when the practice possessed the quote, ISO timestamp with timezone, such as `2026-11-03T09:05:00-05:00`. Retain original evidence rather than inventing historic receipt times.
- `supplier_id,site_id,contract_id`: exact purchasing context. A change creates a separate history. These may be consistent local aliases.
- `ndc`: exact 11-digit or unambiguous segmented NDC. `units_per_package`: verified billing-unit conversion; `package_uom`: exact package form. Do not mix vial and carton offers.
- `currency`: `USD`. `min_packages,max_packages`: whole-package volume tier. Requested packages must be inside this exact tier; differently tiered offers are not pooled.
- `landed_price_per_package`: positive decimal string in dollars, normalized to cents, including guaranteed freight/fees and immediate discounts under the same terms. Conditional rebates, credit terms and changed eligibility must not be silently treated as the same guaranteed cash price.
- `source_reference`: local quote/export reference. `data_type`: `real` or `synthetic`, never mixed within a model cohort.

Save private files under ignored `data/private/`, in a clinic-approved local environment. Replace `context`, `packages`, `decision_at` and `target_date` in a copy of the example JSON to match the actual purchasing situation. Set its `observations` to an empty list and supply the clinic CSV through `--history`. Do not commit commercial quote history or credentials to GitHub. No patient identifiers or patient-linked schedule is needed for this supplier model.

## Algorithm and evidence boundaries

The predictor uses the exact supplier/site/contract/NDC/package/currency/quantity-tier cohort. It retains only observations known at the decision timestamp, one latest-known quote per UTC observation day, with a 365-day lookback. It requires eight distinct quoting days, a latest quote no older than 30 days, and a purchase horizon of 1–30 calendar days. Insufficient or stale history returns no price.

Three fixed methods are available: `last_quote`, `median_5`, and `damped_robust_trend`. The trend takes the median pairwise daily price slope over the last eight quotes, multiplies that slope by one half, and projects from the latest price to the target date. Prices remain positive. These are transparent candidate rules, not a claim that trend extrapolation is the winning model.

The retrospective comparison recreates each origin using only information available then, at most one origin per UTC knowledge day. Historical origins with stale history are excluded rather than scored as forecasts that the current model would have withheld. Targets are the exact requested number of days after that origin's knowledge date. Only actual quotes on that exact target date are scored; there is no forward filling or nearest-date substitution. The first received target quote is retained for scoring, with later information available only to later origins. Twelve matching historical residuals are needed for a descriptive nearest-rank 10th/90th percentile residual range, expanded to contain the point estimate. This range has no promised coverage under market shifts. Every forecast remains a shadow estimate; it does not establish an obtainable offer, stock, delivery or contract eligibility.

The fictional 36-week example supplies 28 seven-day walk-forward outcomes. The initial trend MAE is **$0.98 per package**, versus **$0.96** for carrying the last quote forward. It has not beaten that baseline. Changing models after seeing results requires a new independent test. Chronological validation avoids training on future observations; [scikit-learn's time-series validation documentation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) explains that rationale. This implementation uses Python's standard library, not scikit-learn.

## Procedure estimator

Supply the chosen drug's exact NDC, required units and package conversion, usable stock and its recorded cost, count date and source reference, a current firm quote or a reproducible supplier forecast, net drug and administration collections in both scenarios, staff minutes and loaded hourly cost, supplies, other variable cost, allocated overhead, annual financing rate, cash-gap days, available cash, reserve and minimum profit. Include source references. The input schema is shown in `fixtures/procedure.json`; monetary inputs are decimal strings.

The engine purchases whole packages after usable stock. It charges the full package cost, including unused units, to this procedure; no future reuse is assumed. Existing stock still has acquisition cost. A documented stock-only case does not need a new purchase quote. It reports direct contribution after staff, supplies, other variable costs and acquisition financing, then deducts allocated overhead to show fully loaded profit. Allocated fixed cost does not become avoidable solely because it appears in this calculation.

Net collections are supplied assumptions, not billed charges or automatic CMS reimbursement. Administration cash must be supported by the practice's payer contract, coding and coverage review. [CMS-hosted contractor infusion guidance](https://www.cms.gov/medicare-coverage-database/view/article.aspx?articleId=53778) illustrates why administration billing requires that context; it is not a universal rule for every payer or jurisdiction. This tool does not choose codes or determine clinical appropriateness, authorization or coverage.

The cash screen conservatively assumes acquisition and direct operating costs are paid before any collections, plus the required reserve. It is not a bank balance or a dated liquidity forecast. Use the existing cash planner for supplier terms and dated obligations. Financing is charged on new acquisition cash for the supplied gap days; existing-stock carrying cost must be included in other costs if relevant.

With the fictional Ruxience inputs, a $45 package quote yields **$130.80 expected fully loaded profit** and **$7.48 downside profit**. The conditional cent-exact maximum locked package price is **$45.73**; $45.74 fails the downside floor. At $46, downside profit is **-$2.71**. All of these results depend on the fictional collections and cost inputs.

Firm-quote checks include matching NDC/package, decision-date validity, a promised delivery date between the decision and service dates, and adequate quantity. A predicted price uses its point estimate in the base case and its upper residual range in the downside case. A missing range produces `needs_price_evidence`, not a zero cost. Forecast timing, quantity and evidence type must match the procedure. A forecast-based procedure stays exploratory even if all arithmetic checks pass. No response grants clinical or purchasing approval.

## Prospective supplier trial, beginning with real data

This local trial complements the existing public CMS experiment. It does not automatically obtain private supplier quotes. Agree on the method, exact cohort, fixed horizon and review cadence before observing target outcomes; continue collecting all comparable quotes, including unfavorable outcomes and unavailable target dates.

```sh
# Build a request with current history and a genuinely future target date.
# This flag explicitly sets the forecast decision timestamp to the current UTC time.
python3 -m drugtreasury --db data/private/supplier-trial.sqlite3 freeze-supplier data/private/forecast-request.json --decision-now

# On/after the target date, record the first comparable received quote.
# actual-quote.json is one row with the supplier-history fields above.
python3 -m drugtreasury --db data/private/supplier-trial.sqlite3 record-supplier-outcome PREDICTION_ID data/private/actual-quote.json
python3 -m drugtreasury --db data/private/supplier-trial.sqlite3 supplier-trial-report
```

`freeze-supplier` expects observations embedded in the request JSON. The research `--history` option does not itself create a frozen record. The freeze records its original request/result, training hash, model version and source-derived protocol. The decision timestamp must be within five minutes of the local clock, and the target must still be in the future. Unavailable future records are rejected. The first freeze per protocol/cohort/quantity/decision-day/target is retained, including when later inputs change that day.

The first received exact-context quote on the exact target date is the primary outcome. Replays are idempotent. Later distinct quotes/corrections remain appended and cannot replace the first scored outcome. Wrong dates, contexts and real/synthetic mixtures are rejected. Reports keep protocols, cohorts, quantities, horizons and evidence types separate and compare model MAE with the frozen last-quote baseline. They also retain underquote/range-breach outcomes and missing targets. These are locally entered records, not supplier-verified data or independently attested timestamps; SQLite immutability is not protection against an administrator altering the file.

The current public CMS heartbeat cannot validate this supplier model. Once the clinic supplies a reliable quote export and update process, the private trial can freeze forecasts before subsequent quotes are received. A forecast accuracy win alone is insufficient: the clinic pilot must also measure obtainable offers, actual executed landed cost, stockouts/delivery, buyer effort and collected procedure outcomes.

