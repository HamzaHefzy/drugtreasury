# DrugTreasury — clinic meeting brief

**November 3, 2026 · A 20-minute conversation · Start with one site and 3–5 drugs**

## The ask

“We’re building a tool to help your buyer understand a reasonable supplier price and help your practice estimate the economics of an infusion you have already chosen clinically. Could we work alongside your normal purchasing process for four weekly reviews, using actual quotes and invoices? We would keep patient-level billing checks inside your practice and measure whether the tool creates enough verified value to be worth paying for.”

**Be candid:** the current demonstration uses fictional practice inputs and supplier history. A working calculation is not proof of better prices or practice profit. The quote predictor has not demonstrated a market advantage.

## Leave with a small first sample

Ask for the purchasing manager, billing manager and practice manager to identify one export owner each. A physician-owner or budget holder should agree on the useful decision and success measure.

For the first review, request **one current obtainable quote, one recent invoice for the same product, a usable-stock snapshot, supplier terms and one completed procedure-cost worksheet**. Include a comparable alternate quote if the practice can actually purchase it. This is enough to check the workflow and arithmetic; it is not enough to train a useful predictor.

For historical research, request **6–12 months of every received quote** for the selected products and eligible suppliers, then a reliable ongoing export. Start with whatever exists. More rows do not help if they are repeated copies or mix contracts, sites, packages or tiers. These are practical collection targets, not statistical guarantees.

## What to request, and from whom

| Owner / source | Exact information needed | Why it matters |
| --- | --- | --- |
| **Buyer / supplier portal or original quote messages** | Stable quote-line ID; quote date; actual receipt timestamp with timezone; supplier, site and contract aliases; exact NDC; package description/UOM; verified billing units per package; currency; minimum/maximum package tier; all-in package price; original source reference | Establish what price was genuinely known before a prediction. Preserve leading zeros in NDCs. Keep original evidence; do not invent historical receipt times. |
| **Buyer / offer details and contract administrator** | Quote validity/expiry, eligible site/account, available packages, delivery date, order cutoff; supplier restrictions; volume commitments, tier changes, guaranteed discounts, freight/fees, conditional rebates and prompt-pay rules | A predicted price does not establish an obtainable offer. A cheaper purchase may lose benefits elsewhere. Keep changed terms as a new purchasing context. |
| **Accounts payable / invoice and credit exports** | Actual supplier/NDC/package count, invoice date, package price, freight/fees, discounts, credits/returns, earned rebates, invoice due date and paid date; link to quote/order if available | Quotes are the prediction target; invoices show execution and actual landed cost. An invoice cannot prove what quote was available earlier. |
| **Inventory or infusion lead / stock report** | Snapshot time; exact NDC and package conversion; usable unreserved units; recorded cost per unit; expiry; reserved/restricted stock; committed inbound quantities and arrival dates | Avoid paying for the same stock twice or treating unavailable stock as usable. Aggregate demand can be supplied without a patient schedule. |
| **Billing manager / contract and local payment review** | Net collectible **drug** and **administration** cash separately, base and downside; payer/product and site context; applicable codes/modifiers and units; contract effective dates and when that version became known; source reference | Billed charges and public CMS benchmarks do not establish the practice’s collectible revenue. Billing staff must confirm coverage, coding and contract applicability. |
| **Practice manager / cost and finance records** | Staff minutes and loaded hourly cost; supplies; other variable cost; allocated overhead and allocation method; annual funding rate; base/downside cash-gap days; available unrestricted cash, minimum reserve and minimum profit floor; source references | Distinguish direct contribution, fully loaded profit and upfront cash need. Document estimates rather than presenting them as measured costs. |

**Do not drop unavailable offers or missing dates.** Maintain a separate collection log: requested date/time, supplier/context, requested quantity, response time, available/unavailable/no response, reason and source. Keep unchanged quotes too. Missing target dates remain missing; do not fill them with an invoice or a nearby quote. This log and detailed offer terms supplement the current model schema; they are not additional columns in its strict CSV.

## Supplier export: hand this to the data owner

Use an existing CSV/Excel export first; we can map it locally. The current importer requires these exact columns, in this order:

```text
observation_id,observed_on,available_at,supplier_id,site_id,contract_id,ndc,units_per_package,package_uom,currency,min_packages,max_packages,landed_price_per_package,source_reference,data_type
```

`available_at` means **received/possessed by the practice**, for example `2026-11-03T09:05:00-05:00`; it is not today’s export time or a supplier’s backdated price-effective date. Use `USD`, decimal dollar amounts, whole-package tiers and `data_type=real`. Guaranteed fees/immediate discounts belong in landed price; conditional rebates stay separately documented. Supplier/site/contract aliases must remain consistent. No patient information is needed for this history.

The present model requires **eight distinct quoting days in one exact purchasing context**, a latest quote no older than 30 days, and a 1–30 day horizon. Its descriptive price range also needs **12 historical outcomes at the exact selected horizon**. Those are software minimums, not evidence that predictions are dependable. Sparse monthly exports may not support a weekly test.

## How we will find out whether it pays

Before showing recommendations, record the buyer’s intended supplier, quantity and comparable total cost. Agree on a fixed forecast horizon and regular quote collection. Freeze predictions before subsequent quotes arrive; compare with simply carrying the last quote forward. Retain unfavorable outcomes, missing targets and contract changes.

After ordering, reconcile quoted opportunity to executed invoice cost, credits/rebates, delivery failures and staff minutes. Separately, billing staff can review an initial **20–30 completed infusions** locally for drug/admin collections, patient receipts, adjustments/recoupments, outstanding balances and time to collection. This is a workflow sample, not validation of every payer or drug. Unpaid balances are not collected cash; report incomplete follow-up explicitly.

Patient-linked treatments, schedules and raw 835s stay inside the clinic’s approved environment. Share only a clinic-approved non-identifying summary, or review results locally. Removing names or substituting random IDs does not by itself de-identify linked health records and exact dates; HHS explains Safe Harbor and Expert Determination. [HHS de-identification guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)

## Meeting agenda and commitments

| Minutes | Discussion | Leave with |
| --- | --- | --- |
| 0–4 | Walk through the last drug order: who chose the supplier, what was difficult, where money/time was lost | One priority decision and the budget owner |
| 4–9 | Identify 3–5 NDCs, eligible suppliers, quote history and export systems | Named owners and a date for the first sample |
| 9–14 | Confirm package conversions, terms, net collections and cost assumptions | One documented procedure worksheet and the approved local review process |
| 14–20 | Agree on four weekly reviews and how value will be verified | First review date, baseline capture, success threshold and reconciliation date |

Ask directly: **“What verified monthly savings or staff-time reduction would make you pay for this, and who would approve that purchase?”** Record their answer. The meeting succeeds when someone commits to a dated sample and review—not when everyone likes the demo.

