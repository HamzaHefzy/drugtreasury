# Evidence-gated rebate exception queue

`drugtreasury.rebate_tracker.evaluate_rebates(request)` is a portable, standard-library-only rebate administration MVP. It returns JSON-safe decimal strings and actions; it does not file claims, contact suppliers, post an accrual, change invoice prices, place orders or verify cash. Preserve its input alongside the report. No persistence or cross-run deduplication is provided.

## Research and scope

The following primary sources informed this bounded workflow; they are background evidence, **not the terms of the synthetic fixture or any clinic's contract**:

- [Heron Therapeutics' 2023 accounting-policy disclosure](https://www.sec.gov/Archives/edgar/data/818033/000095017024029951/R8.htm) distinguishes GPO discounts taken on purchase from volume/contract-tier rebates based on actual quarterly purchase levels. This supports keeping invoice prices, period qualification and subsequent rebate events separate.
- [Vaccine Connect's Merck discount enrollment form](https://www.vacconnect.com/wp-content/uploads/2021/04/Merck-Discount-Registration-form-FINAL.pdf) requires a member agreement for each location, describes a market-share commitment and uses a multi-quarter net-purchase earning window. This illustrates why a product price alone cannot establish rebate qualification. This MVP withholds potential for market-share and other aggregate commitments instead of inferring compliance from a few purchase lines.
- [McKesson Medical-Surgical's government terms of sale](https://mms.mckesson.com/content/wp-content/uploads/2024/03/Terms-of-Sale-Government-Solutions.pdf) explains that invoice/supply terms may not reflect rebates and separately addresses recordkeeping and discount allocation. This supports preserving source references and avoiding automatic conversion of a rebate estimate into cash or a price reduction.

Research checked November 4, 2026. These sources establish workflow complexity; they do not establish a universal filing deadline or quantify an unmet clinic need. The implementation therefore accepts **only explicit contract-specific filing and expected-credit dates**. It makes no assumption about which supplier files automatically, whether late claims will be accepted, or which legal/accounting treatment applies. The older public examples above are not current commercial offers.

## Run the fictional example

```python
import json
from pathlib import Path
from drugtreasury.rebate_tracker import evaluate_rebates

request = json.loads(Path('fixtures/rebate_tracker.json').read_text())
report = evaluate_rebates(request)
print(json.dumps(report, indent=2))
```

The fixture has three separate fictional programs: an earned-but-unclaimed item near its filing deadline, a documented claim awaiting overdue credit, and a caller-entered receipt against a short issued credit. Its lifecycle totals are potential **295.00**, claimed **195.00**, issued **70.00**, and entered received **70.00**. These are overlapping lifecycle views, **never additive benefits**. None is a verified saving or bank-confirmed cash. Every fixture identity, contract rate and deadline is synthetic.

## Exact input contract

All keys below are required unless explicitly described as nullable. Unknown keys and missing keys raise `ValueError`; this prevents misspelled evidence fields from being silently ignored. Strings have no surrounding whitespace and are at most 500 characters. Source-reference fields may be the empty string to represent missing evidence, producing actionable diagnostics. Identity and context strings cannot be blank.

Top-level keys:

| Key | Type / rule |
| --- | --- |
| `as_of_date` | Exact ISO `YYYY-MM-DD`; no system-clock inference. |
| `evidence_type` | `synthetic` or `operator_entered`; neither establishes verification. |
| `warning_days` | JSON integer 0–90; booleans rejected. |
| `programs` | Array of at most 200 program objects. |

Every program has the following exact keys. The complete fixture is the executable request example.

| Keys | Meaning |
| --- | --- |
| `rebate_id` | Unique program/period identifier within this request. |
| `site`, `supplier`, `contract_id` | Exact supported context identifiers. |
| `ndc` | Exactly 11 ASCII digits; no NDC guessing or conversion. |
| `units_per_package`, `package_unit` | Positive bounded decimal string and explicit unit identifier. Package identity is compared exactly with each purchase. |
| `currency` | `USD` only; no conversion. |
| `period_start`, `period_end` | Inclusive purchase earning period, exact ISO dates. |
| `contract_source` | Source/page for the entered contract and tiers; blank blocks potential. |
| `eligibility_confirmed` | Boolean or null; only true qualifies. Human evidence assertion. |
| `eligibility_source`, `eligibility_from`, `eligibility_through` | Source and inclusive dates covering the entire earning period. Partial-period eligibility requires a separately reconciled program; it is not prorated. |
| `terms_complete` | Boolean; true asserts all relevant conditions are represented and reconciled. |
| `aggregate_commitment` | `none`, `market_share`, `portfolio_volume` or `other`. Only `none` is supported for calculating potential. |
| `minimum_paid_packages` | Explicit nonnegative whole-package decimal string. |
| `tiers` | At most 30 exact tier objects; no rate/tier inference. |
| `deadline`, `deadline_source` | Explicit inclusive filing date and supporting contract source. |
| `expected_credit_by` | Explicit contract-specific expected credit date; not an invented payment promise. |
| `purchases` | At most 200 paid invoice-line records. |
| `claim` | Either null or one documented claim object. Split/aggregated claim workflows require prior reconciliation outside this MVP. |
| `credits`, `receipts` | Each an array of at most 200 documents allocated to this program. |

Every tier has exactly `min_packages`, `max_packages`, `method`, `rate`. Bounds are inclusive nonnegative whole-package decimal strings. `method: per_package` multiplies qualifying paid packages by a money `rate`; `method: spend_rate` multiplies eligible paid spend by a decimal fraction from 0 through 1. A rate of `0.05` means five percent. These are **all-units tiers**, not marginal graduated tiers. Overlapping bounds block potential; a qualifying total in an unspecified gap blocks potential. Below the explicit minimum produces zero potential, provided the rest of the evidence is complete. No estimate of eventual higher-tier attainment is made.

Every purchase has exactly:

- The seven context keys `site`, `supplier`, `contract_id`, `ndc`, `units_per_package`, `package_unit`, `currency`, matching the program exactly.
- `purchase_id`, `source_reference`: stable invoice-line identity and exact line-level proof reference. Reusing an invoice-level reference for different lines is ambiguous and blocks this queue; allocate and identify lines explicitly.
- `purchased_on`, `paid_on`: ISO dates. Purchase must be in the earning period, and payment must be on/after purchase and on/before the as-of date. This MVP uses the entered purchase period with paid-by-as-of reconciliation; it does not support different contract date bases implicitly.
- `paid_packages`: positive whole-package decimal string; do not enter billing units or fractional stock.
- `eligible_spend`: nonnegative money string, explicitly allocated qualifying paid spend after returns/adjustments. Do not include ineligible purchases or infer this figure from a gross invoice.
- `payment_source`, `eligibility_source`: proof references for payment and the line's eligibility.
- `eligible`: boolean or null; only true qualifies.
- `net_of_returns`: boolean; true asserts quantity and spend have already been reconciled for returns/adjustments. This module does not ingest return transactions.

An uncertain, mismatched or unproved line blocks **the entire program's potential**, rather than silently dropping the line and selecting a better tier from the remainder. Purchase lines must not be reused across separate programs in this request; stacked rebate arrangements require explicit external reconciliation and are outside this MVP.

Lifecycle document shapes:

| Document | Exact keys |
| --- | --- |
| `claim` | `claim_id`, `source_reference`, `submitted_on`, `amount` |
| `credits[]` | `credit_id`, `claim_id`, `source_reference`, `issued_on`, `amount` |
| `receipts[]` | `receipt_id`, `credit_id`, `source_reference`, `received_on`, `amount` |

Lifecycle amounts are nonnegative money strings. The nested placement allocates the document to the program's exact context; claim/credit IDs must additionally match their supported parent. Claim submission must be on/after period end and by as-of; credit issue must be on/after supported submission and by as-of; receipt must be on/after its supported issued credit and by as-of. After the filing deadline, absence of a supported timely claim withholds earned potential and yields `expired_unclaimed`. A documented late claim also withholds potential: this bounded MVP cannot establish late acceptance or entitlement. Its supported issued/received source amounts remain visible separately; withholding is a conservative evidence boundary, not a determination that the claim is legally forfeited. No automatic roll-forward of future documents occurs.

Duplicate program IDs, purchase IDs, claim IDs, credit IDs and receipt IDs are detected within the whole request. Duplicate nonblank exact source references are also detected within each document category, so changing an ID alone does not bypass duplicate detection. All affected occurrences are flagged; duplicate claim/credit/receipt amounts are excluded from their supported stage, and affected potential is withheld conservatively. Different aliases with different sources cannot be resolved without external evidence. Historical deduplication across separate calls requires a clinic-controlled register.

## Validation, arithmetic and output

Money accepts plain nonnegative decimal strings with at most 12 integer digits and two fractional digits. Other numeric strings allow at most six fractional digits; package quantities and tier bounds must be whole. Floats, booleans, exponents, signed/negative inputs, NaN, infinity and oversized values are rejected. Dates are exact ISO calendar dates. Maximum canonical input size is 1 MB. Structural/schema errors raise `ValueError`; missing proof assertions and domain mismatches produce queue actions with potential withheld.

Calculations use an isolated `Decimal` context with precision 60 and half-up cent rounding; a caller's precision, rounding or traps cannot change the result. Qualifying purchases are summed, one exact tier selected, then potential rounded once to cents. An entered rebate exceeding eligible spend is withheld for review. No assumed rebate enters an invoice price, posted accrual, savings or cash metric.

The result contains:

- `version`, `evidence_type`, `as_of_date`, and `input_sha256` (SHA-256 of sorted-key compact ASCII-escaped JSON with nonfinite values forbidden).
- `programs`: exact context, `rebate_id`, `qualification`, `administrative_state`, separate stage amounts, qualifying quantity/spend, selected tier, deadline dates, `evidence_complete`, and `actions` (`code`, `detail`).
- `totals`: each lifecycle stage summed separately plus `programs_withheld`. Potential totals include only fully qualifying program amounts; consult the withheld count and actions before interpreting them. Missing/uncertain potential is null rather than silently represented as zero.
- `boundaries`: explicit limitations suitable for retaining with an exported report.

`qualification` is `contingent`, `below_minimum`, or `earned_from_entered_terms`. The latter means entered rule arithmetic after a completed period; it is not an accounting or legal determination. Administrative state is `earned_unclaimed`, `claimed_documented`, `issued_documented`, `received_entered`, or the current qualification if no supported lifecycle stage exists. `expired_unclaimed` takes precedence when no supported claim exists after the deadline. A supported historical claim/credit/receipt can be displayed separately even when contract potential is withheld; those source amounts do not retroactively prove eligibility. Review the actions rather than reading a stage label as final settlement.

Actions include missing contract/purchase proof, uncertain eligibility, unsupported aggregate commitments, future periods, exact-context and tier mismatches, duplicate identities, approaching/overdue filing deadlines, late submissions, unsupported claims/credits/receipts, amount discrepancies, overdue credit, and receipts exceeding issued credit. Partial credits are flagged for reconciliation, not automatically called underpayment or entitlement to recovery. The dates/identities are caller evidence; there is no supplier portal or bank connection.

Run validation:

```sh
python3 -m unittest discover -s tests -p test_rebate_tracker.py -v
```
