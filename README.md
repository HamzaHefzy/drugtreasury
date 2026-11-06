# DrugTreasury

[![Backend tests](https://github.com/HamzaHefzy/drugtreasury/actions/workflows/test.yml/badge.svg)](https://github.com/HamzaHefzy/drugtreasury/actions/workflows/test.yml)

Financial operations for infusion practices: understand acquisition cost, compare treatment economics, investigate payment differences, and retain the evidence behind each decision.

[Website](https://drugtreasury-marginguard.hz321.chatgpt.site/) · [Clinic workspace](https://drugtreasury-marginguard.hz321.chatgpt.site/login) · [Fictional example](https://drugtreasury-marginguard.hz321.chatgpt.site/demo.html#dashboard)

The current website is owner-private. Public reference data and synthetic examples demonstrate the calculations; they do not establish customer savings or model performance on supplier quotes. Clinic production use remains subject to the [release gates](docs/HOSTED_RELEASE_CHECKLIST.md), approved data handling and authenticated end-to-end verification. Do not upload patient identifiers or clinical notes.

## Product and source map

| System | Responsibility | Source and guide |
| --- | --- | --- |
| Financial engine | Decimal arithmetic, acquisition/reimbursement assumptions, quote comparison, funded purchasing and balanced subledger | `drugtreasury/` · [API](API.md) · [Treatment economics](SUPPLIER_PROCEDURE.md) |
| Clinic application | Individual accounts, clinic memberships, financial imports, retained sources, saved reviews and assigned actions | `hosted/` · [Data entry](docs/CLINIC_DATA_ENTRY.md) · [Database contract](docs/HOSTED_DATABASE_CONTRACT.md) |
| Local workspace | Separate SQLite accounts, CSV mapping, evidence registry and follow-up tasks | [Setup](CLINIC_WORKSPACES.md) · [Work queue](docs/CLINIC_WORK_QUEUE.md) · [Evidence](EVIDENCE_BOOK.md) |
| Website and examples | Company pages and a fictional interactive workspace using the same Python engine through Pyodide | `web/` · [Walkthrough](DEMO.md) |
| Hosted runtime | One Worker artifact serving public assets and authenticated application routes; database releases remain separate | `deployment/site-runtime/` · [Deployment](docs/HOSTED_RUNTIME_DEPLOYMENT.md) |
| Model research | Time-ordered quote comparison, probabilistic intervals, support checks and frozen prospective evaluation | [Research protocol](docs/PROBABILISTIC_QUOTE_RESEARCH.md) · [Prospective trial](docs/ML_PROSPECTIVE_TRIAL.md) |
| Operations planning | Bounded chair/time/staff-capacity proposals for appointments with documented readiness | [Planner](docs/CLINIC_OPERATIONS_PLANNER.md) |

Local and hosted identities, databases and work queues are separate. A source merge does not apply cloud migrations or publish a website. [System boundaries](docs/SYSTEM_BOUNDARIES.md) describes release and failure isolation.

## Run locally

Python 3.11+; deterministic calculations require no cloud credentials or third-party Python packages.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m unittest discover -s tests -v
python -m drugtreasury web-demo
```

Open `http://127.0.0.1:8765`. All example clinic records are fictional. Run `python -m drugtreasury --db /tmp/drugtreasury-example.sqlite3 demo` for the ledger example. It distinguishes payer cash from patient receivables; benchmark contribution is not realized cash profit.

For cloud application development, use `npm ci`, `npm test`, `npx tsc --noEmit` and `npm run build` inside `hosted/`. Read [engineer setup](docs/ENGINEER_START_HERE.md) before configuring a development backend. Credentialed tests must use an explicitly approved disposable project; skipped tests are not a live authorization pass.

Optional ML dependencies are in `requirements-ml.txt`. Research is isolated from operational financial assumptions. No model is a validated supplier-price predictor without comparable clinic observations and prospective outcomes.

## Data and financial boundaries

- CMS payment limits and NDC–HCPCS mappings are effective-dated public reference data. They are not supplier quotes, coverage determinations or payer collection guarantees. [CMS import instructions](docs/CMS_IMPORTS.md) cover official archives, rejected rows and source selection.
- Money calculations run in Python with decimal values and explicit rounding. TypeScript displays results; it does not implement a parallel financial calculator.
- Quote comparisons require compatible product, package, supplier/contract/site and date context. Contingent rebates, receivables, modeled opportunities and received cash stay distinct.
- The 835 adapter accepts a documented synthetic subset. Production EDI envelopes, reversals, bank reconciliation and payer-specific adjudication require additional adapters and acceptance testing.
- Capacity plans are review proposals. They do not book appointments, infer clinical suitability or establish staffing adequacy.
- Private exports, secrets, patient information and local ledgers must stay out of source control, issue attachments, screenshots and website archives.

## Work with the repository

[Engineer onboarding](docs/ENGINEER_START_HERE.md) · [Documentation index](docs/README.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Change history](CHANGELOG.md)

Use one focused branch and PR per change. Preserve applied migrations and published Git history. Keep engine, application, database and runtime validation separately visible. [Issues](https://github.com/HamzaHefzy/drugtreasury/issues) track unresolved engineering and evidence requirements; [PRs](https://github.com/HamzaHefzy/drugtreasury/pulls?q=is%3Apr) record delivered changes.

The [clinic platform strategy](docs/strategy/clinic-platform/README.md) covers buyer workflows, competitors, operational expansion and unit economics. [Clinic discovery questions](docs/strategy/clinic-platform/clinic-discovery-pack.md) specify the information needed from a practice without requesting patient charts.
