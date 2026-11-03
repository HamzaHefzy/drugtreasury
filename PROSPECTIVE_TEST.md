# DrugTreasury prospective market test

Protocol proposal prepared November 3, 2026. This is a test design; no real-practice efficacy or savings has yet been established.

## What the next several weeks can establish

Enroll one practice and review every eligible purchase batch for 3–5 preselected NDCs over four weekly order cycles. Capture valid quotes and the practice’s intended order before each review. Purchasing staff retain approval. Record accepted, rejected, infeasible and unchanged orders, plus staff effort and reasons.

The primary near-term question is whether the workflow produces **repeatable, invoice-supported purchasing benefit or reduced work** with obtainable same-product offers. It is not a test of clinical drug selection. Full collection-margin validation may require substantially longer follow-up than the four order cycles; show unsettled outcomes rather than assuming they are paid.

## What public CMS information is available now

As checked November 3, 2026, the CMS listing’s newest ordinary quarterly files are **October 2026**, with final payment limits and NDC–HCPCS crosswalk both dated September 17. The listing also marks earlier 2026 price files revised September 15. It does not list a January 2027 price file at this check. [CMS official listing](https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files)

- [October 2026 final payment-limit ZIP](https://www.cms.gov/files/zip/october-2026-medicare-part-b-payment-limit-files-final.zip)
- [October 2026 final NDC–HCPCS crosswalk ZIP](https://www.cms.gov/files/zip/october-2026-ndc-hcpcs-crosswalk-final.zip)

Both downloads returned HTTP 200 with certificate verification retained. Price ZIP SHA-256: `a9b7afa80aae96c43cf84bf0b18648f1974429de2913e2e29d8342747174c417`; crosswalk ZIP: `e6bbf7c61e6d8bbbe83cac1272772ef7e5ff2ff2dc7029a75eede77201ef5ab1`. Archive filenames can contain preparation dates that differ from the listing’s publication date; neither is the date this pilot first observed the bytes.

CMS describes quarterly publication and a two-quarter lag between the start of the underlying sales quarter and the payment-effective quarter. Use the ASP crosswalk appropriate to the non-institutional Part B payment file; the same archive includes other crosswalks. [CMS June 2026 fact sheet](https://www.cms.gov/files/document/understanding-medicare-part-b-drug-payment-limit-file-fact-sheet.pdf)

The September 29 transmittal concerning January 2027 has an implementation date of January 4, 2027. It is an instruction about forthcoming files, **not a published January drug-price observation**. [CMS R13958CP](https://www.cms.gov/medicare/regulations-guidance/transmittals/2026-transmittals/r13958cp)

## Weekly monitoring means checking, not manufacturing observations

Each week, record the listing and linked file checks. Preserve changed bytes, source URL, SHA-256, `observed_at`, listed publication/revision date, effective quarter, selected archive member and parsed schema. Re-fetch both current and prior-quarter files so a changed rate at an unchanged URL is detectable. Validate units, HCPCS additions/deletions, missing values and duplicate mappings before promoting a version.

Separate “no source change,” “source changed,” “download/validation failed” and “new quarter available.” A failed check is not a flat-price observation. Alerts should identify affected selected products and a concrete review action. Weekly supplier-quote freshness checks are separate from quarterly CMS observations.

CMS can restate the current quarter and up to four prior quarters under its stated policy. Preserve vintages rather than overwriting history; a later corrected rate must not silently become information available at an earlier decision. [CMS restatement policy](https://www.cms.gov/files/document/average-sales-price-asp-restatement-policy-overview-updated-04-02-2026.pdf)

## Freeze a fair test before the first live review

1. Record eligible NDCs, all-batch enrollment rule, normal procurement baseline, metrics, decision rules and the exact software/source version. Set practice-selected feasibility and value thresholds in advance.
2. Timestamp and preserve each baseline intended order and all quote, stock and contract evidence **before** generating the recommendation. A contract’s `known_on` and effective date answer different questions. Preserve subsequent changes as new versions.
3. Compare only feasible same-NDC/UOM demand, delivery, supplier eligibility and terms. Reconfirm availability at ordering. Do not assume an unavailable competitor quote could have been executed.
4. Record the actual order and invoice, any later credits/rebates, review time and delivery/stock exceptions. Continue reporting batches with zero benefit and missing data.
5. Reconcile purchase results first, then collection outcomes locally as they mature. The separate clinic checklist defines fields and the no-PHI workflow.

## Score what happened

**Verified purchase benefit** = confirmed intended-order obligation minus actual accepted-order obligation, after comparable quantities, freight, fees, lost/earned discounts and rebates. Use only documented terms; unresolved concessions keep the result provisional. Also report net benefit after incremental staff effort using the practice’s supplied labor cost.

Report the count and fraction of all enrolled batches with comparable quotes, feasible recommendations, accepted recommendations, invoice verification and missing outcomes; total verified dollars; preparation/review minutes; and availability failures. Funds released by lower inventory or later payment are cash-timing benefits, not automatically profit. Financing savings require an actual documented borrowing-cost difference.

For collection validation, report completed and still-open cohort counts, outstanding balances, time to resolution, forecast error and missed negative-margin cases. Do not call patient responsibility cash, receivables savings, or a drug contribution practice net profit. One clinic and four cycles establish operational feasibility, not broad effectiveness.

## Keep forecasting as a separate prospective question

Freeze any next-quarter CMS forecast, code list, units and comparator before the first future price file becomes observable. Evaluate only when that actual file is published; keep its initial observed vintage and later revisions distinct. Repeated weekly checks of an unchanged October file add no independent price outcomes. Treat existing revised-history replay as research, and do not tune on a newly observed outcome then label it prospective.

At the review meeting, continue only if repeat documented benefit or reduced effort justifies the clinic’s price discussion. If eligible alternative supply is absent or existing tools already solve the task, record that finding and revise the workflow before expanding.
