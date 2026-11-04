# Additional opportunities for DrugTreasury

Research checked **November 4, 2026**. Primary-source desk research only; no outreach, customer data, market-size estimate, or demonstrated willingness to pay. Buyer titles, MVPs and economic effects below are hypotheses to test. Vendor capability statements describe vendor marketing, not independently verified outcomes. These opportunities extend the existing quote, viability, invoice, contract-payment, rebate and intake functions.

## Recommendation

**The best additional feature to validate is a pre-purchase authorization evidence check**, narrowly connecting the proposed drug purchase to the actual authorization letter and upcoming treatment. Do not build a general prior-authorization platform. A useful first deliverable is a staff-reviewed exception list: authorization absent/expired, approved product or units inconsistent with the planned order, wrong site/provider, or evidence missing. This connects an existing DrugTreasury purchase decision to a downstream reason the purchase may not be collectible. It is a hypothesis with strong workflow adjacency, not proof of a defensible market.

**Important counterevidence:** WeInfuse already covers insurance, authorization, referral and network verification. The feature deserves a pilot only if a practice can show an unresolved gap between its existing pretreatment screen and purchasing. [WeInfuse pretreatment workflow](https://weinfuse.com/infusion-center-software/pretreatment-workflow/)

Do not justify an infusion-drug product with a blanket claim that the 2026 CMS rule creates seven-day/72-hour drug authorization deadlines. CMS explicitly excludes drugs from those CMS-0057-F requirements. Verify any later rule separately before promising future automation. [CMS authorization FAQ](https://www.cms.gov/initiatives/burden-reduction/overview/interoperability/frequently-asked-questions/improving-prior-authorization-processes)

## 1. Authorization-to-purchase evidence check

- **Buyer and operator:** Practice administrator/physician-owner; infusion authorization coordinator and purchasing lead jointly own resolution.
- **Economic mechanism:** Identify purchases for a scheduled treatment whose approval evidence does not support the intended product, treatment date, site, provider or units. Potential value is avoidable inventory exposure, fewer resubmissions and staff time; an authorization does not guarantee payment.
- **Evidence:** UHC's provider resources distinguish medical-benefit injectable authorization, site-of-care review and specialty-pharmacy sourcing requirements. These dimensions can invalidate a simplistic “authorized” checkbox. [UHC medical-benefit management](https://uhg1-prod.adobecqms.net/en/resource-library/drug-lists-pharmacy/specialty-medical-injectable-drug-programs.html) A payer's infliximab policy also illustrates that coverage is plan dependent and applies using the effective policy at the service date. [BCBSND policy](https://www.bcbsnd.com/providers/policies-precertification/medical-policy/content.id%3Dme-i-9028.c%3Dv003-03.d%3Dv003-04)
- **Competition:** WeInfuse pretreatment workflow is direct competition, and payer portals remain the authoritative transaction source. A separate checklist adds little if staff already resolve the same mismatches there.
- **Required data:** Planned appointment, ordered drug/HCPCS, dose and units, approved letter and amendments, approval dates, plan/benefit type, patient-linked identifier, provider/site and sourcing restriction evidence. Avoid inferring approved quantities from a policy alone.
- **MVP implementation:** Import one schedule file and staff-entered approval fields with attached source evidence; compare explicit structured fields; show unknowns separately from mismatches; require a named reviewer and disposition before purchasing. Scope to one practice, payer and drug family. No autonomous clinical selection, payer submission or cancellation.
- **Failure conditions:** Approval letters omit necessary fields; staff duplicate entry exceeds time saved; practices cannot provide approved patient-level exports; clinical criteria require judgment; current software already handles all meaningful exceptions. Abandon if a sampled full appointment cohort produces no incremental, actionable findings.
- **Pilot measurement:** Staff-confirmed material mismatches before ordering, correction completion, staff minutes per case, and documented cancellation/rescheduling reasons. Report actual prevented acquisition only when the practice confirms the counterfactual; do not count all flagged purchase dollars as savings.

## 2. Near-expiry and stranded inventory worklist

- **Buyer and operator:** Administrator/finance lead; infusion inventory nurse or purchasing manager.
- **Economic mechanism:** Expose stock approaching expiry without supported scheduled demand, or stock stranded by cancellation/product change. Value can come from an allowed supplier return/credit or reduced future orders, after return fees and staff effort. Inventory at risk is not realized loss or realized savings.
- **Evidence and competition:** WeInfuse already advertises lot/expiration capture, vial scanning, schedule-driven inventory forecasting, and separate patient-specific/free-drug inventory. This is an established, directly overlapping capability. [WeInfuse inventory](https://weinfuse.com/infusion-center-software/inventory-management/)
- **Required data:** NDC/package, lot, expiration, usable quantity, ownership/source, invoice unit cost, confirmed schedule/dose, purchase commitments, current supplier return terms and cold-chain status. Separate buy-and-bill, specialty-pharmacy patient-specific and free drug.
- **MVP implementation:** Read-only inventory and schedule imports; configurable expiry windows; projected unmatched quantity and cost exposure; link to source return policy; assign an owner and record credit, consumption, expiry or unresolved outcome. Treat return eligibility as unknown without written terms. No patient swapping, clinical dose changes or automatic redistribution.
- **Failure conditions:** No reliable lot data, no useful returns, negligible excess stock, or incumbent forecasting already works. A full replacement inventory system would create scanning and reconciliation burden beyond the opportunity.
- **Pilot measurement:** Confirmed return credits net of fees; reduction in purchases attributable to using existing eligible stock; expired quantity at cost; operating effort. Do not count the same vial as both avoided purchase and returned inventory.

## 3. Remittance-to-bank exceptions plus supplier due-date view

- **Buyer and operator:** Practice controller/bookkeeper or administrator, working with the biller.
- **Economic mechanism:** Find cash reported in remittances but not matched to deposits, unmatched deposits, and near-term supplier obligations lacking confirmed cash coverage. This targets operational cash visibility, not contractual underpayment or credit underwriting.
- **Evidence:** CMS explains that EFT and ERA can arrive separately and use matching TRNs to associate payment with remittance. ACH addenda access is therefore a product prerequisite, not a detail to assume away. [CMS reassociation basics](https://www.cms.gov/files/document/eft-and-era-payment-remittance-reassociation-basics.pdf)
- **Competition:** Zelis markets payment/remittance consolidation and integration with clearinghouses and practice systems. Waystar packages advertise bank reconciliation. Check the installed biller/accounting workflow before proposing another screen. [Zelis medical practices](https://www.zelis.com/providers/medical/), [Waystar packages](https://www.waystar.com/packages/)
- **Required data:** 835/payment summary with TRN, bank deposit/ACH addenda export, payer and practice entity mapping, supplier invoices/credits, actual due dates/terms, opening cash and other obligations if forecasting total liquidity. Claim-level PHI is unnecessary for an initial payment-level match if available exports support that scope.
- **MVP implementation:** Deterministic exact TRN/entity/amount matching; aging queue for unmatched items; explicit handling of reversals, splits and adjustments; human review of fuzzy matches; daily dated cash-obligation view. Show confirmed deposits, remittance-only amounts and estimated future receipts separately. Without all material outflows, label the result a drug-obligation view rather than a cash forecast.
- **Failure conditions:** Bank exports lack addenda, pooled remittances cannot map to entities, existing reconciliation resolves issues, or receiving cash remains unchanged. Do not finance purchases from the estimated receipt figure.
- **Pilot measurement:** Manual matching minutes, confirmed deposit exceptions resolved, and observed time from ERA to matching deposit. Cash arriving sooner needs separate evidence; merely matching it sooner is administrative value.

## 4. Administered-versus-discarded drug documentation reconciliation

- **Buyer and operator:** Billing manager/administrator; infusion nurse supplies administration evidence and qualified coder reviews.
- **Economic mechanism:** Catch missing/inconsistent waste documentation or modifiers before claim submission, reducing rework and potentially supporting permitted reimbursement for documented discarded quantities. It is claim-preparation quality, distinct from reviewing paid contract rates.
- **Evidence:** Medicare requires JW for applicable discarded single-dose amounts and JZ where applicable when none is discarded. The record must support the amount; CMS distinguishes administered and discarded claim lines. The manufacturer refund program is separate from provider reimbursement. [CMS discarded drugs](https://www.cms.gov/medicare/payment/part-b-drugs/discarded-drugs), [CMS manual update](https://www.cms.gov/files/document/r12511cp.pdf)
- **Competition:** Existing infusion administration records, claim scrubbers and billing services are substitutes. WeInfuse's inventory module already captures vial data; do not claim a lack of waste-billing capabilities without comparing the practice's actual configuration. [WeInfuse inventory](https://weinfuse.com/infusion-center-software/inventory-management/)
- **Required data:** Exact administered quantity, documented discarded quantity, vial/package label and size, HCPCS billing-unit conversion, claim lines/modifiers, payer and date-specific applicability. Multi-dose stock and overfill cannot be handled by the same blanket formula.
- **MVP implementation:** Restrict to selected Medicare Part B single-dose products with coder-approved rules; compare labeled available amount with documented administration/discard and proposed billing; flag unsupported/inconsistent records; generate a review packet with original evidence. Never fabricate chart documentation or assume every physical waste event is payable.
- **Failure conditions:** Nursing records are unreliable; volume is too low; existing scrubber resolves the same issues; coding complexity outweighs benefit. Commercial payer policies require separate verification.
- **Pilot measurement:** Coder-confirmed corrections, avoided resubmission effort, and eventual allowed/paid amounts, separately. A flagged amount is not a recovery.

## 5. Provider/site/payer enrollment continuity tracker

- **Buyer and operator:** Administrator or credentialing lead; most relevant when hiring, adding locations or changing ownership.
- **Economic mechanism:** Surface missing enrollment evidence before scheduling/billing and track expiring credentials. Potential value is less onboarding rework and fewer preventable billing interruptions; software cannot force payer approval.
- **Evidence:** CAQH's guide specifies periodic re-attestation and already sends reminders. Priority Health warns that missing current CAQH information can obstruct recredentialing. This is payer-specific evidence, not a universal automatic claim denial rule. [CAQH provider guide](https://www.caqh.org/sites/default/files/solutions/proview/caqh-proview-provider-user-guide-v6.pdf), [Priority Health](https://sitecore-cd-prod.priorityhealth.com/provider/manual/news/standards/03-10-2022-make-sure-to-re-attest-with-caqh-every-120-days)
- **Competition:** CAQH's own reminders plus full-service vendors such as Medallion, whose platform covers credentialing, enrollment and monitoring. A reminder-only product has weak differentiation. [Medallion](https://www.medallion.co/)
- **Required data:** Provider identifiers, legal entity/TIN, site, payer/product, submitted application evidence, actual effective-date notice, license/malpractice expirations, delegated owners and confirmed re-attestation dates.
- **MVP implementation:** Evidence-backed provider-by-entity-by-site-by-plan matrix with unknown/pending/confirmed-effective statuses; renewal tasks; approval documents and staff sign-off. Submission or CAQH completion must never imply payer enrollment. Use authorized access and practice exports rather than shared provider passwords.
- **Failure conditions:** Small stable panel with few changes, existing service fully owns the work, practice cannot verify payer-specific effective status, or no measurable economic impact. Lowest priority for the current purchasing-centered product because it adds a different operational owner and competes with mature services.

## Priority and build gate

| Opportunity | Adjacency to current product | Main blocker | Suggested decision |
| --- | --- | --- | --- |
| Authorization-to-purchase check | High: connects purchase viability to actual approval | Patient data and incumbent pretreatment overlap | First additional validation candidate |
| Near-expiry/stranded stock | High: uses purchasing costs | Lot accuracy and direct incumbent overlap | Test only with a demonstrated unresolved stock gap |
| Remittance/bank + due dates | High financial fit | Bank addenda and incumbent reconciliation | Good second candidate if payment exports already exist |
| Waste documentation reconciliation | Moderate/high | Clinical source quality and coding review | Bounded audit before a product module |
| Enrollment continuity | Lower | Mature alternatives and different workflow owner | Defer absent a specific customer request |

Before building any module, obtain one authorized sample export, compare its proposed exceptions with the installed tool's output, and have a named practice operator adjudicate the entire sampled population, including zero-result cases. Proceed only when at least one incremental action and its economic mechanism are documented. No general market ranking, savings percentage or price can be inferred from these sources.
