# Pilot value scorecard

Run `python3 -m drugtreasury.pilot_value < fixtures/pilot_value_example.json` or call `score_pilot(request)`. Standard library only; returns JSON-compatible decimal strings without float accounting. This is a small per-cycle report, with no database, forecast, external verification, or causal proof. Caller must preserve source documents and stable event/credit identities across cycles; cross-cycle deduplication is not provided.

The fixture is explicitly synthetic. All reports label evidence as entered and not externally verified, and never claim market validation. A real pilot can earn `continue` against its acceptance thresholds; customer demand, retention and causal attribution still require separate evidence.

## Input

Required top-level fields are `cycle_id`, timezone-aware ISO `cycle_started_at`, `acceptance`, `program_costs`, and nonnegative decimal `changed_spend`. Use decimal strings. `synthetic` must be true for any illustrative/simulated cycle; individual purchases, credits and opportunities can also carry this flag.

`acceptance` requires `agreed_at` strictly before cycle start, nonnegative `minimum_net_value`, `minimum_execution_coverage` from 0 to 1, and positive integer `minimum_evidenced_executions`. Record these with the clinic before work starts; this module does not authenticate the timestamp.

`program_costs` requires `staff` (each entry has recorded `minutes` and `loaded_hourly_rate`), `incremental_fees`, and `setup_allocation`. Explicit zero is allowed; omission fails. Include every incremental program expense, allocate setup to this cycle using a separately agreed method, and include total review and execution time. The module cannot detect omitted staff entries or understated costs.

Each optional `purchases` entry requires a unique `event_id`, `status: executed`, `purchase_reference`, `advice_at`, `executed_at` at/after advice, `counterfactual`, and `actual`. Both cost sides need identical nonempty `ndc`, `package`, and `quantity`, `all_in_complete: true`, and nonnegative `all_in_cost`. Normalize these identity fields identically. Cost is the total for that quantity, including shipping, taxes, transaction costs and other purchase charges **before rebates**. The counterfactual additionally needs `source` and `recorded_at` strictly before advice. Use the actual purchase record and the contemporaneously saved alternative plan/quote; a reconstructed alternative is not eligible. These assertions are entered evidence and cannot be independently checked by the module.

Optional `rebates` on either cost side contain `amount`, `unconditional`, and `reference` (canonical credit ID). Only unconditional, document-referenced amounts reduce gross cost. Uncertain or undocumented rebates are ignored on both sides. Record already embedded purchase discounts/credits in `purchase_credit_ids` to prevent their reuse as recoveries. The same canonical ID must be used across invoices, rebates, credit memos and recoveries; the module cannot identify aliases.

Optional `recovered_credits` have unique `credit_id`, `status: posted`, `reference`, and nonnegative `amount`. These are entered posted credits, not estimated future recoveries. Repeated IDs, IDs used for purchase credits/rebates, and missing posted evidence are excluded. Repeated purchase events and purchase credits invalidate every affected purchase. The report lists the missing evidence and excluded credits rather than silently discarding them.

Optional `estimated_opportunities` entries have `event_id`, signed `estimated_value`, and optional `synthetic`. These are displayed separately and never enter realized value. Optional nonnegative `cash_released` measures working capital release only, never savings or profit.

## Interpretation

The executed cost difference is the saved counterfactual total less actual comparable total and can be negative. Net value is that difference plus eligible entered recovered credits, less loaded staff time, incremental fees and allocated setup. This measures cost value; it does not establish accounting profit. Coverage is eligible purchase events divided by all submitted purchase rows, including incomplete and duplicate rows.

`net_value_per_changed_spend` uses the caller's entered changed spend. `break_even_changed_spend` uses the evidenced purchase difference divided by its comparable counterfactual spend, assumes the same rate, fixed burden and fixed eligible credits, and is null when there is no positive evidenced rate. Its spend basis is counterfactual gross expenditure net of eligible rebates. It is a sensitivity calculation, not a forecast; do not use a different actual-spend basis to interpret that break-even figure.

A negative net produces `negative_pilot`, including synthetic negative examples. Otherwise synthetic input, non-pre-agreed thresholds, excluded evidence or unmet thresholds produces `needs_evidence`. `continue` requires every threshold and complete eligible evidence, and still does not claim market validation. Negative outcomes remain visible; do not remove losing purchases to improve coverage or net value. This report cannot detect selection bias in omitted events.

Validation: `python3 -m unittest discover -s tests -p test_pilot_value.py`.

## Hardened schema (authoritative additions)

The fixture is the complete current schema. `cycle_ended_at` is required, with end at/after start. Advice and execution must both fall within the inclusive cycle window; saved counterfactual may precede the cycle but must precede advice. Both sides require exact normalized 11-digit `ndc` (synthetic example `00069023801`), positive whole `quantity`, positive numeric `units_per_package`, identical nonempty `uom`, and `currency: "USD"`. Both package identities must match exactly. Description alone is insufficient.

Actual evidence additionally requires `eligible: true`, nonempty `eligibility_source`, and timezone-aware `eligibility_effective_at` / `eligibility_expires_at` bracketing execution. This is the entered supplier/program eligibility evidence for this specific purchase, not a claim that the software has independently established eligibility.

Recovered credits additionally require `posted_at` within the cycle, `purchase_reference`, and `purchase_at` at/before posting. This permits older-invoice recovery but requires an explicit association. Missing association or timing excludes the credit. Credit memo `reference` and canonical `credit_id` remain required. Repeated rebate references anywhere within one purchase, including across counterfactual and actual, exclude the entire purchase. Use separate documented claim identities for distinct rebates; do not duplicate a shared reference to represent both sides. Across purchases, a repeated unconditional rebate/embedded credit ID excludes all affected purchases. Recovery cannot reuse any claimed purchase credit/rebate ID.

Every numeric input is a decimal string, including `minimum_evidenced_executions: "1"`; JSON floats and integers are rejected for numeric fields. Strings allow at most 13 integer digits, 6 fractional digits, finite absolute value at most 1,000,000,000,000 and no exponents. The count must be a positive whole number. Monetary cost/rebate/fee/spend inputs round to cents using half up before accounting. Staff cost rounds to cents once after summing minutes × loaded hourly rate / 60. Monetary outputs, including estimates and break-even spend, use two decimal places. Threshold monetary values round to cents before comparison. Ratios and coverage retain decimal precision. All calculations use an isolated precision-60 decimal context, independent of caller precision, traps and rounding.

`input_sha256` is SHA-256 of canonical sorted compact ASCII JSON of the complete input. It supports matching a report to the submitted request; it is not a signature or independent evidence verification. Preserve the request alongside its report and original source documents.

Recovered credit deduplication uses both canonical `credit_id` and credit memo `reference`: duplicate memo references invalidate every occurrence, even when IDs differ. Either identity matching a purchase/rebate claimed reference excludes recovery. One memo must be aggregated into a single recovery entry, with its associated invoice reference, rather than repeated as multiple lines.
