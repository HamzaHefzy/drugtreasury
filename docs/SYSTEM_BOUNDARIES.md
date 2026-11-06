# System boundaries

Handoff snapshot: November 5, 2026. These are distinct systems with a shared financial engine contract. They must have independent deployment and recovery decisions. The existing owner-private Sites Worker and forward cloud migrations are deployed within the scopes recorded below. Owner activation and authenticated browser/HTTP/recovery checks remain pending; this is not a production readiness claim.

## Ownership and source of truth

| Boundary | Source of truth | Runtime/state | Release boundary |
| --- | --- | --- | --- |
| Deterministic financial calculations | Root `drugtreasury/` Python source and meaningful tests | CLI/local Python; packaged Python in a browser worker | Engine changes require regression evidence and browser bundle parity checks |
| Local clinic pilot | `drugtreasury/clinic_workspace.py`, `clinic_server.py`, related modules; `web/clinic.*`; intake schemas | Operator-selected local SQLite file; local users, sessions, memberships, imports and reviews | Loopback-only service; independently backed up/restored; no dependency on cloud auth |
| Marketing and fictional demonstration | Root `web/home.html`, `web/home.css`, supporting `web/` assets and `drugtreasury/demo.py` build | Root-generated public assets served by the owner-private Sites Worker; synthetic examples/public references | Shared Worker artifact with the hosted app; static generation remains independent of cloud schema/auth |
| Hosted practice application | `hosted/src/`, its package lock, reviewed database migrations and integration contract | React/TanStack app, Supabase Auth/Postgres/storage | Tracked on main; Worker routes live and migrations 0001/0002 applied; latest source changes and authenticated end-to-end checks require separate release evidence |
| Public research | Retained `data/public/` and documented `data/market/` evidence/protocol | Public CMS references and research snapshots | Research is not a source of actual clinic collections or supplier commitments |

SQLite is authoritative for its local workspace only. Supabase is authoritative for records actually committed to that cloud environment only. They are not replicas, and a successful upload to one does not create records in the other. No automatic local-to-cloud migration or account synchronization is established.

The local repository is the reviewable source for intended changes; deployed behavior is established by the exact deployed artifact and applied database history. `hosted/` is now tracked on main. The existing Site uses the retained adapter in `deployment/site-runtime/`; its exact published source/app revisions and rollback version are in [the runtime release record](HOSTED_RUNTIME_DEPLOYMENT.md). Homepage assets and hydrated login/signup were checked live. New manual-entry and canonical import/review/storage source changes are not automatically part of that published revision. Compare source, compiled artifact, publication record and database history for each release.

## Shared calculation contract

Money arithmetic stays in Python. The hosted `src/lib/engine.tsx` uses one worker with `public/engine-worker.js`, `public/engine.json` and `public/bootstrap.json`. `hosted/INTEGRATION.md` documents operations and decimal-string inputs. Treat these files as one versioned integration kit; preserve the supplied bytes and regenerate/update through the engine integration process rather than hand-editing one copy.

Display formatting belongs in TypeScript; financial arithmetic does not. Disable calculation actions until the worker is ready, label initial snapshots, and surface failure. A failed CDN/Pyodide load must not substitute a second JavaScript calculator or treat stale snapshots as current results. Record bundle/source parity when releasing engine changes.

`hosted/INTEGRATION.md` includes the original fictional-only integration scope. Its statement that auth/database provisioning was absent describes that original kit, not completion of the later hosted workspace. Current hosted auth requirements are in `hosted/AGENTS.md`; verify actual deployment independently.

## Failure isolation

- A cloud login, database, storage or app failure must not prevent the local Python engine and SQLite workspace from starting. Keep local setup free of mandatory cloud credentials.
- A public-asset change must not run database migrations or rotate clinic credentials. The homepage and authenticated routes now share one Worker artifact, so publishing that artifact is also an app release: verify both route families and retain the prior version for rollback. Keep examples free of private records and tokens.
- A cloud migration must not change the local database or static marketing artifact. Review its effects, take appropriate backups, and use the cloud target's recovery procedure.
- A worker failure may block browser calculations; it must not silently corrupt cloud intake or claim saved reviews were recalculated. Treat staged imports, committed records and financial review results as separate states.
- A research-monitor failure must not alter operational rates, clinic evidence or eligibility assumptions. Preserve source dates and explicit evidence selection.

Keep the local service, shared Sites Worker artifact and Supabase database/auth/Storage as separately controlled targets even while their source is in one repository. Directory separation is an organizational boundary, not a security control. Use independent hosting configuration, access policy, logs and release records. The owner-private Sites hostname now serves the public pages and hosted application routes on one origin. It is not a separate public production clinic domain. Sites outer access control and Supabase application identity remain distinct; verify both during release. Do not couple availability through mandatory cross-domain redirects or shared startup requirements.

## Data and authorization boundaries

Public/browser examples are synthetic; CMS references are public benchmarks. Neither establishes realized savings, collectible reimbursement, actual supplier history or clinical suitability. Keep private exports, ledgers, backups, raw sources and environment files out of source control and static archives. Use ignored `data/private/` only within an approved local handling process.

The local clinic service checks membership server-side and uses local session cookies and CSRF protections. The standalone local API bearer token is a separate pilot interface. Its persistent `EvidenceBook` scopes rows by operator-supplied practice labels, which are lookup keys rather than independently authorized tenants. Local freezing, deduplication and immutable snapshots do not establish hosted purchase-evidence authorization or finish the production gate in issue #9. Neither supplies cloud identity, production tenant administration or a production EDI receiver.

The hosted workspace uses Supabase Auth and expects per-clinic membership enforcement, RLS, constrained RPCs and storage policies. Route guards and publishable keys do not enforce tenancy by themselves. Service-role credentials bypass normal restrictions and belong only in approved server or disposable integration-test contexts. Forward migrations 0001/0002 were applied and hosted SQL-role isolation/privilege/Storage-helper checks passed transactionally; see [the database release record](deployments/2026-11-04-hosted-canonical.md). These checks do not establish actual authenticated HTTP/JWT, email recovery or private object upload/download behavior. Authenticated application and recovery checks remain pending before private clinic use.

## Current intake and workflow scope

Current hosted source supports manual entry and canonical CSV/JSON staging/atomic commit, shared-Python financial reviews saved to cloud records, and original-file retention in private Storage. An earlier offline frontend run reported 33 passing tests with 11 credentialed application integration tests skipped; current-revision evidence belongs in the current PR/release record. This is source/offline evidence, not a statement that the latest forms were published or exercised with an activated account. Original bytes and their hash are stored separately from canonical JSON; a failed upload leaves a staged import and must remain visibly incomplete. Historical canonical records may have no retained original.

Local alias/date mapping and the local follow-up work queue remain local-only. A separate [hosted action queue](HOSTED_ACTION_QUEUE.md) links tasks to hosted saved reviews with member assignment, revision checks and evidence history; neither queue automatically synchronizes with the other. The shared stateless calculation does not authenticate users or establish database commitment: the cloud caller/server must load authorized committed records and validate their source-import provenance. Neither client-provided verification flags nor an owner-private Site replace tenant policy checks.

## Schema, evidence and release boundaries

`hosted/drizzle/migrations/` contains the exported SQL migration history; Supabase generated types describe application expectations; the blank generated `hosted/drizzle/schema.ts` and baseline snapshot do not represent the live schema and must not drive schema generation/push. `hosted/supabase/config.toml` identifies configuration, not proof of applied schema. The recorded live forward history includes 0001/0002. Baseline 0000 is now byte-identical to its live-ledger hash after removing one export-added trailing newline, without replaying SQL or changing the ledger. Compare retained history with the current target before applying any further migration. Do not infer safe deployment from a successful TypeScript build.

Once a migration is applied, preserve it unchanged and add a forward migration. Review privileges, functions, triggers and storage rules as well as tables. Test the upgrade path, record the target and applied versions, and rehearse data-preserving recovery. Never resolve schema drift by silently rewriting the original SQL, dropping clinic evidence or resetting a shared environment.

Local committed imports, purchase intents and evidence snapshots have explicit immutability/idempotency rules. Correct them through a reviewed amendment/migration workflow rather than editing historical rows or renaming identifiers to bypass conflicts. Database administrator access can defeat application-level append-only protections; do not claim tamper-proof storage.

Keep PRs scoped to engine, local workspace, marketing, hosted app or migrations where practical. Cross-boundary changes need a stated compatibility contract and rollout order. Each release record should identify its source commit, target, applied migrations, tests, skipped checks and recovery path. A shared Worker release failure requires rolling back the combined public/app artifact to its recorded prior version; it must not impair the independent local pilot. Database recovery is a separate operation, not implied by Worker rollback.

See [engineer setup](ENGINEER_START_HERE.md), `CONTRIBUTING.md`, `CLINIC_WORKSPACES.md`, `SECURITY.md` and [release readiness](RELEASE_READINESS.md) for operating instructions and remaining requirements.
