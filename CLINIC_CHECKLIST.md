# DrugTreasury clinic meeting checklist

Prepared November 3, 2026. First pilot: one independent rheumatology practice, 3–5 frequently purchased NDCs, four upcoming weekly purchase reviews. The clinical team selects treatment. The pilot compares obtainable offers for those exact products and records whether purchasing improves.

## The meeting ask

“Can we review your next four drug orders alongside your usual process, using your actual supplier quotes, and reconcile the results to invoices? We want to learn whether this saves enough money or staff time to justify a paid product.”

Invite the purchasing administrator, an infusion/inventory lead, the billing manager and the physician-owner or budget holder. Aim for a 30-minute meeting, a named operational owner and a date for the first purchase review.

## Bring to the first meeting

- [ ] One recent supplier invoice for a selected drug, with patient information removed.
- [ ] A current quote from the usual supplier and, where available, an alternate supplier the practice can actually buy from.
- [ ] A stock snapshot and the next purchase batch’s required quantities, without a patient schedule.
- [ ] Supplier payment terms and any conditions affecting discounts, rebates or purchasing eligibility.
- [ ] A description of how the practice currently chooses what to order and verifies reimbursement.

If an alternate offer is unavailable, record that fact. A public price or historical invoice cannot stand in for an obtainable current offer.

## Questions to settle in the room

1. Who places orders, who approves supplier changes, and who owns the budget? Which existing system already does this work?
2. Which 3–5 NDCs are worth reviewing? Can quantities be exported without re-entering individual treatments?
3. Which suppliers and contracts are available to this site? Would an alternate purchase lose a tier, prompt-pay discount, bundled rebate or other benefit elsewhere?
4. What is the normal order cut-off, delivery deadline and stock reserve? Which stock is reserved, patient supplied or otherwise unavailable?
5. What decision would be useful: a cheaper eligible quote, an offer ceiling, or a payment-timing exception? What would make a recommendation unusable?
6. Can staff record their intended order **before** seeing DrugTreasury’s result? Who will confirm that it reflects their usual process?
7. Who can verify payer assumptions and the later invoice/collection result? What can be done entirely inside the practice?
8. How many minutes does preparation/review take today? What dollar benefit or time reduction would justify a paid continuation? Capture their answer rather than supplying an assumed willingness to pay.

## Minimum exports: start with the next order

Use existing CSV/Excel exports when possible. Preserve NDCs as text, including leading zeros. Keep the original NDC and package description; validate normalization and conversion once. Package, vial, mL, mg and HCPCS billing units are different quantities.

| Export | Required fields | Practical check |
| --- | --- | --- |
| Intended order | New purchase-batch ID; recorded timestamp and timezone; intended supplier/quote; exact NDC; packages and package UOM; required arrival date; intended total obligation; buyer confirmation | Save this before displaying the recommendation. Later corrections are new versions with reasons. |
| Obtainable quotes | Quote ID; supplier; site/account eligibility confirmed; NDC; package size/UOM; HCPCS units per package and conversion source; quote received/known timestamp; valid-from and expiry; available packages; deliverable date; package price | Both offers must cover the same demand and required delivery. Confirm stock and eligibility again at approval. |
| Full offer economics | Freight and fees; immediate discounts; prompt-pay terms; payment due date; rebate amount/formula, earning conditions, eligibility and expected timing; source reference | Separate guaranteed invoice concessions from conditional rebates. Unknown rebates stay unknown. Avoid counting a discount twice. |
| Inventory and demand | Snapshot timestamp; NDC/lot; unopened usable packages; expiry; reserved/unavailable packages; recorded acquisition cost; inbound committed stock/arrival; aggregate required packages or validated units and need-by dates | Exclude expired, already committed, patient-specific and otherwise restricted stock. Do not double-allocate stock or supplier capacity. Exact patient-linked scheduling remains inside the practice. |
| Decision policy | Approved suppliers; minimum reserve; purchase budget; approval owner; permitted delivery/expiry rules | Optional funding test also needs opening unrestricted cash, dated obligations, committed credit, reserve, payment terms and explicit base/downside receipt assumptions. |

For a **cost-only** comparison, the first four exports can establish whether a comparable purchase became cheaper. A safe-margin or funding recommendation additionally needs the following verified inputs; missing information produces a review request, not a fabricated estimate.

| Additional export | Required fields |
| --- | --- |
| Payer-rate evidence | Payer/product alias; site-of-service and applicable HCPCS/modifiers; drug-only allowed amount and billing UOM; contract effective start/end; `known_on` timestamp recording when the practice possessed that version; source/version reference; collection assumptions and their evidence |
| Treatment economics, calculated locally | Billable HCPCS units; consumed/discarded inventory units; package conversion; payer and patient collection assumptions separately; base/downside contribution floor. Keep administration-fee revenue and costs separate from drug contribution. |

CMS payment limits are benchmarks. They do not establish a commercial contract, coverage, authorization or cash collection. The presence of a code in the CMS files does not establish coverage. [CMS payment-file notice](https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files)

## Close the loop after ordering

Keep the source records inside the practice. Capture accepted/rejected recommendation and reason; actual supplier/NDC/packages; invoice and due date; freight/fees; discounts; credits/returns; earned rebates; payment; stockouts or delivery failures; preparation/review minutes. Retain the original comparable baseline quote.

For the later margin check, the billing team matches invoice/inventory consumption to drug claim lines and 835/payment-ledger entries locally. Required local fields are HCPCS and units, actual consumed cost including waste, drug-only payer/secondary/patient receipts, reversals/recoupments, adjustment group/CARC/RARC, residual balance, collection-complete flag, and dates needed to calculate elapsed collection time. An 835 does not establish that patient responsibility was collected. Provider-level adjustments are not automatically attributable to one drug line. [CMS remittance guidance](https://www.cms.gov/medicare/coding-billing/electronic-billing/health-care-payment-remittance-advice)

Export only a practice-approved non-identifying aggregate summary for the pilot purchase cohort, with matched/unmatched totals, realized amounts, outstanding balances and maturity status. If cohorts are too small to share safely, review results locally instead. No raw 835, patient schedule, claim screenshot, MRN, member ID or patient-linked exact dates go into the public demo, GitHub or ordinary email. Removing names or using random IDs alone does not make dates and linked health records de-identified; HHS describes Safe Harbor and Expert Determination, including limits on individual-related dates. [HHS de-identification guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)

## Leave with five concrete decisions

- [ ] Named buyer and data/export owner.
- [ ] Selected products, eligible suppliers and first review date.
- [ ] Approved local/export workflow and a sample with no patient information.
- [ ] Baseline-order capture method and agreed success measures.
- [ ] Date to reconcile results and discuss a priced continuation based on verified value.

The first result should be a short action: approve a feasible order, request a documented price, or resolve a specific missing input. Report quoted opportunity, invoice-verified savings, cash timing and outstanding collections separately.

## Additional inputs for supplier prediction and full procedure economics

Ask purchasing for 6–12 months of received quotes, with exact supplier/site/contract/NDC/package/quantity tier, quote date, original receipt timestamp with timezone, all-in package price, source reference and changes in terms. Use the exact [supplier history template](data/intake/supplier_history_template.csv). Invoices alone cannot establish historical quote availability. Keep private commercial history local.

Ask the practice manager for procedure-level staff minutes and loaded hourly costs, supplies, other variable costs, the explicit overhead allocation method, net administration collections and supporting payer terms, cash reserve and financing assumptions. Keep drug and administration collections distinct; billed charges do not establish collectible cash. [The new workbench guide](SUPPLIER_PROCEDURE.md) provides the export method and prospective freeze/score instructions.
