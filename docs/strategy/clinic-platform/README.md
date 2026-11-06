# DrugTreasury clinic optimization thesis

Research and implementation direction: November 5, 2026. US independent rheumatology and office-based infusion are the initial scope. This is a structured market assessment and product thesis, not a complete census, customer validation or a claim that DrugTreasury can run a clinic autonomously. Public sources, vendor claims, analyst hypotheses and actual implemented capability are distinguished below.

## Decision

There is a plausible expansion path from drug-to-cash financial controls into an infusion operations layer. The strongest initial buyer is an owner/administrator whose practice buys and bills for drugs, can change an economically relevant process and can provide authorized evidence. Start by proving one incremental resolved problem. Expand into readiness, inventory and capacity only where the clinic can identify a gap in its existing stack.

A future MSO/PE pitch should be based on a repeatable operating control with finance-confirmed outcomes across sites. It should show how procurement, inventory, authorizations, staffing capacity and collections interact. The product should preserve source evidence, assigned ownership, approval and actual follow-through. The commercial claim remains unproven until someone pays and the after-cost result survives comparison with the clinic's current process.

The category already exists. WeInfuse explicitly advertises treatment-margin estimates; LeanTaaS advertises scheduling, staffing and pharmacy optimization. Product breadth and a quote predictor alone do not demonstrate a defensible gap. Their advertised functions are verified product claims, not independently verified customer results. [WeInfuse estimator](https://weinfuse.com/infusion-center-software/estimator/), [LeanTaaS infusion operations](https://leantaas.com/products/infusion-centers/).

## Research team and evidence

- [Clinic operations](operations-research.md): workflow mechanisms, KPIs, input requirements, safety boundaries and unknowns.
- [Competitors and buyers](competition-and-buyers.md): EHR/PM, infusion suites, GPOs, RCM, capacity/staffing products, public prices and build/partner/buy choices.
- [Private equity and economics](pe-and-economics.md): buyer structure, accounting bridge, sizing scenarios, portfolio deployment and failure conditions.
- [Red-team investment memo](red-team-memo.md): falsifiable hypotheses, counterevidence and proposed commercial evidence gates.
- [Clinic discovery pack](clinic-discovery-pack.md): role-specific meeting script, safe staged data request and pilot scope.

Vendor product claims establish competition, not their effectiveness or a gap in their product. Cross-specialty burden surveys do not quantify rheumatology savings. Physician, practice, site, network membership and MSO counts are not interchangeable. No reliable exact reachable-market denominator or DrugTreasury willingness to pay was established. The PE report's sizing table is a sensitivity scenario with unvalidated inputs, not TAM.

## Capability map: what could be optimized

The following is a practical workflow taxonomy to validate, not every possible clinic activity. Suggested build order is an analyst judgment. No clinic-specific opportunity amount is assumed.

| Domain | Candidate control/optimization | What must be measured | Route and current boundary |
| --- | --- | --- | --- |
| Supplier purchasing | Comparable landed terms, package/tier limits, availability and purchase timing | Consumed acquisition cost for eligible exact-product demand; lost rebates/fees | Existing bounded financial engine; actual supplier terms and execution unverified |
| Purchase funding | Match dated supplier obligations to supported receipts and reserves | Cash shortfall dates, usable cash/credit, financing expense | Existing dated cash/portfolio planning; no automatic borrowing or payment |
| Invoice exceptions | Match orders/quotes, invoices, credits and settlement | Incremental applied/received credit after disputes/reversals | Existing review models; finish a source-to-resolution workflow before claiming recovery |
| Rebates/chargebacks | Enrollment, eligibility, tier/exclusion rules, accrual-to-credit completeness | Earned, submitted, credited and received amounts separately | Existing bounded rebate model; signed terms and settlement access required |
| Inventory availability | Usable unopened stock, reservations, reorder points and lead times | Stockouts, service disruption and at-cost inventory days | Existing package/stock planning; live location/lot feeds still required |
| Expiry/returns/cold chain | Expiry/return deadlines, quarantines and evidence | Actual write-offs/returns without reduced availability | New operational workflow; retain product handling controls |
| Administration-to-billing units | NDC/HCPCS, effective dates, administered/discarded units | Confirmed unit/documentation exceptions | Existing mapping/financial checks are a foundation, not complete coding automation |
| Treatment readiness | Clinical clearance, drug availability, authorization and benefit review evidence | Ready denominator, unresolved prerequisites and staff touches | New bounded ready-plan evidence checks; staff attestations are inputs, not verified clinical decisions |
| Authorization lifecycle | Remaining approved units/dates/sites and renewal follow-through | Delay reasons, age, resubmissions and confirmed dispositions | Integrate established rails; no general payer submission automation now |
| Referral conversion | Referral receipt, missing evidence, responsible owner and completion | Referral-to-ready/treatment elapsed time; denominator and reasons | Future integration; not all unconverted referrals are preventable losses |
| Chair allocation | Ready appointments within chair/time constraints | Feasible completed appointments, idle slots and waiting | New bounded staff-review planner; real demand and baseline needed for improvement claims |
| Staff workload | Clinic-approved load profiles, coverage windows and bottlenecks | Per-slot load/capacity, overtime and service measures | New pooled-capacity planning; no inferred safe nurse ratio, credentials, breaks or payroll |
| Demand and cancellations | Duration variation, arrival reliability and accessible reminders | Out-of-sample error, wait time, access and staff effort | Future probabilistic/operational work; no automatic patient exclusion or overbooking |
| Claims preparation | Required documentation, coding review and submission status | Days-to-submit, accepted claims and corrected errors | Partner with clinical/billing systems; do not infer billability from a financial plan |
| Denial/appeal operations | Correct owner, evidence, deadline and disposition | Incremental collections net of reversal/fees/labor | Existing contract/payment review is partial; full claim/appeal execution is not built |
| Contract-payment reconciliation | Effective signed terms versus final allowed/payment evidence | Supported shortfalls and actual incremental receipts | Existing deterministic models; no automatic claim that a payer owes a flagged amount |
| A/R and patient balances | Reconciled aging, payer/secondary/patient allocation | Mature collectible balances and actual collections | Future integration; distinguish faster cash from new revenue and protect access |
| Treasury/close | Reconcile bank/deposit, claim, credit and liability references | Unmatched balances, close effort, cash accuracy | Source-linked financial layer; no banking authority or accounting-system replacement |
| Staff/admin workflow | Assigned exceptions, deadlines, evidence and escalation | Open age, touches, resolved outcomes and incremental effort | Local work queue exists; hosted task parity and external execution still need work |
| Reporting/quality controls | Source completeness, unknowns, service disruptions and review | Access/safety/service metrics beside financial metrics | Auditability is foundational; no clinical quality decision engine claimed |
| Portfolio standardization | Site/contract/ownership maps, comparison and approved playbooks | Comparable site-level net value, adoption, data coverage and service | Future permissioned MSO view; no automatic data sharing between clinics/holdings |
| Acquisition diligence | Opening balances, contract transferability and historical leakage | Reconciled exposure, one-off catch-up versus run-rate benefit | Future supervised diligence support, not a quality-of-earnings or legal substitute |

No routine opened single-dose-vial pooling, autonomous dose/drug changes or financially driven clinical clearance is part of the optimization plan. CDC describes single-dose containers as intended for one patient/procedure and prohibits pooling leftovers. These are relevant constraints on procurement/waste models. [CDC injection safety](https://www.cdc.gov/injection-safety/hcp/clinical-safety/index.html).

## What we are building now

The new backend increment is a [bounded ready-appointment capacity planner](../../CLINIC_OPERATIONS_PLANNER.md), available through `clinic-operations-plan` and the authenticated local API. It takes source-referenced chair availability, clinic-defined staff-load units, appointment durations/windows/allowed chairs, operational priorities and dated prerequisite attestations. It searches for a feasible allocation, reports withheld/unplaced work and capacity usage, and declares optimality only if its bounded search completes. It does not send bookings, change treatments or verify an authorization with a payer. The first scope is at most 12 appointments, 8 chairs and 96 time slots, with a node limit. It is a testable building block, not the complete operating suite advertised above.

Existing capabilities remain separate: Python financial calculations, inventory/purchasing/funding models, optional probabilistic quote research, local work queues, and hosted financial imports/saved reviews. Clinic identity confirmation was observed for the owner's account; full multi-account authenticated production acceptance, recovery, integrations and operational data handling remain incomplete. No current PHI-readiness claim follows from code or database tests.

## Product sequence and evidence gates

1. **Financial closed loop.** Select one real exception population. Reconcile all reviewed lines to source, record incumbent handling and staff effort, assign every actionable item, and follow corrections through credit/payment. Pass only if finance validates incremental value after all fees and added work; include zero/negative results and existing recoveries.
2. **Readiness and inventory.** Join upcoming treatments to the clinic's actual evidence and usable stock. Measure unresolved reasons, time, rescheduling and availability. No clinical authorization is inferred. Proceed only if incremental findings exceed duplicate-entry and integration cost.
3. **Capacity advisory.** Reconstruct actual chair/staff constraints and baseline schedules before proposing changes. Review deterministic feasibility, then stress uncertain durations/arrivals. Preserve clinician-specified windows and staffing rules. Unused chair time alone is not extra patient contribution.
4. **Integrated execution.** Add approved connectors, task ownership, synchronized correction handling and limited write-back with audit/recovery. Ship one supported stack/version at a time; keep source exports and manual review usable when an interface fails.
5. **Portfolio deployment.** Demonstrate repeatable incremental net value and manageable support across clinics before MSO/PE expansion. Add explicit portfolio grants, role boundaries, comparable cost definitions and group-level reporting; never silently pool contracts or patient records across holdings.

No numerical uplift, price or timetable is declared a validated target. Agree success/stop criteria with the actual clinic before seeing outcomes. Software completion, paid demand and economic efficacy are separate gates.

## Integration feasibility and implementation order

Start with approved, reconciled exports and stable opaque references, not an assumption that FHIR provides every operational feed. Medicare ERAs use X12 835; a remittance is one part of the financial trail, not the supplier invoice, signed contract or bank settlement. [CMS ERA](https://www.cms.gov/medicare/coding-billing/electronic-billing/health-care-payment-remittance-advice).

NextGen documents distinct patient-access and provider/organization APIs, including proprietary operational routes. This illustrates why actual vendor/version permissions, fees and fields must be checked; a public patient API does not establish universal operational write access. [NextGen API](https://www.nextgen.com/api).

Required source streams by expansion stage:

- Finance: quotes/orders/invoices/credits, signed payer and supplier/rebate terms, usable stock, claims/remittance/payment references and service dates.
- Readiness: opaque case linkage, ordered product/units/window, status/evidence/date, authorization applicability and available/reserved drug.
- Capacity: planned versus actual start/end, approved clinical duration/window, chair/equipment restrictions, clinic-approved staff load, coverage/break/credential constraints, reason-coded disruption and unmet ready demand.
- Portfolio: authorized entity/site mapping, permitted cross-site views, consistent chart of accounts/cost definitions, data freshness and join coverage.

Every connector needs reconciliation totals, a data dictionary, immutable source references, corrections/backfill behavior, update latency, unmatched records, export and revocation. Preserve a boundary between an imported assertion, staff approval, executed action and verified result. A saved report is not execution evidence.

The 2024 CMS prior-authorization API/process rule excludes drugs. CMS's drug-specific expansion is described as proposed as of this research. Treat it as a watch item rather than a guaranteed feed. [CMS general FAQ](https://www.cms.gov/initiatives/burden-reduction/overview/interoperability/frequently-asked-questions/general), [CMS drug proposal](https://www.cms.gov/priorities/electronic-prior-authorization/overview).

Appointment and clinical evidence changes the privacy/security boundary. HHS cloud guidance requires the relevant business-associate arrangements and safeguards when ePHI is handled. Supabase separately states that PHI projects require its BAA and HIPAA add-on. Neither document certifies the current DrugTreasury deployment. Start demonstrations with fictional records and agree the real deployment/data handling before collecting identifiable clinic records. [HHS cloud guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/health-information-technology/cloud-computing/index.html), [Supabase HIPAA projects](https://supabase.com/docs/guides/platform/hipaa-projects).

## Economic proof and the later PE pitch

Keep four ledgers of value: recurring operating benefit, one-time working-capital release, financing effect, and service/access outcomes. Deduplicate economic events across price changes, invoices, credits and rebates. Gross charges, allowed amounts, collections, contribution and EBITDA are different measures. Saved minutes count as usable capacity until the practice demonstrates actual cost removal or incremental contribution. Interest savings are not conventional EBITDA, and inventory principal released is not recurring profit.

For each buyer, model break-even as all-in recurring incremental cost divided by eligible changeable spend (or equivalent verified contribution mechanism). Keep fees, staff effort, support/connector costs, lost contract tiers and implementation costs visible. No generic industry savings percentage is assigned to the clinic.

A credible eventual PE data room would contain paid renewals, source-reconciled recurring benefit by site, one-time/cash bridges, blinded service/access measures, implementation/support burden, authorization/data rights, cohort exclusions, complete negative results, security/recovery evidence and the contracted buying entity. Acquisition activity establishes that multi-site buyers exist; it does not establish DrugTreasury demand or justify a valuation. No PE outreach has been performed.
