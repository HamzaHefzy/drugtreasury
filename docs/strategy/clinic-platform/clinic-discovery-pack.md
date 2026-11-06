# DrugTreasury clinic discovery and pilot decision pack

Prepared November 5, 2026. A practical discovery guide synthesized from [clinic operations](operations-research.md), [competition and buyers](competition-and-buyers.md) and [PE/MSO economics](pe-and-economics.md). Proposed questions and acceptance terms below are for agreement with a clinic; they are not validated benchmarks, agreed customer terms or a legal contract. No outreach has occurred.

## Meeting outcome and opening

Use a 60-minute meeting to select **one unresolved, measurable job**, identify its accountable owner and decide whether a bounded pilot is feasible. Invite the administrator and the person who performs the work; include the owner/budget holder and finance reviewer for the decision portion. A slide presentation should not replace an incumbent workflow demonstration.

Suggested opening: “We are testing whether a source-linked exception review can resolve work your current systems leave unfinished. We need to understand one recent example, what your existing tools already do, what information is available and who would act on a finding. We will distinguish potential exceptions, confirmed changes and actual financial results.”

| Time | Activity | Capture before moving on |
|---|---|---|
| 0–10 min | Describe one recent supplier-credit, payment, readiness or capacity problem | Trigger, date range, workflow owner, operational consequence; no identifying case details needed initially |
| 10–25 min | Staff demonstrate current report and follow-through using synthetic or clinic-controlled approved examples | Systems used, fields, current queue, handoffs, known exceptions, elapsed work time |
| 25–40 min | Follow one example from source to disposition | Missing evidence, duplicate work, authority to act, outcome that remains unresolved |
| 40–50 min | Choose one eligible cohort and measurement method | Included/excluded population, available exports, comparison, runout, burden |
| 50–60 min | Agree ownership and a next decision | Signer, payer, data approver, operator, finance reviewer, prerequisites and no-go conditions |

## Role-specific meeting script

Ask only the questions relevant to the selected job. Answers should describe observed work, not speculative savings.

**Owner/managing partner**

- “Which unresolved operational or financial issue would you authorize a small project to fix? Show the consequence in a recent closed period.”
- “What purchasing, payer-contract or staffing decisions can this entity actually change, and which are controlled elsewhere?”
- “What would justify paying again after the review? Who can sign, from which budget, and who can stop the project?”
- “Which clinical and patient-service conditions must be preserved?” Keep treatment choice with qualified clinic staff; do not position financial findings as treatment instructions.

**Practice administrator**

- “Walk through yesterday's queue. Where does work leave the EHR, infusion suite, RCM service or supplier portal?”
- “Which spreadsheet exists because a system lacks information, and which exists because a configured feature is unused?”
- “Who gathers files, resolves identity/unit mismatches, works each exception and covers absences? How much time can they commit?”
- “Can your incumbent or account representative answer the same question now? What is their response time and added cost?”

**Infusion lead/charge nurse**

- “At your readiness cutoff, who confirms the order, authorization/date/units/site, required review and stock? What does unknown mean?”
- “Show the last preventable deferral and the last clinically necessary hold. How are their reasons distinguished?”
- “For capacity, what limits the day: chairs, nursing workload, pharmacy, documentation, eligible demand or authorization? Are actual timestamps reliable?”
- “Which observation, turnover, nursing skill, break, treatment-window and escalation rules must a shadow analysis obey?” Do not infer a universal nurse-to-chair ratio or pool single-dose-vial leftovers.

**Biller/RCM lead**

- “Show the same service population in your present underpayment/denial queue before seeing our findings.”
- “Which signed rate exhibits and amendments determine expected allowable? Can you distinguish payer payment, patient responsibility, secondary activity, reversal and recoupment?”
- “Which cases are already being pursued, outside deadlines, or lack an interpretable rule? Who approves and submits a correction?”
- “How will a posted adjustment be tied to payment, and how will we establish that it would not have occurred anyway?”

**Potential MSO COO/CFO/controller**

- “Which legal entity contracts and pays? Which sites, professional entities and supplier accounts are actually within your management and data authority?”
- “Which contracts are transferable or shareable? Does pooling information across sites require separate approval?”
- “What is already standardized, and what changes by site, payer, supplier or contract period?”
- “Who approves the accounting bridge separating recurring consumed-drug cost improvement, catch-up credits, inventory/A/R cash release and implementation expense?”
- “What evidence from a single site would justify replication? What security/procurement gates and local approvals remain?” Sponsor interest is not operating-company purchasing authorization.

## First request: metadata and format, not a patient cohort

Begin with a clinic-completed summary or screen-share in its controlled environment. Ask for approximate **aggregate** monthly eligible treatments, completed/canceled visits, purchases, invoice/credit counts and claim-line counts; sites and responsible teams; EHR/PM/infusion/RCM/supplier/GPO names and versions; export/report names, available date ranges, refresh frequency and export permissions. Rounded ranges are sufficient. Suppress small cells or distinctive breakdowns that might identify someone; aggregation is not automatically anonymity.

Request a **fabricated export-format sample**: header row, data types, a few invented rows, field definitions, unit conventions, status list, timezone, sample duplicate/reversal representations and example source totals. Do not merely remove names from a real file and call it synthetic. If fabrication is impractical, inspect the format on a controlled screen-share first; agree an approved method before receiving any real sample.

For finance, initially ask whether signed contracts, invoice/credit references and remittance exports exist—not for their contents. For readiness, ask whether effective dates, approved units and task timestamps are exportable. For capacity, ask whether arrival/seated/start/end/release times and staffed-chair availability exist, plus aggregate missingness. Do not request full charts, patient contact lists, bank statements, portal credentials or production EDI at this stage.

Describe the next step as “confirm schema and authority,” not “send us your patient file.” No PHI or confidential contracts should be requested through ordinary email or the fictional public portal. Later data transfer follows a named approved location, authorized users, retention/deletion terms and required agreements. Tokenized records may remain PHI; do not claim otherwise.

## Later authorized cohort: choose one lane

Common data contract: agreed site/account and period; inclusion/exclusion rules; immutable source-row IDs; clinic-generated join token where needed; schema/version; event and export timestamps; timezone; field provenance; source row/value totals; missingness; correction/duplicate/reversal handling; permitted uses and access roster. The clinic retains any identity crosswalk unless expressly needed and authorized. A stable token reduces exposure but is not an exemption from safeguards.

| Lane | Minimum authorized evidence | Exclude or defer |
|---|---|---|
| **Finance: invoice closeout** | Exact NDC/package/UOM/quantity; supplier/account/site; contemporaneous firm quote or executed order; applicable terms/effective dates; landed charges/discounts; receipts, partial shipments, returns; invoice and credit IDs/dates; application/settlement state | No patient data if actual source fields contain none. No reconstructed “best price,” hypothetical alternative supplier or rebate percentage without eligibility evidence |
| **Finance: documented payer payment** | Signed applicable contract/amendment and authority to use it; plan/network/site/service date; HCPCS/modifiers/units; claim/line IDs; charges, allowed amount, payer payment, patient responsibility; CARC/RARC or equivalent; adjustments, reversals, secondary activity; prior work state and deadlines; later payment reference | Claims without interpretable terms receive missing-evidence status and no monetary recovery claim. The repository's narrow synthetic 835 parser is not a production EDI receiver |
| **Finance: rebate closeout** | Signed program terms/amendments; enrollment/site/account eligibility; thresholds, exclusions and returns; earning/submission periods; purchases; current GPO report; submission/acknowledgment evidence; actual credit/payment matches | No earned accrual from projected percentages. Compare SPN/United Rheumatology's existing tracker before adding another register |
| **Readiness** | Case/order token; scheduled date/site; ordered drug/code/units; order/review status; authorization scope, validity and remaining units; benefits-verification timestamp; required-task status/history; stock ownership/receipt/reservation; reason-coded disruption and owner | No autonomous submission, clinical clearance, cancellation or patient messaging. Unknown stays unknown; approval does not guarantee payment |
| **Capacity: retrospective shadow review** | Tokenized appointment/status history; actual arrival, seating, treatment start/end and chair release; treatment type and clinic-approved observation/turnover rules; usable staffed chairs by interval; nurse shifts/breaks/skills/workload constraints; reason-coded cancellations; aggregate eligible unmet demand | No automatic booking/overbooking, clinical triage or universal staffing ratio. Do not infer spare capacity from unstaffed empty chairs |

Use only the fields needed for the selected lane. Finance does not require an entire chart by default; a capacity review does not require patient names or diagnoses by default. If a missing field blocks interpretation, report the limitation and re-scope before expanding access.

## Incumbent comparison: the test that decides whether to proceed

Freeze a complete eligible cohort and export/snapshot of the current queue **before** revealing DrugTreasury findings. Preserve zero-difference, unfavorable, missing-evidence and excluded records. Ask the current operator, and where appropriate its vendor representative, to perform the same job using deployed tools. Record settings, optional modules, extra fees and staff minutes.

Explicit comparisons: WeInfuse for margin/readiness/inventory; SureCost for purchasing, invoice and GPO alignment; SPN/United Rheumatology for rebate/purchase tracking; existing RCM for payment exceptions; QGenda/LeanTaaS or current scheduling workflows for capacity. Product advertisements establish overlap, not deployed performance. Sources and limitations are in [competition and buyers](competition-and-buyers.md).

Tag each finding as already known/being worked, reproducible by incumbent, genuinely new and actionable, unsupported, or disputed. “New” requires staff confirmation and source evidence. A cleaner duplicate dashboard is not incremental recovery. Where incumbent functionality is sufficient but unused, record training/configuration as the alternative and compare its burden with DrugTreasury.

## Authority checklist to complete in the meeting

| Decision | Named person and entity to record |
|---|---|
| Signs scope / can terminate | Authorized owner or delegated officer; legal contracting entity |
| Pays | Budget holder, cost center/entity, invoice approver; do not assume sponsor pays |
| Approves data access/use | Practice/MSO data owner and required privacy/security approver; rights for contracts and each participating site |
| Supplies exports | Named system administrator/report owner; vendor approval/interface fee owner if relevant |
| Executes actions | Biller, purchasing lead or readiness lead; DrugTreasury findings alone do not submit appeals/orders or change care |
| Validates outcome | Controller/bookkeeper/CFO plus operational lead; clinical lead signs service constraints |

No pilot starts while any essential role is vacant. Credentials should remain personal/authorized; file export access is not permission to act in payer or supplier accounts.

## One bounded pilot scope to agree

**Selected-order invoice closeout, one location and one supplier/account.** Use the existing proposed offer in `docs/PAID_PILOT_OFFERS.md`: up to five exact NDC/package combinations, 100 invoice lines and ten exception packets. Its stated price remains an unvalidated proposal; this pack adds no price claim. Delivery target is five business days after accepted inputs, with one 30-minute supplier-disposition review within 30 days. The practice performs supplier contact and decides any purchasing action.

Deliver a signed-off scope sheet and complete manifest; source/term/UOM mapping; quote/order-to-invoice reconciliation and charge allocation; missing-evidence register; supported exception packets with owner and source-supported deadline; matched credit/disposition register; staff-time and net-value scorecard. Record credit issuance, application and cash separately. No recovery guarantee, new supplier connection, broad contract parser, patient workflow or automatic renewal is included.

Before acceptance, inspect the required source bundle and return an explicit accept/re-scope/decline decision. If terms or references cannot support the calculation, do not convert uncertainty into a monetary exception. State transfer location, authorized users, retention/deletion and confidentiality terms separately; this description is not a legal contract.

## Exact success and stop rules: fill in before data inspection

Agree the blanks below in writing. No universal savings, accuracy or utilization benchmark is assumed. A blank makes the pilot **not accepted**.

- **Population:** site/account ___; exact products ___; invoice dates ___; eligible line count/value ___; inclusion/exclusion reasons ___. Every submitted row must be accounted for as included, excluded, duplicate/reversal or missing evidence; totals must reconcile or discrepancies be explicitly unresolved.
- **Baseline:** incumbent queue/report snapshot ___ at ___; existing actions ___; comparison operator ___; complete source bundle accepted by ___ on ___. Already-worked recoveries are excluded from incremental benefit unless a separately documented change establishes attribution.
- **Burden:** maximum added clinic minutes ___ and delivery hours ___; agreed loaded staff-cost basis ___; pilot fee/other costs ___; approved review cadence ___. If the cap is reached, stop and obtain a re-scoped commitment before continuing.
- **Evidence standard:** no monetary flag without an applicable source-backed rule and exact product/unit/period match; each actionable item must have a named owner and next action. Unresolved evidence remains a separate state. A finding rejected by the clinic reviewer cannot be counted as confirmed value.
- **Outcome:** minimum incremental net benefit ___ by runout date ___; permitted benefit basis ___ (for example, an attributable applied credit); reversals/returns treatment ___; finance approver ___. Net benefit subtracts all agreed incremental fees and staff burden and counts each economic event once. Detected variance alone is not benefit.
- **Service guardrail:** selected locally observed measures ___; maximum permitted deterioration ___; reviewer ___. Any suspected safety issue immediately returns to clinic authority; the pilot makes no treatment decision.
- **Continuation decision:** named buyer ___ will decide stop, re-scope or a separately priced continuation on ___. Renewal is a separate sale, not assumed from diagnostic delivery.

**Stop/decline immediately** if access or contract rights are absent, no authorized operator can act, required terms cannot be interpreted, the same cases are adequately handled by incumbents with lower burden, or the task requires unapproved clinical/purchasing/account action. **Stop or re-scope at the agreed review** if burden exceeds its cap, service guardrails fail, or net value falls below the agreed minimum. **Not yet proven** applies when credit/payment runout remains open; it is neither success nor a reason to annualize potential value. One unusually large catch-up correction does not establish recurring subscription economics.
