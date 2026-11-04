# DrugTreasury pilot portal 0.3

The five primary destinations are Today, Purchasing, Treatment Economics, Payments and Research. Purchasing groups review, quotes, inventory and cash; Research groups public benchmarks and supplier forecasts. Clinic setup and Sources & Evidence are utility links. The eleven underlying screens are: Practice Overview, Purchase Review, Procedure Economics, Quote Predictor, Supplier Quotes, Stock & Inventory, Cash Planning, Payments & Outcomes, Market Watch, Clinic Onboarding, and Evidence Library. The temporary logo is web/logo.svg.

Run `python3 -m drugtreasury web-demo --port 8765` and open `http://127.0.0.1:8765/#dashboard`. Use `python3 -m drugtreasury build-demo /path/to/site/dist` for the owner-private hosted build. UI records contain example data and persist only in that browser. The hosted calculator executes the exact backend Python source; it does not connect to private clinic records or automatically place an order.

## Connected operations

- Add a quote or import quote CSV. Imports require the exact downloaded header, existing selected case IDs, identical NDCs and unique quote IDs. The full import is validated before any state changes. Quoted dates, expiry, delivery, supply, package cash, contribution and financing are checked by Python.
- Update usable, unreserved stock in the verified billing unit, with count date and source. The existing stock cost remains in contribution; remaining purchase quantity is rounded to whole packages. Planning positions do not book receipts or reserve stock. The persistent backend ledger separately handles invoice-backed receipts/consumption.
- Review exact price ceilings and an eligible same-NDC alternative. Independent reviews do not reserve shared supply or cash. The portfolio engine handles shared resources and the dated funding envelope.
- Record a purchase outcome against a pre-review intended baseline. Require comparable product, quantity, execution dates, invoice reference, all-in cost, credits, lost rebates and extra staff time. Keep provisional rebates provisional; allow negative benefit. This is arithmetic on entered evidence, not automated invoice authentication, bank matching or causal proof. Saved outcome records retain the input hash.
- Balance an entered payment worksheet, keeping receivables and contractual adjustments separate from cash. A balanced worksheet does not post a remittance or confirm a bank deposit.
- Export quotes, stock positions, outcome records, the workspace, market evidence and meeting templates. Never upload raw 835, patient schedules, MRNs or patient-linked dates to this demo.

## Clinic preparation

CLINIC_CHECKLIST.md lists exact meeting questions, export fields, owners, privacy boundaries and a four-cycle purchasing pilot. PROSPECTIVE_TEST.md explains the different cadence of clinic purchases and quarterly CMS observations. Templates are meeting aids; only the quote CSV template is currently wired to a portal import. The authenticated backend API and existing CLI accept additional documented intake formats.

## Public-market shadow test

`python3 -m drugtreasury market-monitor --history data/public/cms_history.csv --state-dir data/market`

The first live check on November 3, 2026 captured the official October 2026 final price archive and froze fourteen Q1 2027 predictions before that target was captured. Repeated downloads with identical bytes create no new source observation or prediction. The immutable SQLite registry retains original source vintages, exact training datasets, protocol hashes, model parameters and predictions. Its public `state.json` export has a corruption-detection checksum and can restore a new empty registry. The checksum is not a cryptographic signature or independent attestation. Source ZIP bytes remain in the ignored local sources directory. Git preserves published snapshot versions.

Actual newly published target prices are matched by HCPCS and dosage. First captured comparable outcomes determine the primary score; revisions stay separate. Missing or changed units are reported as unmatched, not scored as declines. Distinct protocols are not pooled into an inflated score. Published benchmark changes are observed facts, separate from shadow warning predictions and from actual clinic cash.

The historical-tail warning flagged 19/22 declines with 53 false alarms and three misses. The pooled chronological logistic challenger flags 17/22 with 32 false alarms and five misses. This is a specificity/sensitivity tradeoff on explored revised data, not a validated resolution. No operational forecast approval is granted. A proposed screening protocol requires new observations over multiple target quarters, adequate decline events, precision >=50% and recall >=80%, followed by external review; sample counts and target misses remain visible. These are product hypotheses, not industry standards.

A Codex heartbeat is configured for Fridays at 9 a.m. local/Eastern time for ten runs, starting November 6, 2026. It checks public sources and preserves evidence, publishing material updates without broadening Site access. It stays quiet on unchanged non-actionable state. Local automation requires the Codex execution environment to be available; this is not a continuously hosted clinic integration.

## Combined current-batch cash planning

Cash Planning now evaluates the actual current portal cases and quotes, with an explicit acquisition budget, opening cash, reserve and example supplier due date. It requires all selected cases to be covered, including whole-package inventory, margin floors and dated funding. Results become stale when quotes or stock change and must be recalculated. The initial Orencia/Benlysta exceptions correctly block a complete plan. With fictional B prices of $900 and $545 respectively, the original five-case inputs yield $8,580 purchase cash at $10,000 opening cash and $1,000 reserve; $8,000 opening cash cannot fund that batch. The small $100/$110 tutorial remains available in a disclosure.

This adapter supports distinct selected NDCs and unopened whole-package stock with exact package-cost precision. Shared-NDC cohorts and partial stock require the source-level backend portfolio request. The example derives collection dates at 45/90 days after service; production integrations must supply verified payment and receipt timing rather than treating a quote as proof of those terms. The explicit financing-day assumptions remain separate from calendar settlement.

## Supplier and procedure workbenches — 0.4

Open `#procedure` to test five selected infusion examples with drug and administration collections, direct operating costs, overhead, stock, financing and a cash reserve. Open `#supplier` to compare three transparent supplier models on fictional history, inspect chronological baseline errors and export a reproducible draft. The procedure workbench can use the Ruxience forecast, subject to matching dates and quantity. It cannot convert an exploratory forecast into a current firm quote. See [SUPPLIER_PROCEDURE.md](SUPPLIER_PROCEDURE.md) for the exact schemas and private prospective trial.

The 0.4 practice-desk design uses a forest/ivory palette, serif page titles, a single purchasing ledger and exception queue, and contextual local links. The quote book includes drug/supplier search and a needs-review filter. Research and forecast claims stay outside the main purchasing workflow.


## Evidence desk · 0.5

The Lovable-informed visual design is integrated into the existing portal: self-hosted Newsreader/IBM Plex fonts, a white and soft-sky clinical palette, navy text, blue actions, horizontal primary navigation, grouped secondary pages and a mobile section selector. The tested financial engine and complete cash batch remain in place.

Clinic setup → Export preview maps exact source columns or constants with explicit dates/delimiters and ignored columns. The preview exposes diagnostics, original-row lineage and hashes. Only a fully valid batch offers an explicit apply action; final import revalidates current cases before recalculating purchase review. No file upload or private source persistence is provided here.

Payments → Invoice audit has guided cost and evidence fields. A mismatch or missing eligibility withholds discrepancy amounts. Possible overcharges, issued credits and remaining discrepancy are distinct; issued credit is not a bank-confirmed recovery.

Payments → Pilot value records the example counterfactual, actual cost, separate posted credit and incremental staff/fee/setup burden. Edits withhold old results, survive navigation within the session and require recalculation. Changing the acceptance threshold makes it hypothetical rather than preserving a claim that the new threshold was pre-agreed. All hosted scorecards remain synthetic and cannot establish market validation.

The browser runs the exact packaged export, invoice and scorecard Python sources. These operations and the authenticated local API/CLI are checked for result parity. Inputs and source references are caller-entered; the portal does not verify documents, place orders or receive supplier feeds. Production identity, tenant isolation, clinic-data hosting and full reconciliation remain separate readiness work.


## Clinical editorial design and recovery MVPs · November 4

The current design uses the user’s Grow Therapy, Mayo Clinic and Cleveland Clinic references for clear hierarchy and healthcare usability, with an original ledger mark and practice-specific working content. Today begins with named purchasing exceptions, a cash/cost decision rail, exact-NDC comparison and distinct invoice/payment/rebate next steps. At tablet widths the primary navigation stays visible on a second row; phone widths use a section selector. The example notice remains legible without dominating the page.

Payments now groups the payment worksheet, invoice audit, Contract payments, Rebates and Pilot value. The two new workbenches use guided fictional inputs, evidence queues, documented dates/sources and checked exports; optional advanced requests support the full strict schemas. All arithmetic runs through the exact packaged Python engines. Edits immediately withhold stale results and exports; in-memory drafts survive navigation. No private records or automated filing belong in this hosted example.

The Today audit-packet download is a fixed, clearly fictional standalone HTML report with a paired JSON evidence file. It uses the repository fixtures, not unsaved browser drafts. The packet separates invoice discrepancies, allowed shortfalls and rebate stages; it does not add them into a recovery total. Generate a fresh packet from the local backend for an approved clinic-controlled review.

Validation: the complete combined suite passes 299 tests. Browser Python recalculated an expected allowance change to a $125 potential shortfall; an unclaimed rebate moved past its entered deadline was withheld, reducing supported program potential from $295 to $195. All sixteen routes fit the browser’s actual 390px viewport with horizontal overflow confined to table scrollers; temporary viewport overrides were reset. Desktop/full-page visual inspection and JavaScript syntax checks completed. Production authentication/tenant roles and real clinic validation remain separate readiness work.

Design references: [Grow Therapy](https://growtherapy.com/), [Mayo Clinic](https://www.mayoclinic.org/), [Cleveland Clinic](https://my.clevelandclinic.org/).

## Company website and clinic entry

The deployed root now serves the company homepage. `/demo.html#dashboard` is the fictional interactive portal; legacy root workspace hashes redirect there. `/portal-entry.html` explains and links both the example and the local clinic application. The local application links back to the website.

The local link opens `http://127.0.0.1:8766` on the visitor's own computer and requires the application to be running. This is a navigational connection, not hosted backend integration or shared sign-on. Remote clinic hosting remains unconfigured. Private clinic assets, databases, accounts and uploads are excluded from the static Site build. The Site retains its existing audience; a homepage does not change access permissions.

Homepage navigation, FAQ, clinic entry, legacy redirects and three representative routes at actual 390px viewport were checked; viewport restored afterward. Publication evidence is recorded in the focused homepage PR.

### Flagship design revision

The current homepage adapts the portable design built in Lovable project `e3131447-8dcc-4524-9e8b-e04943cd9861`, design commit `ba64c49c38adb5618697728f71eb233b54bd1701`. It uses flat institutional typography, plain workflow rows, a worked financial example and native mobile navigation/FAQs. Generic floating cards, decorative process mockups and repeated abstract slogans were removed. Product copy was corrected against the Python engines: contract reviews compare allowed amounts rather than payer cash, unsupported amounts are withheld, and an issued credit does not establish incremental realized value. The original custom ledger logo and self-hosted fonts are preserved. The clinic-entry page keeps its own stylesheet.
