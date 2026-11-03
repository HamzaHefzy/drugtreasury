# Collection-outcome calibration: experimental shadow testing

This backend layer replaces arbitrary collection fractions with an empirical profile for an exact payer / HCPCS / billing-unit group. It remains `shadow_test_only`. Public CMS data cannot supply a practice's realized collections; the bundled examples are synthetic and establish no market advantage.

## What the model does

For each completed episode, calculate `(payer cash + patient cash) / (billable units × service-quarter CMS payment limit)`. The base scenario is the median of eligible historical ratios; the downside is the nearest-rank 10th percentile by default. Both multiply the known service-quarter CMS limit for the new case. Commercial ratios above 100% are allowed; patient responsibility is never treated as collected cash.

Only records finalized **and captured in a source snapshot strictly before the decision date** can train a prediction. The default service-date window is 365 days. `available_on` means the date the exact cash, unit and benchmark record was available, including its reference version. Do not backdate a newly created export to a historical decision. Same-day captures are excluded because date-only inputs cannot resolve intraday timing.

Require at least 20 completed episodes across five service dates, with no cross-payer, cross-code or cross-unit fallback. This is a configurable engineering minimum, not a claim of statistical power. Synthetic and practice data cannot be pooled. If the median ratio of the latest five service episodes shifts by more than 10% relative to the earlier group, the profile returns `recent_shift_review`. Insufficient history also returns manual review; there is no automatic CMS fallback.

The known CMS price and NDC/package conversion are verified through the ledger before evaluation. Operator-supplied source publication dates must precede the decision. The profile retains selected episode IDs, source references, all exclusion counts, configuration and a canonical training-data hash. Historical billing-unit labels are explicitly supplied and must match; the system does not infer them from a drug name.

## Run the synthetic workflow

```sh
python3 -m drugtreasury --db /tmp/calibration.sqlite3 demo
python3 -m drugtreasury calibrate-collections fixtures/collection_episodes.json --payer-id SYNTHETIC-PAYER --hcpcs J9999 --billing-unit 'SYNTHETIC UNIT' --decision-date 2026-10-05
python3 -m drugtreasury --db /tmp/calibration.sqlite3 evaluate-calibrated fixtures/calibrated_case.json fixtures/collection_episodes.json
python3 -m drugtreasury --db /tmp/calibration.sqlite3 backtest-collections fixtures/collection_validation.json fixtures/collection_episodes.json --as-of 2026-11-02
```

The synthetic replay deliberately includes a missed loss: three scored cases, $73.66 mean absolute contribution error versus $301.23 for its supplied full-benchmark baseline, **zero loss recall**, and one collection outcome below the downside scenario. Those fabricated results demonstrate the scorer and its failure reporting. They are not validation of predictive performance or savings.

## Exact intake method

Use the blank `data/intake/collection_episodes.csv`. Export one row per de-identified completed treatment episode; also retain incomplete episodes so the unresolved cohort remains visible. A practice analyst should perform the export and retain the identifier key inside the practice. Do not include names, dates of birth, addresses, record numbers or free-text clinical notes. The parser rejects columns outside the documented schema.

| Field | Meaning |
| --- | --- |
| `episode_id` | Stable anonymized episode key, unique across this dataset |
| `payer_id` | Stable practice-defined payer/product key; do not pool plans with different terms |
| `hcpcs` | Exact billed drug code |
| `billing_unit` | Explicit HCPCS unit description matching the reference version |
| `service_date` | Treatment date used for effective references and recency |
| `finalized_on` | Date collections were actually closed; blank for incomplete episodes |
| `available_on` | Date the exact retained outcome/reference snapshot became available |
| `billable_units` | Decimal string, excluding unbilled waste |
| `cms_payment_limit` | Service-quarter benchmark per the stated billing unit, decimal string |
| `payer_cash`, `patient_cash` | Actual net collected cash; no receivable/responsibility substitution |
| `collections_complete` | Literal `true` or `false` in CSV; boolean in JSON |
| `source_reference` | Practice-controlled immutable export/reference snapshot identifier |
| `data_type` | `practice_deidentified` for a real de-identified export; `synthetic` only for fixtures |

For incomplete rows, cash fields may be blank and are excluded from training. Negative cash/refund episodes require a future reversal-aware adapter and are rejected by this version. Store real exports in ignored `data/private/`, with a source snapshot that preserves the benchmark vintage. The browser demo has no practice upload endpoint.

## Forward evaluation protocol

Each validation record supplies `case`, `episode_id`, `observed_quote_id`, invoice-backed `actual_consumed_cost`, and the practice's pre-decision `baseline_net_collectible_per_unit`, `baseline_known_on`, `baseline_source_reference`. Cases additionally supply payer, code, billing-unit, data type and known price/mapping dates. A baseline dated after the decision is rejected.

For every case the evaluator reconstructs the profile at that decision date. The holdout payment cannot enter its own prediction. Outcomes unavailable at the explicit evaluation date count as abstentions rather than disappearing from the submitted cohort. Duplicate holdouts, mismatched units/cases and unobtainable observed quotes are rejected. The scorer reports submitted/scored counts, abstentions, contribution error against the supplied baseline, loss precision/recall and outcomes below the downside scenario. It scores observed choices, not hypothetical savings from switching suppliers. Financing is excluded from this outcome score because finalization is not a cash-payment date.

Freeze model configuration and pilot criteria before collecting the next cohort. Measure the practice's unresolved claims as well as completed ones: completed-only data can be systematically optimistic. Benefits, case mix, contract changes, denials and changing collection policy remain potential confounders. Empirical quantiles have no guaranteed future coverage. Real prospective outcomes are needed before any financial-performance claim.
