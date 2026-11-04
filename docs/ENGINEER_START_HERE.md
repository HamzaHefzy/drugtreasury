# Engineer start here

Handoff snapshot: November 4, 2026. DrugTreasury is pilot software. The working local Python/SQLite clinic workspace, the owner-private Sites demonstration and the exported hosted application have different release states. Do not describe the hosted clinic application as ready for clinic production.

## Start with the actual state

| Component | Current state | Main sources |
| --- | --- | --- |
| Financial engine and local clinic workspace | Working local pilot; Python 3.11+, SQLite, loopback HTTP. Handoff baseline is 326 Python tests after readiness additions; rerun and record results for your commit. | `drugtreasury/`, `tests/`, `CLINIC_WORKSPACES.md` |
| Marketing homepage and fictional browser demo | Built from root `web/` sources; owner-private Sites deployment is live. Browser calculations use packaged Python through Pyodide. | `web/`, `drugtreasury/demo.py`, `DEMO.md`, `PORTAL.md` |
| Hosted practice application | Exported Lovable React/TanStack/Supabase application in `hosted/`; untracked at initial handoff inspection. Cloud tables exist, but authentication integration and security fixes are not fully deployed. Local source, cloud schema and deployed app must be reconciled before release. | `hosted/AGENTS.md`, `hosted/src/`, `hosted/drizzle/`, `hosted/supabase/` |

The test count is historical evidence, not a guaranteed result or cloud release certificate. This handoff does not certify a live deployment. See [system boundaries](SYSTEM_BOUNDARIES.md) for failure isolation and [release readiness](RELEASE_READINESS.md) for remaining production requirements.

## Day one

1. Read `README.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CLINIC_WORKSPACES.md`, `hosted/AGENTS.md` and this document. Inspect the current branch, diff and untracked files before editing. Do not discard another engineer's work.
2. Run the Python suite and the fictional demo. Exercise the local clinic flow with synthetic files in a new private database: sign in, create a clinic, preview, commit, save a review, sign out and restart.
3. Inspect `hosted/` independently. Install its locked dependencies, run tests and build. A skipped live isolation suite is not a cloud authorization pass.
4. Identify the release owner, actual deployment target, cloud project and last deployed commit through approved access. Compare these with the checked-out source and applied migration history. Preserve a private release record of discrepancies without copying credentials or clinic records into GitHub.
5. Pick one bounded issue and open one reviewable PR. Keep local engine, marketing and cloud release work independently understandable and deployable.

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
npm run build
npm run dev
```

Use the URL printed by the development server. Configure only an approved development cloud project. The client reads `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY`; server-side configuration uses `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` where applicable, and `SUPABASE_SERVICE_ROLE_KEY` only in trusted server/test contexts. Never place a service-role key in a `VITE_` variable or browser bundle.

Keep private `.env` files local and ignored. The root ignore rule excludes `.env`; confirm nested environment files and any alternative filenames are ignored before staging. Do not copy existing values into documentation, logs, screenshots or PRs. Obtain secrets through the approved private channel, not committed examples. A publishable browser key is not an authorization boundary: authenticated identities, membership checks, RLS and storage policies must enforce access.

`src/test/workspace-isolation.integration.test.ts` skips unless `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SERVICE_ROLE_KEY` are present. It creates and deletes throwaway accounts and clinic records: run it only against an explicitly approved disposable test project. Report whether it ran, skipped or failed.

## Pending hosted release

Before promoting cloud changes, capture the intended app commit, migration versions and exact target. Inspect the currently deployed auth redirects, password-reset flow, session behavior, membership/RLS policies, RPC privileges, storage policies and tenant isolation. Deploy the reviewed fixes in the correct order, then verify on the deployed target with two separate accounts and synthetic data. Verify anonymous access is denied, account B cannot read or mutate account A's clinic, rejected batches do not partially commit, and sessions/sign-out/password reset behave correctly.

Cloud tables existing does not prove these checks pass. A local build does not prove cloud fixes were applied. Record the actual deployment and test evidence, rollback/recovery plan and remaining failures before changing readiness claims. Production hosting, recovery, account administration, monitoring and clinic data-handling requirements remain subject to `RELEASE_READINESS.md`.

## Source control and review

Use focused branches and PRs from the current default branch. Inspect `git status`, the full staged diff and ignored-file behavior before submission. Add intentional source and lockfiles explicitly; do not blindly stage the exported `hosted/` directory with environments, caches or generated output. Follow `CONTRIBUTING.md` and the existing PR template; report checks actually run, failures and skipped checks.

Keep already-applied migrations immutable: add a new ordered migration for corrections, record its application, and test upgrades from the existing schema. Do not edit the original migration to pretend deployed databases have changed. Preserve financial evidence and append-only history; schema correction is not permission to rewrite committed clinic records.

`hosted/AGENTS.md` warns that published history is synchronized with Lovable. Do not force-push or rewrite published commits. Source review, merge and deployment are separate steps; record the exact deployed commit instead of assuming a merged PR is live.
