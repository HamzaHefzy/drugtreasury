# What to request for the first audit pilot

Choose one workflow where the practice can show an unresolved problem and name the person who owns the data. Ask for a small original export first; agree on a clinic-controlled review process before moving private records. Do not email patient records or put invoices, contracts, remittances or credentials in GitHub or the hosted fictional portal. Removing names alone does not establish de-identification.

## Contract-payment review

Ask billing/finance for the applicable payer agreement and fee schedule, including plan and network, site, code, billing unit, modifiers, effective dates, version/known-on date, and any bundling, lesser-of, withholding or other adjustment terms. The current automatic comparison supports only a complete documented fixed total allowance; unsupported terms need manual review.

Request 30 representative finalized service lines initially, with the option to expand an agreed bounded audit to 200. Fields: clinic-controlled claim/line aliases; exact plan/payer/network/site; service date/code/modifiers/units; adjudication version and service-line source pointer; allowed amount, payer-paid amount, patient responsibility and individually scoped CAS adjustments; denied/reversed/recoupment/coordination/final-status flags; adjudication and received dates; subsequent corrections tied to the original version; and the actual contractual filing deadline/source. Keep original 835/claim matching inside clinic control. A remittance source reference must identify the particular line, not merely a whole file.

Do not substitute billed charges, ASP, acquisition cost or patient balances for the payer’s documented allowance. Ask the current billing service to identify which exceptions it already detects and resolves.

## Quote-to-invoice review

Ask purchasing/AP for one selected firm quote or intended order and its matching invoice/credit set for up to five NDCs. Fields: exact NDC/package size/unit, supplier/account/contract/site, whole-package quantity and tier, quote issue/validity and purchase/invoice dates, unit price, allocated freight/fees, unconditional discount, contingent rebates, eligibility evidence and dates, source references, credit memo identity/date/amount and related invoice line. Explicit zeros are useful; blanks are missing evidence.

If measuring purchasing benefit, preserve the intended order before advice. Ask about supplier exclusivity, GPO commitments, lost rebate tiers, returns and payment terms. A lower advertised price may be unobtainable.

## Rebate closeout

Ask purchasing/finance or the GPO owner for up to three program agreements: exact site/supplier/contract/NDC/package scope; earning and eligibility periods; minimum paid quantities/spend; tier boundaries/rates; return treatment; market-share or aggregate commitments; filing condition/deadline source; and expected-credit date. Unknown share/aggregate obligations are not inferred by the MVP.

Request the paid invoice-line export, net of returns, with purchase/payment dates and stable line identities; submitted claim IDs/amounts/dates; issued credit memos and source identities; related entered receipt evidence; and the owner of unresolved follow-up. Claims, credits and receipts are overlapping lifecycle stages. Ask what the GPO already handles before duplicating it.

## Before agreeing to pay

Ask them to show one recent unresolved example and the exact existing screen/export. Identify an administrator who can authorize a bounded engagement, a data owner, the minutes needed for extraction, the current service’s output and an acceptable incremental-value threshold. Record all added staff time and fees; include zero/negative results. Never count the same invoice line or credit twice across cycles. The local registry freezes purchase intent and cycle evidence, but production roles, amendments, hosting and data handling still need review.

The [paid-pilot offers](docs/PAID_PILOT_OFFERS.md) contain hypothetical scope/pricing experiments. The [MVP catalog](MVP_CATALOG.md) has executable examples and full input schemas. Supplier forecasting remains a separate prospective experiment requiring all dated quotes and receipt times, including unchanged/rejected offers and target-date quotes when no purchase occurs.
