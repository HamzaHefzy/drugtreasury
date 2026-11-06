# Company execution map

DrugTreasury's initial paid-value hypothesis is an evidence-linked financial exception workflow for infusion practices. Broader clinic optimization is a staged expansion, not an assertion that the product already runs a clinic. [Market research and competitors](strategy/clinic-platform/README.md) describes overlap and unvalidated assumptions.

| Company function | Next deliverable | Can engineering complete alone? |
| --- | --- | --- |
| Product | Import → saved review → assigned action → resolution evidence, with source lineage | Software and synthetic validation yes; real workflow acceptance requires staff |
| Financial integrity | Trusted source ingestion, corrected evidence history and deduplicated after-cost result measurement | Software yes; invoice/credit/payment identity rules require clinic samples |
| Models | Frozen prospective quote labels, context support checks, interval/risk scorecards versus last-quote baseline | Pipeline yes; actual supplier history and later outcomes require suppliers/clinics |
| Operations | Documented readiness and constrained capacity proposals, persisted approval and audit trail | Software yes; clinical release/staffing/priority policy must come from authorized clinic staff |
| Security | Tenant tests, object immutability, least privilege, incident/recovery evidence | Code/tests yes; service contracts, approved environment, BAA and operational signoff require accountable humans |
| Commercial | One narrow workflow compared against the incumbent process; net value after staff time and fees | Discovery pack and measurement design yes; interviews, buying authority and willingness to pay require people |
| Integrations | Practice-approved invoice/remittance/PM adapter with explicit vendor permissions | Adapter scaffolding yes; vendor access, data rights and sample exports require permission |
| Company operations | Deployment ownership, support expectations, legal contracting and procurement scope | Documentation yes; agreements and responsibility acceptance require humans |

## Information to bring from clinic meetings

1. Who owns acquisition, billing, cash posting and exceptions, and who can approve software/data access?
2. Which recurring exception costs the most time or money, and how is it handled today? Ask for a worked **fictional** example first.
3. Which supplier invoice/quote, remittance/contract and credit exports can be shared under an approved process? Obtain field dictionaries before requesting records.
4. How are drug/package units, invoice lines, credit identities, service dates, payer outcomes and payment dates represented? What is the source of contractual terms?
5. What counts as resolved, and what independent evidence establishes actual collection or credit, with no double counting?
6. Which incumbent product already handles this, what remains unresolved, and what would justify paying to change the workflow?
7. Who authorizes clinical readiness, staffing capacity and scheduling priorities? Financial comparisons must not substitute for those decisions.

Use the [discovery pack](strategy/clinic-platform/clinic-discovery-pack.md) and [data-entry guide](CLINIC_DATA_ENTRY.md). Do not request patient charts, names, dates of birth, MRNs or member identifiers through email, GitHub or the example website. Production handling is subject to the approved environment and contractual gates.
