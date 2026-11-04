# Supplier quote models: research and test order

Research date: November 3, 2026. This is a benchmark recommendation, not a claim that a trained model predicts actual clinic quotes. DrugTreasury currently implements last-known quote, median-of-five and damped robust trend, chronological comparisons and a local prospective registry. CatBoost and LightGBM have not been trained or deployed. There is no real supplier training history in the pilot.

## The first ML challenger: pooled CatBoost

Test a pooled model of future price change relative to the latest actual quote, using supplier, site, contract, exact NDC, package, quantity tier, forecast horizon, quote age, recent price changes and purchasing terms that were known at the origin. Native categorical handling makes CatBoost a plausible candidate for this structure. Its original work addresses categorical target leakage, but this does not remove the need for correct dataset construction and external temporal evaluation. [Original CatBoost paper](https://papers.nips.cc/paper_files/paper/2018/file/14491b756b3a51daac41c24863285549-Paper.pdf)

Sort records by the time the practice possessed the information. Evaluate `has_time=True`, which preserves input ordering in the relevant categorical transformation and tree-selection stages; the default allows permutations. Separately enforce chronological training/validation cutoffs. [CatBoost training parameters](https://catboost.ai/docs/en/references/training-parameters/common#has_time)

A simple regularized pooled regression should precede or accompany CatBoost. It establishes whether pooling creates any measurable value before adding a more complex estimator. Do not encode NDC as a continuous integer or let a predicted price authorize a different clinical product.

## Second challenger: LightGBM quantile

LightGBM supports quantile objectives. Test central and upper acquisition-cost estimates separately, with explicit categorical encoding and limits on complexity. A predicted upper quantile is not automatically a calibrated safety bound. Check cost exceedance and range width on unseen dates and contracts. [Official LightGBM parameters](https://lightgbm.readthedocs.io/en/stable/Parameters.html)

If actual quotes mostly remain unchanged and occasionally jump at renewals, compare a two-stage model: probability of a price change, followed by the conditional size of a change. This is a hypothesis to test against the simpler baselines, not an observed property of our synthetic history. Known contractual future prices should be treated as known terms instead of forecast targets.

Neural and foundation time-series models are later candidates. We currently lack the breadth, density and independent outcomes needed to justify their additional complexity. No model is a defensible winner until it beats the last-quote baseline on real, prospective evidence and improves a practical purchasing or planning decision.

## Validation protocol

1. Preserve received/available timestamps for quote sheets, contract amendments, fees, availability and rebates. Both training features and training labels must have arrived before each training cutoff.
2. Use calendar-window rolling origins for agreed 1-, 7-, 14- and 30-day horizons. Tune on earlier windows, reserve an untouched final period, then freeze prospective predictions. Separate existing-cohort performance from completely held-out clinics or contracts.
3. Deduplicate copied quote sheets and link revisions. Keep overlapping horizons and correlated quotes from being presented as independent observations.
4. Keep package/contract/quantity/currency matching exact for the current operational interface. A pooled research model may learn across cohorts, but its forecasts must still target a specified exact purchasing context.
5. Require an actual comparable quote on the exact target date, or record that outcome as missing. Arrange target-day collection prospectively even when the practice does not buy. Never use carried-forward prices as observed outcomes or silently score the next convenient quote.

Ordinary row-count time-series splits assume equally spaced observations when comparing fold duration; irregular quote histories need explicit calendar windows. [scikit-learn TimeSeriesSplit documentation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)

## Score the decision, as well as the forecast

- Dollar MAE per package and quantity-weighted acquisition error; relative error where meaningful.
- Dollars of underestimated cost, including the frequency and size of severe underestimates.
- Upper-estimate exceedance and interval width by supplier, NDC, contract and horizon.
- A financial false pass: forecast-based procedure profit cleared the configured threshold, but the actual comparable acquisition price would have breached it. This is a financial planning result, not a care-eligibility decision.
- False warnings, abstentions and excessive caution, plus review time and obtainable offers.
- Actual executed landed cost, delivery/stockout outcomes and collected procedure economics, after buyer effort and fees. A lower forecast error alone does not establish customer savings.

## Uncertainty

The current 10th/90th historical residual range is descriptive. It is not conformalized quantile regression and does not promise 90% coverage. Conformalized quantile regression is a later benchmark when enough held-out examples exist, but the standard finite-sample coverage result depends on exchangeability. Contract changes and market shocks complicate that interpretation. [Original CQR paper](https://papers.neurips.cc/paper/8613-conformalized-quantile-regression.pdf)

Adaptive conformal inference can update uncertainty as new outcomes arrive. Its long-run coverage framework is not a guarantee for every individual drug/contract or the first observations after a jump. [Original adaptive conformal inference paper](https://arxiv.org/abs/2106.00170)

## Data to request now

Start with one practice, three to five high-spend products and every relevant supplier. Obtain an initial example export, then aim for 6–12 months of complete quote history; 12–24 months that includes renewals is preferable where available. These are collection targets, not statistical sample guarantees.

Ask for all received quotes, unchanged/rejected offers and source files; issued, received, effective and expiry times; supplier/site/contract; exact NDC/package/quantity tier; landed price components; availability and delivery; contract versions and amendment receipt dates; orders, invoices, credits and earned rebates. Keep quote prediction and realized invoice cost as separate targets. For procedure economics, obtain net drug and administration collections, loaded staff time, supplies, variable costs, explicit overhead allocation, inventory cost, cash constraints and payment terms through the clinic's approved local process.

The exact meeting checklist and CSV fields are in [CLINIC_MEETING_BRIEF.md](CLINIC_MEETING_BRIEF.md), [CLINIC_CHECKLIST.md](CLINIC_CHECKLIST.md) and [SUPPLIER_PROCEDURE.md](SUPPLIER_PROCEDURE.md). Supplier history does not require patient records. Patient-linked claim and payment matching remains under clinic control.

The most direct early value to test is a supportable acquisition-price ceiling and a current quote that crosses it. Future-price prediction is an additional hypothesis requiring its own data and prospective comparison.

