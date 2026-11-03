# Forecast research and purchasing decisions

Updated November 3, 2026. Forecasting has not passed independent validation. We retain the original model results; a UI redesign does not change evidence.

The original selection optimized 2024 code-equal mean absolute percentage error across ten point models. The chosen model's 2025–2026 error of 7.3149% slightly beats 7.6381% for no change, but detects only one of 22 declines of at least 5%. Both the revised-history and post-exploration limitations remain material.

## New exploratory downside warning

`decline_guard.py` uses only up to eight returns available before each target quarter. It flags codes with a prior decline of at least 5%, and reports a separate scenario equal to the worse of a 5% hypothetical decline and the worst prior return. This deliberately separates tail sensitivity from point-price accuracy. It does not produce probabilities or a guaranteed coverage bound.

On the same 112 observations it flags 19 of 22 large declines (86.36% recall), misses three and produces 53 false alarms (26.39% precision). Eleven actual prices fall below the tail scenario. All outcomes, including misses, are retained in data/public/decline_guard.json. It is not meaningful to declare a forecasting win by accepting an unlimited false-alert burden. The rule was designed after seeing these data and is not approved for setting operational reimbursement assumptions.

## What can be tested in the market now

The deterministic purchase-review algorithm compares actual same-NDC landed supplier quotes to an explicit baseline, subject to dates, availability, package rounding, contribution floors and cash. It has no need to guess a future price. A practice must verify contract and collection assumptions. The dated portfolio solver additionally enforces shared stock, cash and supplier due dates. Economic benefit is tested against executed invoices and measured staff work, not forecast error alone.

## Next independent research experiment

Freeze the implementation hash and dataset hash before collecting new quarters. Do not re-select on newly observed evaluation results. Retain original publication timestamps/vintages, all eligible codes, all alerts, misses and abstentions. Compare against no-change point prices, always-warning and the frozen original model; report alert rate and precision alongside recall, and decision-specific dollar loss where real invoices and collections exist. A proposed screening target is recall >=80% and precision >=50% on new data, plus useful incremental decision value; these thresholds are product hypotheses, not industry standards or a promise of acceptance. Insufficient events must be reported rather than presented as success. Source cadence is quarterly; a new independent quarter cannot be manufactured by retuning the historical sample.

Reproduce with `python3 -m drugtreasury decline-research data/public/cms_history.csv /tmp/decline_guard.json`.

## Pooled chronological challenger and live registry

The new `risk_model.py` uses eight lagged-return/volatility features, L2-regularized pooled logistic fitting on targets strictly earlier than each evaluation quarter, and a fixed 0.10 score threshold. Its score is not a calibrated probability. On the explored 112 observations it produces 17 true positives, 32 false positives and five false negatives. Reducing false alarms from the tail rule's 53 increases missed declines from three to five. This does not solve the accuracy problem or justify operational promotion.

`market.py` now captures actual public source vintages and freezes new-quarter shadow records before their target is observed. Fourteen initial Q1 2027 records were frozen on November 3, 2026. Their exact training datasets, model parameters and protocol hashes are retained, with first-capture outcome scoring, separate revisions, matching-unit checks, missing/outstanding counts and no-change comparison. See PORTAL.md for reproduction and the scheduled ten-run check. This prevents historical retuning from being mislabeled as a prospective market win.
