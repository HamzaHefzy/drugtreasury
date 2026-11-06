# Clinic operations competition and buyer economics

Research date: November 5, 2026. US focus. Product statements below come from vendor or official product documentation; they establish advertised scope, not independent proof of effectiveness. Recommendations, gap hypotheses, price experiments and decision rules are analysis. No outreach was performed. No revenue-based TAM is estimated.

## Decision

DrugTreasury should first prove an independent, auditable drug-to-cash reconciliation and action workflow for independent rheumatology practices with office infusion. Expanding immediately into a complete clinic operating system would enter several established categories at once. A unified dashboard is insufficient differentiation: vendors already advertise integrated clinical, billing, inventory, authorization, scheduling and reporting workflows.

The most consequential competitive finding is that WeInfuse already offers appointment-level treatment margin estimation using current medication pricing and insurance allowables. A margin calculator alone is therefore not a whitespace product. DrugTreasury must demonstrate an economically material difference in realized margin, rebate accuracy, payment reconciliation, exception resolution or cross-vendor neutrality. [WeInfuse estimator](https://weinfuse.com/infusion-center-software/estimator/)

## Market boundaries and count discipline

The addressable buyer is a practice or operating group with purchasing authority, not each rheumatologist, chair or infusion visit. Physicians can share a practice, work at multiple locations, provide no infusions, or operate inside health systems. A specialty headcount multiplied by a software subscription would overstate independently purchasable accounts.

A 2024 research study identified 5,667 clinically active adult rheumatologists and 379 APPs in US Medicare in **2019**. It also found provider growth, contrary to decline anticipated by older workforce forecasts. These are historical, claims-defined counts, not current independent-practice account counts. Do not present the 2015 workforce study's 2025/2030 projections as observed market size. [ACR journal study, open institutional copy](https://escholarship.org/uc/item/27q580zq)

AMA's 2024 practice survey reports 42.2% of physicians across specialties worked in private practice, versus 60.1% in 2012. This supports consolidation as a sales-channel and buyer-authority issue; it does not justify multiplying 42.2% by rheumatologist headcount to produce infusion-clinic TAM. Specialty and infusion ownership distributions require separate validation. [AMA Benchmark Survey](https://www.ama-assn.org/about/ama-research/physician-practice-benchmark-survey)

Build a bottom-up account census only after defining independent ownership, office buy-and-bill, locations, EHR, infusion software, treatment volumes and distributor/GPO. De-duplicate by purchasing entity. Publish verified counts, unknown fields and date coverage rather than an unsupported market-dollar figure.

## Competitive map and implications

| Layer | Official evidence of existing coverage | Implication for DrugTreasury |
|---|---|---|
| Rheumatology EHR / practice management | NextGen markets rheumatology documentation, disease-score trending, infusion-duration/medication-based automated billing, eligibility, claims, patient scheduling and analytics. It says one in two ambulatory rheumatologists uses its solutions/services; this is a vendor claim, not independently validated market share. [NextGen rheumatology](https://www.nextgen.com/markets/specialties/rheumatology) | Retain the clinical record and claim engine. Start with a specific supported EHR/version. A second general scheduling or financial dashboard duplicates incumbent scope. |
| General ambulatory suite | DrChrono bundles EHR, patient engagement, PM and billing; higher tiers add revenue-cycle software and AI/add-ons. [DrChrono pricing](https://www.drchrono.com/pricing/) | Buyers already purchase bundled functionality. Compare incremental outcome with enabling an unused incumbent module. |
| Infusion workflow suite | WeInfuse advertises intake, scheduling/chair management, clinical documentation, medication inventory, pharmacy, claims and reporting. Its FAQ says it complements physician/hospital EHRs. Subscription is based on locations and completed treatments and/or pharmacy deliveries; integrations can cost extra. [WeInfuse FAQ](https://weinfuse.com/about/faq/) | This is the direct category competitor, not merely an integration target. Validate what the practice actually uses and where reconciliation still happens outside it. |
| Treatment economics | WeInfuse's estimator explicitly covers patient responsibility and prospective appointment treatment margin. [Estimator](https://weinfuse.com/infusion-center-software/estimator/) | Differentiate forecast vs actual cash, uncertain vs earned rebates, source lineage and closed exceptions. Do not claim competitors lack margin visibility. |
| Claims and RCM | AdvancedMD publishes software plus full-service RCM; athenahealth says pricing corresponds to organization collections and that it performs administrative RCM work. [AdvancedMD pricing](https://www.advancedmd.com/software-pricing/), [athenahealth cost/value](https://www.athenahealth.com/why-choose-us/cost-value) | Partner for transactions/service execution; prove incremental recoveries without charging twice on pass-through drug revenue. |
| Prior authorization and payer transactions | CoverMyMeds is free to providers/pharmacists, funded through plans, PBMs and manufacturers. Availity Essentials is a free health-plan-sponsored portal for participating payers, with eligibility, authorization, claims and remittances; broader payer coverage has paid tiers. [CoverMyMeds](https://www.covermymeds.com/main//support/general/is-covermymeds-free-to-use/), [Availity documentation](https://essentials.availity.com/availity/help-open/oxy_ex-1/onb-essentials-provider-help/about_availity/_topics/c_multi_payer_portal.html) | A PA tracker faces free alternatives. Value would be reducing re-entry and linking verified authorization scope/expiry to scheduled treatment and purchased stock. Confirm medical-benefit workflow and payer coverage case by case. |
| GPO / distributor economics | McKesson's Onmark describes specialty contracts, performance-based opportunities, purchasing/utilization analysis and participation criteria. Besse describes drug ordering integrated with WeInfuse. [McKesson GPO](https://www.mckesson.com/stories-insights/how-specialty-group-purchasing-organizations-support-independent-care/), [Besse integration](https://www.besse.com/weinfuse) | Supplier portals and representatives are incumbents. Neutral multi-distributor actual economics may matter, but data rights, contract access and trust are prerequisites. |
| Rheumatology distribution network | Cornerstone's own partnership page advertises drug/biosimilar purchasing, practice technology and nationwide Metro Medical distribution, serving over 1,300 independent rheumatology providers. This is a network's provider claim, not independent clinic count. [NORM Ventures / Cornerstone](https://norm-ventures.com/cornerstone-gpo/) | Networks can be channels and competitors. Do not assume an independent financial recommendation engine will obtain every rebate contract or be welcomed by suppliers. |
| Capacity optimization | LeanTaaS iQueue explicitly analyzes demand, appointment patterns, treatment duration, chairs, staffing and pharmacy constraints. Its outcome/ROI claims are vendor-reported and not adopted as DrugTreasury benchmarks. [iQueue](https://leantaas.com/products/infusion-centers/) | Capacity optimization is an established specialist category, particularly relevant to health-system sales. A basic chair-utilization chart is weak differentiation. |
| Staffing | QGenda markets ambulatory nurse/staff scheduling, resource coordination and capacity visibility. [QGenda ambulatory](https://www.qgenda.com/ambulatory/) | Integrate schedules and model demand before building credentialing, payroll, shift swaps or a labor-management suite. |
| Low-cost scheduling substitute | Homebase publicly prices general shift/time tools at low per-location subscriptions. It is a price anchor, not evidence of clinical suitability or PHI capability. [Homebase pricing](https://wf.joinhomebase.com/pricing) | Basic staffing administration is unlikely to support premium clinical-platform pricing by itself. |

## Additional direct counterevidence

SureCost advertises multi-vendor purchasing, contract-price enforcement, GPO alignment and invoice-to-PO matching before payment; its broader supply platform also advertises surfacing rebate opportunities before expiry. This directly overlaps invoice reconciliation and neutral purchasing visibility. Its pharmacy positioning does not prove suitability for every physician-office workflow, but DrugTreasury cannot claim these functions are absent from the market. [SureCost vendor network](https://www.surecost.com/pharmacy-vendors), [Smart Supply](https://www.surecost.com/smart-supply-pharmacy-procurement-software)

SPN explicitly advertises contract-performance analytics, real-time Besse purchase information and rebate optimization for rheumatology. Specialty Networks' United Rheumatology page explicitly includes a practice-specific purchase tracker for buying patterns, utilization and rebate payments, alongside distributor choice. Neither source proves deadline or submission tracking is missing. [SPN rheumatology](https://www.specialtypracticenetwork.com/rheumatology), [United Rheumatology / Specialty Networks](https://specialtynetworks.com/rheumatology-backup/)

WeInfuse advertises verification of insurance/network/authorization requirements, intake task tracking/logging and scheduling/treatment-note controls based on effective, completed tasks. A second readiness checklist is already overlapping. [WeInfuse pretreatment](https://weinfuse.com/infusion-center-software/pretreatment-workflow/)

Discovery must name one unresolved handoff and demonstrate it with an actual case: for example, the GPO reports an expected rebate but the clinic cannot tie it to a specific settlement credit; the existing payment queue cannot apply a particular signed amendment; or an invoice exception is detected but nobody owns supplier disposition. These are possible service/configuration gaps, not established missing software features. Ask staff and their incumbent representative to resolve the case using their existing tools first. Record their result and time before assessing DrugTreasury's increment.

## What might be a true gap

The following are **testable hypotheses**, not verified competitor absences:

1. **Realized treatment contribution with evidence.** Join ordered drug, receipt/invoice, lot and wastage, administration units, claim line, remittance, contractual adjustments, patient payment, credit and rebate. Distinguish estimated allowable, posted payment, actual cash and unearned rebate. Expose unmatched records, not false precision.
2. **A financially accountable work queue.** Each underpayment, missing credit, expiring authorization or unmatched vial has an owner, due date, amount at risk, evidence packet and resolution. Record money recovered and time spent. Existing report counts do not prove existing resolution capability.
3. **Forward cash exposure across systems.** Surface scheduled treatments lacking verified coverage or available stock, supplier payment dates before expected cash, and concentration in uncertain receivables. Avoid autonomously canceling care or substituting therapy based on margin.
4. **Neutral multi-location/multi-distributor reconciliation.** Normalize contracts and actual invoices across acquisitions and sites, preserving restrictions and confidence. An attractive feature is useless if vendor contracts prohibit the needed data use or export.

A pilot should compare DrugTreasury against an experienced practice manager using the existing stack, including its unused modules. If the same result is produced in a short incumbent report/export, count that as duplication, even if DrugTreasury looks cleaner.

## Public prices and willingness-to-pay proxies

These are observed vendor prices or explicitly labeled economic proxies, not evidence that clinics will buy DrugTreasury.

| Source | Publicly verified amount / pricing basis | Proper interpretation |
|---|---|---|
| AdvancedMD | Medical specialties: **$429–$1,070/provider/month**; RCM services **4–8% of collections**. Mid-level clinician or higher counts as provider. [Official page](https://www.advancedmd.com/software-pricing/) | A published broad specialty range, not a rheumatology quote or an acceptable add-on budget. RCM includes services and core software, so do not equate its fee with analytics SaaS willingness to pay. |
| Homebase | Basic **$0**, one location/up to 10 employees. Monthly Essentials **$30**, Plus **$70**, All-in-One **$120**, per location; displayed annual-billing rates **$24/$56/$96**. [Official pricing](https://wf.joinhomebase.com/pricing) | A substitute-price anchor for general shifts/time/HR. Not a clinical staffing quote. Search retrieved the official page; a later direct fetch returned 502, so reconfirm before using in a procurement decision. |
| CoverMyMeds / Availity Essentials | **Free** provider tools under the sponsorship/participating-payer conditions above. | Strong downward pressure on standalone submission/tracker pricing; integrated verified workflow may still command payment. |
| WeInfuse | Location + completed-treatment and/or delivery subscription; **no exact dollar amount publicly verified**. | Location plus volume is a relevant packaging pattern; obtain real contract comparisons during a pilot. |
| NextGen, QGenda, LeanTaaS, athenahealth | **No exact relevant dollar quote verified** in these official sources; athenahealth states collections-linked pricing. | Do not substitute pricing-directory estimates or imply a minimum contract. |

DrChrono's current official page requests quotes; its published extended-lab integration add-on is **$30/provider/month**, and migration fees depend on data format. This demonstrates that add-ons and portability can add costs, but says little about a clinic's budget for an independent financial layer. [DrChrono pricing](https://www.drchrono.com/pricing/)

BLS's May 2024 wage release lists medical assistants' median hourly wage at **$21.25**. At that wage alone, five hours saved weekly over 52 weeks equals **$5,525/year** (analyst calculation, excluding benefits/overhead). Time savings create cash value only if usable capacity, overtime or hiring changes; scattered minutes are not payroll savings. [BLS historical release](https://www.bls.gov/news.release/archives/ocwage_04022025.pdf)

AMA reports roughly 13 weekly hours of physician/staff time on prior authorizations in its latest surveyed population. This indicates administrative burden, not rheumatology-specific reachable savings, and cannot all be attributed to a new tool. [AMA report](https://d8.ama-assn.org/about/leadership/delays-reforming-medicare-prior-auth-harm-patients)

A defensible value model is: verified additional cash collected + credits/rebates actually received + documented avoided loss + usable labor/capacity benefit − implementation effort − operating/integration fees. Exclude accelerated collections from permanent earnings improvement; model working-capital benefit separately. Do not count a recovered underpayment twice as both revenue and margin.

## Integration, portability and lock-in

NextGen's API documentation distinguishes read-only patient-access FHIR APIs from provider-organization APIs: its Enterprise offering describes 800+ routes, including read/write EHR and PM transactions using proprietary JSON. Public patient access does not establish free access to the practice's financial/operational data. [NextGen API](https://www.nextgen.com/api)

WeInfuse's integration article describes API/HL7 connections and practice EHR source-of-truth behavior for demographics and insurance, including billing messages back to EHRs; named examples include Centricity, CareCloud and eClinicalWorks. The article is older, so verify each present vendor/version/field contract rather than treating its examples as current guaranteed availability. [WeInfuse interoperability](https://weinfuse.com/integrations-interoperability-at-weinfuse/)

Certified-health-IT EHI export rules cover single-patient and population information in computable formats with format documentation. They do not themselves guarantee a production financial feed, write access, invoice/GPO-contract exports or a common import schema. [ASTP/ONC EHI export](https://healthit.gov/test-method/electronic-health-information-export/)

For each target stack, require a real sample and reconcile totals before promising an integration: patient identity; appointments; administrations; NDC-to-HCPCS units and effective dates; invoice/credit lines; claims/835/837 references; patient payments; rebate contract tiers and settlement statements. Document update latency, deletions, corrections, historical backfill, interface fees and vendor approvals. Retain source hashes/IDs and an explicit unmatched queue.

Product contracts should specify clinic ownership and permitted use, machine-readable full export with data dictionary, attachments and history, termination assistance and deletion timelines. Avoid recreating the same dependency being criticized: DrugTreasury needs an export and a replaceable connector layer. Distribution partnerships should preserve a transparent funding/conflict policy.

## Build / partner / buy

| Capability | Recommended route | Reason / trigger to reconsider |
|---|---|---|
| Drug-to-cash ledger, source lineage, unit normalization, confidence and exception ownership | **Build** | Core differentiated knowledge; accuracy and economic outcomes must remain observable. |
| Rebate accrual/settlement reconciliation | **Build narrowly with authorized contracts** | Potential wedge, but only where actual terms and settlement evidence exist. Show unknowns explicitly. |
| EHR/PM connectivity, clearinghouse transactions, payer network access | **Partner/integrate** | Network reach and vendor approvals exceed a small product's scope; assess all-in interface economics early. |
| Prior authorization submission and medical-benefit service execution | **Partner** | Use established transaction rails and specialized services; build linkage/visibility where outcome improves. |
| Clinical record, medication ordering, prescribing and infusion documentation | **Retain incumbent / integrate** | High switching cost and clinical scope; no demonstrated replacement advantage. |
| Basic staff scheduling, payroll, credentialing, timekeeping | **Buy/integrate** | Mature adjacent capabilities; demand forecasting can be an eventual focused extension. |
| Cross-system capacity simulation tied to verified economics | **Build only after finance wedge works** | Needs reliable durations, demand, nursing constraints and write-back workflow; compete with existing optimizers. |
| Security identity, audit infrastructure, messaging and commodity analytics components | **Buy components** | Invest differentiation in reconciliation; still validate end-to-end obligations and suitability. |

“Buy” means procure a component/service, not acquire a company. No acquisition case or vendor commercial availability is established here.

## ICP and go-to-market experiments

Recommended initial ICP hypothesis: physician-owned rheumatology group with an existing office infusion business, one to several sites, an empowered practice administrator/owner, a named billing/inventory lead, accessible invoice/remittance exports and visible spreadsheet reconciliation. Prefer enough complexity to create repeatable exceptions without hospital procurement. Provider-count thresholds are less useful than drug spend exposure, transaction volume, fragmentation and authority; establish thresholds from observed pilots rather than invented revenue bands.

Buyer: owner/managing partner approves; administrator champions; billing/inventory staff determine adoption; finance validates benefit. Larger MSOs may offer multi-site leverage later but introduce security, standardization and procurement demands. Avoid making greenfield centers the only validation population: they cannot prove a differentiated reconciliation benefit against a functioning incumbent stack.

Proposed experiments (not actions taken):

1. **Workflow and substitution audit:** observe 8–12 consenting practices across two common stacks. Ask for their last closed-month reconciliation and exception workflow. Classify missing capability vs unconfigured module vs staffing problem. Stop if the dominant need is training on existing software.
2. **Retrospective paid diagnostic:** with permitted, minimal data, reconcile 60–90 days for 3–5 practices. Deliver evidence-backed exceptions, not estimated savings. Track import labor, false positives, collectible amounts, staff acceptance and days to resolution.
3. **Price test:** use the repository's already bounded offers as the starting hypotheses: **$1,500** documented-contract payment sprint, **$750** selected-order invoice closeout, and conditional **$600** rebate closeout. These are proposed DrugTreasury experiment prices, never competitor prices or validated demand. Preserve the documented scope/data gates and actual collection runout. Test acceptance of one comparable offer before varying price. Record signed acceptance/deposit and objections; compliments and survey intentions do not establish willingness to pay. See `docs/PAID_PILOT_OFFERS.md` (November 4, 2026).
4. **Recurring conversion:** after verified results, test a location fee plus a transparent volume allowance, with all-in connector costs and a cancellable 90-day pilot. Do not promise a percentage of drug revenue. Calibrate price against conservatively realized, attributable benefit and operational burden.
5. **Expansion gate:** add authorization-to-infusion readiness or capacity planning only if existing customers repeatedly request it, data access is workable and a second paid workflow shows incremental value. A platform vision should follow demonstrated expansion purchases.

Decision gates should be set before data inspection. Example analyst targets: reconcile at least 95% of eligible transaction value with remaining uncertainty explicit; obtain practice-approved resolution of high-value exceptions; demonstrate positive net benefit after implementation and review labor; secure multiple paid renewals and identify a repeatable channel. These are proposed acceptance criteria, not industry benchmarks. Distinguish economic rejection from a failed connector so product demand is not confused with data-access failure.

## Material uncertainty

There is no direct buyer interview, procurement quote, current independent infusion-practice census or measured DrugTreasury impact in this research. Vendor scope can exceed deployed capability, while hidden incumbent modules can narrow apparent gaps. Pricing is public where stated, but the relevant multi-system total cost is mostly negotiated. The critical unknowns are access to actual rebate/credit data, ability to match treatment-to-payment correctly, exception collectability and whether administrators will pay for another operational surface. These require paid, evidence-producing pilots before a broad clinic-platform investment.

Repository context reviewed: `docs/ADDITIONAL_OPPORTUNITIES_2026-11.md` and `docs/PAID_PILOT_OFFERS.md`. Their warnings about incumbent duplication and unvalidated prices are retained; this report adds market context rather than claiming those proposed offers are validated.
