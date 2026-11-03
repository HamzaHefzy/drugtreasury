# DrugTreasury: competitive research and build priorities

Researched November 2, 2026. Primary public sources only. Vendor descriptions below are **vendor claims**, not independently verified performance. Proposed opportunities are **our hypotheses**, not proof that competitors lack a feature.

## What buyers can already obtain

| Product | Capabilities advertised by its official site | Implication for DrugTreasury |
|---|---|---|
| WeInfuse | Appointment-level treatment margins using drug prices and insurance allowables; patient-responsibility estimation. Inventory includes scheduled-dose demand, buy-and-bill and patient-specific stock, vial scanning, and vendor-to-treatment-to-claim tracking. | A per-treatment margin calculator and schedule-aware inventory are established features. [Estimator](https://weinfuse.com/infusion-center-software/estimator/), [inventory](https://weinfuse.com/infusion-center-software/inventory-management/). |
| McKesson Lynx / Glide / Regimen Profiler | The official oncology offering combines specialty-drug inventory, purchase/revenue dashboards and claims error detection. Regimen Profiler analyzes costs, rebates, payer fee schedules and reimbursement, with financial stoplights and patient estimates. Its oncology positioning should not be presented as identical to an independent rheumatology deployment. | Purchase-to-payment visibility, financial stoplights and reimbursement analytics are established capabilities. [Official product overview](https://www.mckesson.com/specialty/oncology/oncology-advanced-technology/). |
| Cencora / Besse / PODIS Plus | Cencora advertises practice treatment economics, purchasing and order-through-payment tracking, including rheumatology distribution. PODIS Plus specifically targets retina: dose-to-payment tracking, inventory/expiration alerts, billing discrepancies, and revenue still owed to suppliers. | Neither reconciliation nor distinguishing revenue from cash obligations is exclusive. Retina-specific features demonstrate adjacent competition, not confirmed rheumatology availability. [Practice solutions](https://www.cencora.com/our-capabilities/practice-and-clinic-solutions), [PODIS Plus](https://www.besse.com/inventory-management/podis-plus-retina). |
| BuyandBill.com | Public Medicare payment-limit lookups and history; subscription ASP/WAC/AWP and longer history. It states weekly WAC/AWP updates and quarterly CMS pricing with corrections. | A quarterly pricing chart alone offers a weak differentiator. WAC/AWP are reference benchmarks, not a clinic’s negotiated supplier invoice cost. [Official pricing product](https://buyandbill.com/drug-price-lookup/). |

## Price changes: three different clocks

**Published reimbursement:** CMS supplies quarterly payment-limit files. The ASP methodology uses a two-quarter data lag: its example uses January–March sales for July payment limits. Manufacturers report quarterly within 30 days of quarter-end. This is neither live market pricing nor clinic-specific acquisition cost. [CMS quarterly-process FAQ](https://www.cms.gov/files/document/frequently-asked-questions-faqs-asp-data-collection.pdf), [ASP reporting](https://www.cms.gov/medicare/payment/part-b-drugs/asp-reporting).

**Corrections:** A quarter’s file can change after publication. CMS currently lists January, April and July 2026 pricing revisions dated September 15, 2026. CMS also describes potential current-quarter and previous-four-quarter restatements under its impact criteria. Save original decisions and separately assess new revisions. [CMS source files](https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files), [restatement policy](https://www.cms.gov/files/document/average-sales-price-asp-restatement-policy-overview-updated-04-02-2026.pdf).

**Practice acquisition:** No reviewed public source establishes how often a given clinic’s negotiated cost changes. Treat actual supplier quotes, expiration/validity, fees, available quantities and later invoice/credit evidence as independently dated inputs. Recheck when a new quote/invoice arrives and before committing a purchase. This is an implementation recommendation, not a measured market-change frequency.

## Five concrete workflows to implement and test

The codebase already has deterministic quote evaluation, dated source selection, bounded shared purchasing, invoice/835 fixtures and shadow-only outcome calibration. Build on these foundations:

1. **Cash funding calendar.** Add supplier payment-due dates and separate assumed payer/patient receipt dates. Calculate date-by-date closing cash, peak funding deficit and funded days under base and delayed-payment scenarios. Display the first date additional cash is needed, even when economic contribution is positive. Current upfront budget and flat `outlay × rate × days` financing do not represent a portfolio’s dated cash movements. Test payment-before/after-invoice, overlapping cases, partial collections and no double counting. This is our strongest near-term hypothesis for making the purchasing screen more useful.

2. **Exact quote ceiling and negotiation headroom.** For the physician-selected NDC/package, solve the highest landed package price that satisfies the supplied downside contribution floor and cash limit. Include existing inventory cost, integer purchases and financing; mark which constraint binds. Report the gap from the supplier’s quote in dollars. No clinically substitutable-drug ranking is needed. Reuse the evaluator and test the ceiling, one cent above it, zero purchasing needed, supply failure and package rounding. This turns a red warning into an actionable purchasing conversation.

3. **Contract-to-remittance variance waterfall.** For matched claim lines, reconcile supplied contract expectations to adjudicated values and payer payments. Separate contractual adjustment, patient responsibility, payer shortfall, unmatched payment and bank-unconfirmed remittance cash. Label missing/incomplete claims as unresolved. Do not label all expected-minus-paid dollars as collectible underpayment. Use the existing ledger, contract and inventory links; start with the supported synthetic subset. Test exact matches, patient responsibility, partial payer payments and missing evidence. This is a hypothesis for a precise exception workbench, not a unique reconciliation claim.

4. **Source-revision impact queue.** Compare retained releases for the same quarter; join changed HCPCS/NDC mappings to scheduled and completed cases. Show old/new amounts, per-case exposure and which original source drove the decision. Preserve both “known when decided” and “latest published restatement.” A revision creates a review task, not an automatic recovered-revenue claim. Tests should prevent revised data from leaking into historical decision scoring. CMS’s actual correction behavior supports this workflow; public competitor pages do not establish exclusivity.

5. **Prospective action-and-outcome ledger.** Track each issue through flagged → reviewed → acted on → reconciled, with timestamps, evidence and an explicit baseline supplier/contract assumption. Keep modeled opportunity, executed purchasing difference, confirmed invoice credits and collected cash separate. Report time spent reviewing alerts and false-positive rates alongside dollars. Existing backtests describe observed outcomes; do not manufacture outcomes for unchosen quotes. The pilot should determine whether any of the first four workflows produces enough verified benefit and time savings to justify a paid product.

## Claims to avoid in the workbench and pitch

- “First,” “only,” “no one else can do this,” or that competitors lack financial estimation/reconciliation. Their public descriptions show direct overlap.
- “Real-time acquisition prices” for quarterly CMS data; “all prices change quarterly”; or “CMS code listed means covered.” CMS explicitly separates file presence from coverage. [CMS file guidance](https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files).
- “Profit” for a drug contribution that excludes staff, administration, overhead and other relevant costs; or cash received for patient receivables or an unverified bank deposit.
- “Underpayment recovered” for a benchmark variance; “guaranteed savings”; “market-beating algorithm”; or causal savings inferred from revised historical CMS files and synthetic practice data.
- Production-ready EDI, eligibility verification, negotiated-price feeds, HIPAA compliance or clinical substitution decisions when those capabilities have not been implemented and validated.

Working positioning to test: **an auditable rheumatology financial workbench that shows the cash commitment, purchasing limits and unresolved treatment-to-payment exceptions behind each decision.** The winning edge remains a hypothesis until practices demonstrate repeatable benefit.


## Implementation status

This branch now implements exact cent-denominated quote ceilings and price headroom, a dated base/downside cash-funding calendar, explicit cash/receivable/adjustment reconciliation in the workbench, and shadow-only collection calibration with source-availability cutoffs and forward outcome scoring. The cash calendar is exposed through the CLI and authenticated API and is now enforced optionally inside the exact purchasing search; it is not yet a workbench screen. Revision impact queues and prospective action tracking remain future development. No uniqueness or savings claim follows from these implementations.
