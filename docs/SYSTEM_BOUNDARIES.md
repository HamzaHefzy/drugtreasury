# System boundaries

Handoff snapshot: November 4, 2026. These are distinct systems with a shared financial engine contract. They must have independent deployment and recovery decisions. The cloud workspace is still being integrated and secured; this document describes current sources and required boundaries, not a production readiness claim.

## Ownership and source of truth

| Boundary | Source of truth | Runtime/state | Release boundary |
| --- | --- | --- | --- |
| Deterministic financial calculations | Root `drugtreasury/` Python source and meaningful tests | CLI/local Python; packaged Python in a browser worker | Engine changes require regression evidence and browser bundle parity checks |
| Local clinic pilot | `drugtreasury/clinic_workspace.py`, `clinic_server.py`, related modules; `web/clinic.*`; intake schemas | Operator-selected local SQLite file; local users, sessions, memberships, imports and reviews | Loopback-only service; independently backed up/restored; no dependency on cloud auth |
| Marketing and fictional demonstration | Root `web/home.html`, `web/home.css`, supporting `web/` assets and `drugtreasury/demo.py` build | Static Sites artifact; synthetic examples and public references; owner-private live deployment | Publish a reviewed static build independently of cloud schema/auth |
| Hosted practice application | `hosted/src/`, its package lock, reviewed database migrations and integration contract | React/TanStack app, Supabase Auth/Postgres/storage | Separate app/cloud release; tables exist but pending auth/security integration is not fully deployed |
| Public research | Retained `data/public/` and documented `data/market/` evidence/protocol | Public CMS references and research snapshots | Research is not a source of actual clinic collections or supplier commitments |

SQLite is authoritative for its local workspace only. Supabase is authoritative for records actually committed to that cloud environment only. They are not replicas, and a successful upload to one does not create records in the other. No automatic local-to-cloud migration or account synchronization is established.

The local repository is the reviewable source for intended changes; deployed behavior is established by the exact deployed artifact and applied database history. At initial inspection `hosted/` was an untracked export, so its presence alone did not make it part of the root repository's released history. Reconcile the export, Lovable-connected source, root Git history and live target explicitly before adopting a release baseline.

## Shared calculation contract

Money arithmetic stays in Python. The hosted `src/lib/engine.tsx` uses one worker with `public/engine-worker.js`, `public/engine.json` and `public/bootstrap.json`. `hosted/INTEGRATION.md` documents operations and decimal-string inputs. Treat these files as one versioned integration kit; preserve the supplied bytes and regenerate/update through the engine integration process rather than hand-editing one copy.

Display formatting belongs in TypeScript; financial arithmetic does not. Disable calculation actions until the worker is ready, label initial snapshots, and surface failure. A failed CDN/Pyodide load must not substitute a second JavaScript calculator or treat stale snapshots as current results. Record bundle/source parity when releasing engine changes.

`hosted/INTEGRATION.md` includes the original fictional-only integration scope. Its statement that auth/database provisioning was absent describes that original kit, not completion of the later hosted workspace. Current hosted auth requirements are in `hosted/AGENTS.md`; verify actual deployment independently.

## Failure isolation

- A cloud login, database, storage or app failure must not prevent the local Python engine and SQLite workspace from starting. Keep local setup free of mandatory cloud credentials.
- A marketing publish must not run migrations, rotate clinic credentials or deploy the authenticated app. Keep static examples free of private clinic records and tokens.
- A cloud migration must not change the local database or static marketing artifact. Review its effects, take appropriate backups, and use the cloud target's recovery procedure.
- A worker failure may block browser calculations; it must not silently corrupt cloud intake or claim saved reviews were recalculated. Treat staged imports, committed records and financial review results as separate states.
- A research-monitor failure must not alter operational rates, clinic evidence or eligibility assumptions. Preserve source dates and explicit evidence selection.

Separate these deployment targets and credentials even while their source is in one repository. Directory separation is an organizational boundary, not a security control. Use independent hosting configuration, access policy, logs and release records. The live owner-private Sites hostname is not evidence of a separate production clinic domain; domain routing and any cloud app hostname must be verified during release. Do not couple availability through mandatory cross-domain redirects or shared startup requirements.

## Data and authorization boundaries

Public/browser examples are synthetic; CMS references are public benchmarks. Neither establishes realized savings, collectible reimbursement, actual supplier history or clinical suitability. Keep private exports, ledgers, backups, raw sources and environment files out of source control and static archives. Use ignored `data/private/` only within an approved local handling process.

The local clinic service checks membership server-side and uses local session cookies and CSRF protections. The standalone local API bearer token is a separate pilot interface. Neither supplies cloud identity, production tenant administration or a production EDI receiver.

The hosted workspace uses Supabase Auth and expects per-clinic membership enforcement, RLS, constrained RPCs and storage policies. Route guards and publishable keys do not enforce tenancy by themselves. Service-role credentials bypass normal restrictions and belong only in approved server or disposable integration-test contexts. Pending security fixes must be applied and tested on the actual target before accepting private clinic uploads there.

## Schema, evidence and release boundaries

`hosted/drizzle/migrations/` contains the exported SQL migration history; `hosted/drizzle/schema.ts` and Supabase generated types describe application expectations. `hosted/supabase/config.toml` identifies configuration, not proof of applied schema. Compare retained migration history with the actual cloud project before applying anything. Do not infer safe deployment from a successful TypeScript build.

Once a migration is applied, preserve it unchanged and add a forward migration. Review privileges, functions, triggers and storage rules as well as tables. Test the upgrade path, record the target and applied versions, and rehearse data-preserving recovery. Never resolve schema drift by silently rewriting the original SQL, dropping clinic evidence or resetting a shared environment.

Local committed imports, purchase intents and evidence snapshots have explicit immutability/idempotency rules. Correct them through a reviewed amendment/migration workflow rather than editing historical rows or renaming identifiers to bypass conflicts. Database administrator access can defeat application-level append-only protections; do not claim tamper-proof storage.

Keep PRs scoped to engine, local workspace, marketing, hosted app or migrations where practical. Cross-boundary changes need a stated compatibility contract and rollout order. Each release record should identify its source commit, target, applied migrations, tests, skipped checks and recovery path. A cloud release failure should leave the last reviewed marketing build and the independent local pilot usable.

See [engineer setup](ENGINEER_START_HERE.md), `CONTRIBUTING.md`, `CLINIC_WORKSPACES.md`, `SECURITY.md` and [release readiness](RELEASE_READINESS.md) for operating instructions and remaining requirements.
