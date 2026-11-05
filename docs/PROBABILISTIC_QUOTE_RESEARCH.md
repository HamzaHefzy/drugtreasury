# Probabilistic quote research

Implemented November 5, 2026. This is executable supplier-quote research, not a claim of a market-winning model. All ordering eligibility, dated firm quotes, funding limits and treatment contribution calculations remain separate deterministic operations.

## What runs

Install `requirements-ml.txt` into an isolated Python environment. The standard backend still does not require scikit-learn. Use the supplier history schema from `SUPPLIER_PROCEDURE.md`, set `method` to `probabilistic_tournament`, and run:

```sh
python scripts/research_probabilistic_quotes.py work/probabilistic-stress
python -m drugtreasury supplier-probabilistic-research work/probabilistic-stress/example-request.json
# For authorized actual quotes, use a private request path instead of the synthetic example.
python -m unittest discover -s tests -p test_quote_probabilistic.py -v
```

Authenticated local API: `POST /v1/supplier-probabilistic-research` with `{"request":...}`. Missing optional ML dependencies return 503; insufficient evidence returns an explicit abstention. This is not a hosted portal endpoint. The command does not persist requests, publish data, load pickled models or contact external inference services. Saved research outputs may contain confidential quote information: keep real outputs private.

Nine actual fitted/computed candidates:

| Candidate | Contribution | Limitation |
| --- | --- | --- |
| Last observed quote | Mandatory no-change comparator | Does not predict a shock |
| Recent elapsed-day drift | Simple local trend comparator | Extrapolation can fail |
| Regularized ridge | Stable linear return relation | Fixed coefficients can miss regimes |
| Bayesian ridge | Parameter/noise uncertainty under a Gaussian model | Posterior assumptions can be wrong |
| Gaussian process | Nonlinear Bayesian predictive mean/spread | Standardized Matérn 1.5 + white-noise fixed kernel, no hyperparameter optimization; cubic scaling |
| Random forest spread | Nonlinear ensemble and tree-dispersion envelope | Tree spread is not a predictive distribution; conformal correction remains necessary |
| Absolute-loss histogram boosting | Robust nonlinear point model | No raw distributional uncertainty |
| Quantile histogram boosting | Conditional 5/50/95% quantiles | Can cross or become miscalibrated after shift |
| Regularized linear quantiles | Extrapolating quantile regression | Linear assumptions and extrapolation risk |

All operate on log future-price/last-price returns, not CMS payment rates. Features use only received quote history: last log price, horizon, quote age, recent changes, elapsed-day drift, volatility and largest recent move. Scaling is fitted on training data only. No cross-clinic, cross-contract, cross-supplier, package, currency or quantity-tier validation is inherited. Real and synthetic observations cannot be pooled.

## Evaluation protocol

Whole UTC origin days are partitioned 50/20/15/15 into fitting, model selection, interval calibration and held-out evaluation. Labels must have arrived strictly before the next block begins; delayed labels are purged at all three boundaries. Minimum exact-context counts are 60/20/20/20 after purging. Exact target-day first-received outcomes are required; missing dates are not silently interpolated, carried forward or replaced with the next available quote. Historical origins follow the existing daily final-receipt convention; they are not a reconstruction of a clinic's actual purchasing decisions.

Candidate selection minimizes the weighted interval/median score on the selection block in log-return space, with the declared candidate order (baseline first) resolving exact ties. Point candidates receive a train-only empirical residual envelope before selection, so a zero-width baseline is not unfairly penalized against a native distribution model. These are preliminary fitted tails; independent conformal calibration follows selection. No candidate, hyperparameter or alert threshold is chosen from calibration or evaluation accuracy. The test leaderboard is diagnostic, not permission to choose the best test row.

For each candidate, an independent nonnegative conformalized-quantile correction uses the finite-sample `ceil((n+1)*0.9)` order statistic, without interpolation. Base quantile crossings are sorted before scoring. Currency intervals round outward. The 90% label is nominal: serial dependence, changing quote availability and regime shifts invalidate a blanket exchangeability-based coverage claim. Results report dollar MAE, observed coverage, interval width and Winkler interval score so a uselessly wide interval cannot masquerade as accurate.

The separate predeclared guarded policy detects training-feature support violations using training ranges expanded by three interquartile ranges (minimum spread 1e-6). It falls back to the last quote for historical research and updates a 60-score rolling conformal window **only after an outcome has arrived**. Current out-of-support requests return no forecast interval or decline probability; the last known price remains a reference. This is a heuristic support gate, not comprehensive drift detection. Both raw candidate failures and guarded results remain visible. The guarded policy was developed after inspecting the first synthetic stress failures; its reported results are development evidence, not an untouched confirmation experiment.

A reproducible paired circular-block bootstrap summarizes last-quote versus guarded-policy absolute-error differences, using 500 resamples and blocks of max(7, horizon) observations. It does not select or approve a model. Small samples, irregular spacing, nonstationarity and overlapping horizons weaken inference; the diagnostic is not an independent confidence certificate.

## Large-decline probabilities and false alarms

The event is an exact-context supplier quote falling at least 5% relative to its last known price by the requested target day. This is **different from the earlier CMS benchmark decline experiment**; do not claim its 19/22 recall or 53 false alarms have been fixed by these supplier experiments.

Three event-model candidates are fitted on training data: a Beta(1,1)-smoothed constant event rate, regularized logistic regression and histogram gradient-boosted classification. Select using selection-block Brier score, then fit a separate sigmoid calibrator on the calibration block. At least five events and five non-events are required in each of fitting, selection and calibration; otherwise no probability is supplied. Five is an implementation floor, not proof of adequate statistical power.

Evaluation reports Brier score, log loss, reliability-bin counts and true alarms/false alarms/misses at fixed 20%, 50% and 80% probability thresholds. Thresholds are not tuned on held-out outcomes. There are no automatic warnings or orders. A clinic-specific warning policy needs explicit costs for false alarms, missed declines, staff review and delayed purchasing, then a separately locked prospective evaluation. Sparse events, class imbalance and out-of-support inputs can require abstention.

## Evidence and next model decisions

The ML GitHub workflow uploads the synthetic suite reports as a 14-day build artifact, separate from private clinic data. The reproducible suite contains seven synthetic mechanisms at 1- and 7-day horizons: flat prices, stationary noise, gradual drift, recurring discounts, volatility shifts, an unanticipated step and sparse missing target dates. It records all nine candidates, exact split/outcome IDs, source hashes and Python/scikit-learn versions. No current supplier quote dataset or clinic acquisition-cost benchmark has been obtained through this work. Public CMS reimbursement series cannot fill that gap.

The initial raw models failed severely after the unanticipated step. The support/rolling policy reduced extrapolation, but nominal coverage still failed in several regimes. That is a finding, not something to remove by relabeling the test. No global winner or production promotion is justified. Retain the strongest baseline and demand a new locked-data comparison before expanding scope.

More expensive options remain candidates when their assumptions/data fit: pooled hierarchical Bayesian supplier/site effects require explicit data-sharing authorization and sufficient linked cohorts; CatBoost/LightGBM can help pooled categorical tabular histories; state-space/changepoint models merit testing on dense real sequences; NGBoost or deep/foundation time-series models need their own leakage-controlled benchmark and dependency/runtime review. None is ruled out for effort. Their priority depends on measured residual failures and the actual quote cadence, not the model's novelty. A model cannot observe an undisclosed supplier contract or foresee an unannounced price change without relevant information.

Needed clinic data: timestamped firm quotes (including unpurchased alternatives), receipt timestamps, exact NDC/package/unit/currency/tier, supplier/site/contract IDs, all landed fees, revisions, expiration/availability, and subsequently received exact-comparable quotes. For financial value, add purchase invoices, payer contract terms, collections, service/payment dates and staff effort. Freeze the request/model/protocol before receiving target outcomes. The existing `freeze-ml-quote`, `record-ml-quote-outcome` and `ml-quote-trial-report` commands now support this method with separate source-hashed protocol groups. No actual future clinic outcomes have yet been recorded by this work. The synthetic historical example is deliberately not eligible for a live freeze today.

## Prospective freeze and outcome scoring

Use the same request schema with a decision timestamp in the past five minutes and a target date strictly in the future. `freeze-ml-quote` rejects backdating, unavailable observations and training that finishes outside the freeze window. It retains the request, full result, code/dependency manifest and fingerprint in append-only local tables. The new method is separated from the previous histogram model by protocol ID; saved historical results are not rewritten. Keep the SQLite file private.

```sh
python -m drugtreasury --db /private/path/trial.sqlite3 freeze-ml-quote /private/path/current-request.json
python -m drugtreasury --db /private/path/trial.sqlite3 record-ml-quote-outcome PREDICTION_ID /private/path/target-quote.json
python -m drugtreasury --db /private/path/trial.sqlite3 ml-quote-trial-report
```

The first locally received exact-context/target-day/type outcome is primary. Later revisions remain separate. Reports preserve missing outcomes and prediction abstentions; quote errors/coverage and decline Brier/threshold counts are scored only when the corresponding prediction exists. Decline events compare the received price against 95% of the frozen last-known price, not a revised baseline. Local timestamps are not external attestations, and entered quotes are not independently supplier-verified. No automatic promotion occurs.

## Primary references

- [Conformalized Quantile Regression, Romano/Patterson/Candès](https://proceedings.neurips.cc/paper/2019/hash/5103c3584b063c431bd1268e9b5e76fb-Abstract.html): independent quantile calibration; exchangeability assumptions must not be erased for temporal data.
- [scikit-learn histogram gradient boosting](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html): quantile and absolute losses.
- [scikit-learn Bayesian ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.BayesianRidge.html): predictive standard deviation under the fitted model.
- [scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration.html): calibrating probabilities requires separate evidence; proper scores and reliability diagnostics address different properties.
- [Forecasting: Principles and Practice, forecaster's toolbox](https://otexts.com/fpp3/toolbox.html): chronological validation and distributional forecast scores.
