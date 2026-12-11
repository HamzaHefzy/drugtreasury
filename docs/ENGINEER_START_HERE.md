# Engineer start here

Start with the [engineering case study](ENGINEERING_CASE_STUDY.md) for the calculations, source map, and evaluation results. The [demo guide](../DEMO.md) runs the bundled examples without hosted credentials.

Handoff snapshot: November 5, 2026. DrugTreasury is under active development. The local Python/SQLite clinic workspace, the deployed owner-private Sites Worker and the hosted Supabase backend have separate state and release evidence. Do not describe the hosted clinic application as ready for clinic production.

## Start with the actual state

| Component | Current state | Main sources |
| --- | --- | --- |
| Financial engine and local clinic workspace | Local pilot; Python 3.11+, SQLite, loopback HTTP. CSV mapping and the local work queue remain local-only; rerun and record checks for your commit. | `drugtreasury/`, `tests/`, `CLINIC_WORKSPACES.md` |
| Marketing homepage and fictional browser demo | Root `web/` public assets are served by the live owner-private Sites Worker alongside the hydrated clinic routes. Browser calculations use packaged Python through Pyodide. | `web/`, `drugtreasury/demo.py`, `DEMO.md`, `PORTAL.md` |
| Hosted practice application | React/TanStack/Supabase source in `hosted/` is tracked on main. Forward migrations 0001/0002 are applied live with recorded SQL/role checks. The Sites Worker serves `/login` and `/app`; authenticated end-to-end verification remains pending. New manual entry, canonical review and original-source retention changes are locally implemented; publication must match a recorded source revision. | `hosted/AGENTS.md`, `hosted/src/`, `hosted/drizzle/`, [runtime release](HOSTED_RUNTIME_DEPLOYMENT.md), [database release](deployments/2026-11-04-hosted-canonical.md) |

Earlier recorded offline frontend checks for manual entry and canonical import/review/storage flows reported 33 passing tests, with 11 credentialed application integration tests skipped; consult the current PR for the checks on the revision under review. These counts are historical evidence, not a guarantee for another commit or a production certificate. The recorded Worker publication and hosted SQL checks establish only their documented scope. See [system boundaries](SYSTEM_BOUNDARIES.md) for failure isolation and [release readiness](RELEASE_READINESS.md) for remaining production requirements.

## Day one

1. Read `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CLINIC_WORKSPACES.md`, `hosted/AGENTS.md` and this document. Inspect the current branch, diff and untracked files before editing. Do not discard another engineer's work.
2. Run the Python suite and the fictional demo. Exercise the local clinic flow with synthetic files in a new private database: sign in, create a clinic, preview, commit, save a review, sign out and restart.
3. Inspect `hosted/` independently. Install its locked dependencies, run tests and build. A skipped live isolation suite is not a cloud authorization pass.
4. Read [the runtime release record](HOSTED_RUNTIME_DEPLOYMENT.md) and [the database release record](deployments/2026-11-04-hosted-canonical.md), then confirm the release owner and current target through approved access. Compare their deployed revisions/applied history with the checkout; newer local source is not automatically live. Preserve a private release record of discrepancies without copying credentials or clinic records into GitHub.
5. Pick one bounded issue and open one reviewable PR. Keep local engine, public assets and cloud release work independently understandable, and state when a shared Worker publication affects both public and app routes.

## Local setup

Run from the repository root. No cloud account, database server or API key is needed for Python tests or the local fictional demo.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m unittest discover -s tests -v
python -m drugtreasury web-demo
```

Open `http://127.0.0.1:8765`. In another shell with the environment active, create a disposable local clinic workspace:

```sh
mkdir -p data/private
python -m drugtreasury --db data/private/clinics.sqlite3 clinic-user engineer@example.com
python -m drugtreasury --db data/private/clinics.sqlite3 clinic-serve --port 8766
```

The account command prompts privately for a password. Open `http://127.0.0.1:8766`. Do not expose or port-forward this loopback pilot service. Local clinic accounts and Supabase accounts are separate; there is no automatic synchronization.

The separate local JSON API uses `DRUGTREASURY_API_TOKEN` (at least 32 ASCII characters) and the `serve` command; see `API.md`. It is not the clinic cookie-session service.

Build the static fictional demo into a disposable directory, outside tracked source:

```sh
python -m drugtreasury build-demo /tmp/drugtreasury-demo
```

Use `CLINIC_WORKSPACES.md` for `clinic-backup` and hash-verified `clinic-restore` to a new path. Backups contain sensitive records and password hashes; local backup permissions do not provide encryption or offsite recovery.

## Hosted development and secrets

Run these commands inside `hosted/`:

```sh
npm ci
npm test
npx tsc --noEmit
npm run build
npm run dev
```

Use the URL printed by the development server. Configure only an approved development cloud project. The client reads `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`; server-side configuration uses `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` where applicable, and `SUPABASE_SERVICE_ROLE_KEY` only in trusted server/test contexts. Never place a service-role key in a `VITE_` variable or browser bundle.

Keep private `.env` files local and ignored. Confirm nested environment files and any alternative filenames are ignored before staging; an ignore rule is not a data-handling control. Do not copy existing values into documentation, logs, screenshots or PRs. Obtain secrets through the approved private channel, not committed examples. A publishable browser key is not an authorization boundary: authenticated identities, membership checks, RLS and storage policies must enforce access.

`src/test/workspace-isolation.integration.test.ts` skips unless `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SERVICE_ROLE_KEY` are present. It creates and deletes throwaway accounts and clinic records: run it only against an explicitly approved disposable test project. Report whether it ran, skipped or failed.

## Hosted release evidence and remaining gates

The existing owner-private Site now runs a Worker assembled through `deployment/site-runtime/`, serving the public homepage/demo assets and hydrated `/login` and `/app` application routes. The November 5 [runtime release record](HOSTED_RUNTIME_DEPLOYMENT.md) records the published app/source revisions, deployment/version IDs and static rollback version. Homepage assets and login/signup hydration were checked live. Source changes made afterward, including the latest manual forms, require a new reviewed publication before they can be described as deployed.

The [November 4 database release record](deployments/2026-11-04-hosted-canonical.md) records live application of forward migrations 0001 and 0002 and transactional hosted SQL/role contract checks. The baseline 0000 source was restored to the exact live-ledger hash by removing one export-added trailing newline; SQL was not replayed and the ledger/history was not rewritten. The blank generated schema/snapshot is still unresolved: do not generate or push schema changes from it.

Canonical CSV/JSON staging, explicit commits, shared-Python financial reviews, private original-source upload/download and manual entry are implemented in current source. Local CSV alias mapping and the local work queue are separate capabilities; neither is automatically synchronized to the hosted workspace. Migration0004 and the [hosted action queue](HOSTED_ACTION_QUEUE.md) provide a separate cloud follow-through workflow. Source retention uses private Storage separately from canonical database records; upload failures remain staged and must not be reported as preserved or committed.

The owner account was confirmed on November 5; that does not establish a tested authenticated journey. Verify confirmation/login/logout/recovery and redirects, two separate controlled browser sessions, authenticated HTTP/JWT requests, canonical staging/atomic commits/saved reviews, and actual private original-file upload/download. Verify anonymous denial and cross-clinic isolation through those real application paths. Hosted SQL-role checks and offline frontend tests do not replace these checks. Keep synthetic examples until the approved data-handling gate is satisfied.

Record actual deployed revisions, skipped/failed checks, monitoring, backup/restore rehearsal and rollback/recovery evidence before changing readiness claims. Supabase remains the authentication/PostgreSQL/private-file provider; Sites visitor identity does not create a Supabase clinic membership. Production requirements remain subject to `RELEASE_READINESS.md`.

## Source control and review

Use focused branches and PRs from the current default branch (`main`). Confirm the remote default rather than assuming the cached `origin/HEAD` is current. Retire merged branches only after checking open PRs, active worktrees and the Lovable synchronization target; preserve archive/evidence refs and never delete unmerged work for appearance. Inspect `git status`, the full staged diff and ignored-file behavior before submission. The hosted app is already tracked on main. Add intentional source and lockfiles explicitly; do not stage environments, caches, retained runtime snapshots or generated output. Follow `CONTRIBUTING.md` and the existing PR template; report checks actually run, failures and skipped checks.

Keep already-applied migrations immutable: add a new ordered migration for corrections, record its application, and test upgrades from the existing schema. The one-byte 0000 reconciliation restored already-applied source bytes; it was not a schema update. Future database corrections require forward migrations, not edits that pretend deployed SQL changed. Preserve financial evidence and append-only history; schema correction is not permission to rewrite committed clinic records.

`hosted/AGENTS.md` warns that published history is synchronized with Lovable. Do not force-push or rewrite published commits. Source review, merge and deployment are separate steps; record the exact deployed commit instead of assuming a merged PR is live.

## CI and dependency boundaries

GitHub Actions keeps the Python matrix, smoke/research checks, hosted typecheck/tests/build, engine-kit parity, optional ML research and assembled Worker checks separate. Superseded runs of the same workflow on a PR or branch are cancelled; individual jobs have a 20-minute ceiling. A successful hosted build alone does not validate the assembled Worker or its preserved public assets. Current job names remain stable for required-check configuration.

The two npm lockfiles describe separate install roots: `hosted/` builds the application, while `deployment/site-runtime/` assembles and checks the Worker. Shared tooling such as Vite is intentional across these roots; do not delete one lockfile or merge dependency trees without exercising both builds and the runtime checks. Upgrade framework/runtime dependencies in a dedicated compatibility change. Python core tests remain free of optional `requirements-ml.txt` dependencies.
