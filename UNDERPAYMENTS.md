# Contract underpayment review

`drugtreasury.underpayments.review_underpayments(request)` builds a small, stateless exception queue from entered contract and final service-line adjudication evidence. It compares **total contract allowed for the exact declared units** with final adjudicated allowed, then subtracts documented subsequent allowed increases. It never substitutes billed charges, ASP, a CMS benchmark, or an estimated reimbursement rate for a contract obligation.

The included [synthetic fixture](fixtures/underpayment_review.json) has four lines: a $100 allowed shortfall reduced by a $25 documented final correction, a correctly paid line, a line with patient responsibility that has no allowed shortfall, and a missing-contract manual review. Its $75 total is a potential allowed exception, not savings or collected money. The module performs no network or file access. Root integration may expose it through other entry points; the portable function is the authoritative interface.

## Research basis and limits

CMS distinguishes remittance adjustment groups assigning provider versus patient financial responsibility and explains that provider-level adjustments may not belong to a specific claim. Accordingly this queue requires service-line evidence and keeps PR separate from payer payment; it does not allocate PLB entries to lines. [CMS: Health Care Payment and Remittance Advice](https://www.cms.gov/medicare/coding-billing/electronic-billing/health-care-payment-remittance-advice).

The Medicare contractor remittance field guide distinguishes submitted charge, allowed amount, deductible/coinsurance, provider paid and adjustment codes. These distinct quantities motivate the explicit input fields; they do not establish the terms of any private payer contract. [CGS: Remittance Advice Instructions](https://www.cgsmedicare.com/jb/claims/remadvice.html).

Noridian describes PR, CO, OA and correction/reversal group meanings, including that corrections refer to prior adjudication. This MVP routes reversals, multiple versions and uncertain coordination to manual review. It does not decode or infer a code-specific denial, patient billing right or collection entitlement. [Noridian: Claim Adjustment Group Codes](https://med.noridianmedicare.com/web/jddme/topics/ra/claim-adjustment-group-codes).

Research accessed November 4, 2026. CMS/MAC material informs remittance handling only. Contract entitlement and filing dates must come from the clinic's actual applicable contract evidence. This module does not calculate a legal deadline, send an appeal, assess clinical eligibility, or receive an EDI stream.

## Input schema

The top object has exactly `as_of` (ISO calendar date), `evidence_type` (`synthetic` or `clinic_entered`) and `lines` (at most 1,000 objects). Every source object requires nonempty `source` identifying the exact document/line and a lowercase 64-character `source_sha256` supplied by the caller. These hashes are not independently checked against documents. All dates use exact `YYYY-MM-DD`. Text identifiers must be nonempty, trimmed and at most 500 characters.

Each line requires `claim_id`, `line_id`, `service_date`, and the context fields `payer_id`, `site_id`, `service_code`, `billing_unit`, `units`, `currency`. All monetary inputs are nonnegative decimal **strings** with at most 12 integer digits and two fractional digits; floats, integers, exponents and negative adjustments are unsupported. Units are positive decimal strings with at most 12 integer digits and six fractional digits. Currency must be `USD`. Supply normalized identity/unit strings consistently: `10` and `10.0` do not match as context strings.

`contract` requires:

- `source`, `source_sha256`, `known_on`, `effective_from`, `effective_through`.
- `expected_allowed`: the documented **line total**, not a per-unit rate or payer cash expectation.
- All six context fields above, matching the line exactly. The effective interval must include the service date; `known_on` must not exceed `as_of`.

`adjudication` requires:

- `source`, `source_sha256`, explicit `version`, `service_date`, and all six exact context fields.
- `adjudicated_on`, `known_on`, `status: "final"`, `denied: false`, `reversal: false`, `recoupment: false`, `coordination_complete: true`, `payer_role: "primary"`.
- `allowed_amount`, `payer_paid`, `patient_responsibility`, and explicit `cas` list (maximum 100 entries; empty is allowed).

Each CAS entry has `group` (`PR`, `CO`, `OA`, `PI`), `reason` (source reason code text), `amount`, and explicit `scope` (`within_allowed` or `outside_allowed`). The scope is a documented human interpretation, not derived from CARC. PR must be within allowed and sum exactly to entered patient responsibility. Allowed must equal payer paid plus patient responsibility plus non-PR within-allowed reductions. Outside-allowed contractual writeoffs are not payer underpayments. This deliberately limited reconciliation cannot handle every 835 scenario; unclear scopes or unsupported CR/reversal groups require manual review. Denied, interim, secondary, zero-allowed and uncertainty cases are excluded from automatic monetary conclusions.

`subsequent_adjustments` is mandatory (empty list explicitly means no entered subsequent adjustments). Maximum 100 entries per line. Each entry requires `adjustment_id`, `claim_id`, `line_id`, `adjudication_version` matching the exact base line/version, `status: "final"`, `currency`, `source`, `source_sha256`, `effective_on`, `known_on`, and `allowed_increase`. This represents a documented positive increase in allowed, not a cash receipt or unrelated credit. Negative/reversing changes need manual reconciliation. Adjustment source references must identify the specific correction line: aggregate one correction into one entry, rather than duplicating its source under different IDs. Other lines in the same source document need distinct source line references.

`filing_deadline` requires `date`, `known_on`, `source`, `source_sha256`. It must be an explicitly documented applicable contract filing date. An absent or future-known deadline sends the line to manual review. `overdue` means date before `as_of`; `near` means 0–30 days remaining inclusive; other supported dates are `routine`. The module does not establish whether an extension, exception or different filing rule applies.

## Decision and evidence rules

All future service/adjudication/knowledge/adjustment evidence is excluded from automatic conclusions by routing the line to manual review. Adjudication must follow service and be known no earlier than its adjudication date. Adjustment effective date must follow the base adjudication, with knowledge at/after effectiveness. A future contract expiration is allowed when the contract source is already known and effective for service; this is not future outcome evidence.

Repeated `(claim_id, line_id)` entries invalidate all occurrences, including multiple adjudication versions. Select and document one supported final version outside this module; it does not guess which version supersedes another. Duplicate adjustment IDs **or exact correction source references** across this entire request invalidate every affected line. An adjustment attached to a different claim/line/version also blocks its line. Deduplication is per request; callers must preserve identities and handle reuse across cycles separately.

Eligible potential is `max(0, expected_allowed - allowed_amount - sum(allowed_increase))`. More than enough subsequent allowance correction yields zero, never negative savings. A supported line without a gap is `no_allowed_shortfall`; a gap is `potential_underpayment`. Missing evidence, mismatches, unsupported statuses or inconsistent paid/PR/CAS arithmetic produce `manual_review` with null monetary conclusions. Reasons stay visible. The queue is sorted by documented deadline priority/date and stable identity; `exception_queue` contains potential/manual rows, while `lines` retains the complete audit including correctly adjudicated lines.

The top `potential_underpayment` includes only supported comparable rows. `payer_reported_paid_bank_unconfirmed` also aggregates only those rows and remains separate from the allowed exception; it is not a bank balance. `verified_collections` and `realized_savings` remain `0.00`, and `market_validation` is always false. Synthetic and clinic-entered reports both say the evidence is caller supplied and not externally verified.

Each report has `input_sha256` of sorted compact ASCII JSON of the entire request, and each row has the analogous `evidence_sha256` plus the entered contract/adjudication/deadline source hashes. Archive the request and source documents with the report. These hashes identify entered evidence and do not authenticate its correctness, completeness or timestamp. No model resolves missing contract terms or unreported later reversals.

Calculations use a fresh precision-60 Decimal context, independent of caller precision, rounding and traps. Money accepts at most two decimal places, so supported arithmetic is exact at cents and outputs two places. No floating-point monetary calculation or permissive rounding of fractional cents occurs.

Validation: `python3 -m unittest discover -s tests -p test_underpayments.py`.

## Exact contract scope gates

The current fixture requires `plan_id`, `network_id`, and `modifiers` on each line, contract and adjudication. Plan/network strings must match exactly; the module never infers them from payer. Modifiers must be an explicit sorted unique list of uppercase two-character alphanumeric codes, with an empty list meaning explicitly none. The list must match exactly on all three objects. Missing, ambiguous, differently ordered or mismatched context requires manual review.

Contract additionally requires `terms_complete: true` and `rate_basis: "fixed_total_no_adjustments"`. This asserts a documented final fixed allowed total for the exact plan/network/site/code/units/modifiers, with no unresolved lesser-of, withholding, sequestration, coordination or other contract-term calculation affecting that allowed total. Any other basis or incomplete terms requires manual review. This assertion is entered evidence, not verification that the contract interpretation is correct.

Known object schemas are closed: unknown line, contract, adjudication, CAS, adjustment or deadline fields gate the line to manual review. Thus unsupported plan/term annotations cannot be silently ignored while a monetary exception is promoted. Arbitrary metadata should be archived alongside the request, not inserted into these calculation objects.

Final adjudication additionally requires its own `claim_id` and `line_id`, both exactly matching the outer service line, and nonempty `source_line_reference` identifying the precise final ERA/EOB service-line occurrence. A repeated `(source_sha256, source_line_reference)` or `(source, source_line_reference)` blocks all affected lines even if outer claim IDs or source aliases differ. A whole 835 document digest may legitimately repeat on distinct supported line pointers. Thus a renamed outer claim cannot duplicate one underlying adjudication into two opportunities; source pointers still depend on truthful source transcription.
