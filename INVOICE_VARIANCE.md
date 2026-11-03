# Quote/order to invoice discrepancy check

`drugtreasury.invoice_variance.check_invoice(request)` accepts a JSON-compatible object and returns a JSON-compatible report without file, browser, network, database, supplier, or bank dependencies. It fixes Decimal precision at 50 digits and reuses the shared exact decimal and NDC validators. It audits one exact product line and its explicitly allocated charges. It does not parse invoices or determine contractual eligibility.

Run the synthetic example from the repository directory:

```python
import json
from pathlib import Path
from drugtreasury.invoice_variance import check_invoice
request = json.loads(Path('fixtures/variance_demo.json').read_text())
print(json.dumps(check_invoice(request), indent=2))
```

The example yields expected cost **1015.00**, invoiced cost **1070.00**, potential overcharge **55.00**, separately documented issued credit **20.00**, and remaining potential overcharge **35.00**. These are synthetic values, not demonstrated customer savings. `fixtures/variance_demo_result.json` contains the result.

## Input contract

See the complete fixture for exact field names. Required fields:

- `evidence_type`: required `synthetic` or `clinic_entered`; this is a caller label, not independent verification. The output retains it and includes `input_sha256` over canonical sorted-key compact JSON (UTF-8) for reproducible input provenance.
- `selected_reference`: explicitly identifies the intended selected quote/order, matching its `source_reference`. No cheapest-price selection occurs.
- `selected`: `kind` is `firm_quote` or `order`; source reference; `issued_on` ISO date on or before purchase; effective interval (inclusive ISO dates); inclusive `tier_min_packages` and `tier_max_packages`; and product, quantity, and cost fields below.
- `invoice`: source reference, `purchase_date`, `invoice_date`, and product, quantity, and cost fields below. The purchase date must fall inside the selected effective interval; invoice date cannot precede purchase.
- Both documents: exact matching normalized 11-digit `ndc`, positive numeric decimal-string `package_size` (up to 9 integer and 6 fractional digits), exact `package_unit` string, three-uppercase-letter `currency`, `supplier`, `contract`, `site`, and positive integer `packages`. Use explicit context identifiers such as `NO_CONTRACT` where supported by evidence; missing context is never treated as equivalent. Different quantities or partial shipments require a separately selected applicable quote/order.
- Both documents: `unit_price` per whole package, and line-level total `freight`, `fees`, `unconditional_discount`, `contingent_rebate`. Each is a nonnegative plain decimal string with up to 12 integer digits and two decimal places. Enter explicit `"0.00"` for known zero amounts; omitted charges block comparison. Floats, booleans, exponent notation, negative prices, and extra decimal places are rejected. Package counts are integers from 1 through 1,000,000,000. Allocate shared invoice charges outside this checker and retain that allocation in source evidence; do not repeat entire-invoice charges across lines.
- `purchase_eligibility`: `eligible: true`, nonempty `source_reference`, and `basis`, timezone-aware ISO `recorded_at` timestamp whose UTC calendar date is on or before purchase, and inclusive ISO `effective_from` / `effective_through` covering purchase. A human must supply evidence that this site could purchase on the selected terms on the purchase date, including relevant restrictions. Merely observing a price does not establish eligibility.
- Optional `credits` (default empty list): each needs unique `source_reference`, matching `invoice_reference` and `currency`, ISO `date` on or after invoice date, `status: "issued"`, and nonnegative money string `amount`. A requested or hypothetical credit is insufficient. Credits above the invoice all-in total block comparison for attribution review. The caller must ensure a credit applies to this audited line and is not reused across separate audits.

Sources may be local document identifiers or URLs with page/line references. The checker requires references but cannot verify their authenticity, document contents, legal interpretation, or completeness. Preserve the request together with the report as the audit record. Unknown top-level fields are rejected. Only the documented nested fields are evaluated; extra nested metadata is hashed but not validated. The checker gates the entered selected issuance date and eligibility recording date and both effective intervals against purchase date. These dates remain caller assertions. It does not interpret additional document issuance metadata or verify eligibility-document context itself; a human must verify those details in the referenced evidence and describe the conclusion in the eligibility basis.

## Output and arithmetic

`expected_all_in_cost = selected.unit_price × packages + freight + fees − unconditional_discount`; invoice uses the same formula. Contingent rebates are displayed separately and excluded from both totals, even when entered on both sides. The checker does not assess rebate realization.

`status: "checked"` means the supplied fields passed these checks, not that the underlying transaction was independently verified. `signed_invoice_minus_expected` can be positive or negative. `potential_overcharge` is its positive part and represents a discrepancy to investigate. An undercharge is visible in the signed value; it is not characterized as savings.

`documented_issued_credit` is reported separately. `remaining_potential_overcharge` is floored at zero after deducting that credit; any excess is exposed in `credit_exceeding_potential_overcharge`. Issuance is not proof of cash receipt, recovery, or bank verification. No purchase savings metric is calculated or added to credits, avoiding double counting between a lower purchase cost and a recovered credit.

Missing evidence, malformed fields, mismatched contexts, dates, or tiers produce `status: "needs_review"` with field-specific `issues`; monetary conclusions are null. Non-object top-level requests raise `ValueError`. This conservative scope deliberately excludes invoice parsing, contract integrations, taxes not allocated into fees, cross-line reconciliation, automatic claims submission, and legal conclusions.

Validation: `python3 -m unittest discover -s tests -p test_invoice_variance.py`.
