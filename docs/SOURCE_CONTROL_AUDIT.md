# Source control and system boundaries audit

Audited the local checkout on 2026-11-04. This is a read-only assessment of source, ignore rules and workflow definitions; it does not verify remote branch protection, deployment configuration, database migration application, live tenant isolation or production readiness. No builds, tests, migrations or remote operations were run for this audit. Other work may change this shared checkout after inspection.

## Current boundaries

| Area | Evidence and present boundary |
| --- | --- |
| Python engine and local services | `drugtreasury/`, `tests/`, `fixtures/`, `pyproject.toml`. Python 3.11+; local SQLite/API/clinic workflows are distinct from the hosted database implementation. |
| Original browser portal | `web/` is tracked source. `drugtreasury/demo.py:build_demo` copies it and selected guides into a static distribution and generates bootstrap, engine source and manifest JSON. This remains separate from the React frontend. |
| Exported Lovable frontend | `hosted/` contains TanStack Start/React, Supabase clients, Drizzle schema/migration, tests and a Python worker integration. At inspection the entire directory was untracked in the root repository; `git -C hosted rev-parse --show-toplevel` resolved to the root checkout, so this copy was not an independent nested Git checkout. |
| Financial integration | `hosted/src/lib/engine.tsx` creates `/engine-worker.js`; `src/lib/data.ts` imports `public/bootstrap.json`. `hosted/AGENTS.md` requires shared Python financial arithmetic and byte-identical integration assets. React code and Python releases need a versioned integration contract, even if developed independently. |
| Hosted private records | `hosted/src/integrations/supabase/`, `src/lib/workspace.tsx` and `drizzle/` define a separate hosted authentication/data path. Source presence is not evidence that migrations or policies are deployed correctly. |
| Public evidence and examples | Tracked `data/public/`, `data/market/`, blank `data/intake/` templates and `fixtures/` contain reference/research/demo inputs and outputs. Some are runtime dependencies of demo generation, not disposable build directories. |

`hosted/AGENTS.md` says pushed commits to the connected branch sync to Lovable and forbids rewriting published history. That is a local integration instruction, not verification of the remote connection or which branch/root Lovable currently edits. Establish that mapping before moving directories or pushing this export.

## Prioritized actions

### P1 — Give the imported frontend an explicit source-control contract

The root workflow only checks Python; the untracked `hosted/` export would not be included in a clean clone or checked by its current CI. Decide whether the canonical frontend lives in this monorepo under `hosted/` or in a separately maintained Lovable repository. Record the connected repository, branch, editable project root, export revision and synchronization direction. If adopting the monorepo, commit the reviewed frontend source and lockfile, then validate from a clean clone. If retaining separate repositories, document the export/import process and release linkage rather than treating this local copy as an automatic sync.

Replace the generic `hosted/README.md` clone instructions with root-aware instructions (`cd hosted`) and exact supported Node/package-manager versions. `package-lock.json` is present and not ignored; choose one package manager and use its frozen install mode in CI. Do not infer that `hosted/` can be moved safely just because it builds locally.

### P1 — Split checks so failures identify their owning system

`.github/workflows/test.yml` has one matrix job on Python 3.11 and 3.14. Each job runs the complete unittest suite followed serially by CLI examples, research/model comparisons and static demo generation. Any failed step prevents the later smoke checks from running. There is no hosted Node install, frontend test, lint, type-check or build step.

Recommended separate jobs/workflows:

1. **Python correctness:** retain the full Python-version matrix and unittest suite as a required check.
2. **Python CLI/static export:** run representative command smoke checks and `build-demo` independently of the unittest job; retain complete coverage across the jobs. Upload the generated demo/manifest on success for review rather than committing distribution directories.
3. **Hosted offline validation:** frozen install in `hosted/`, frontend unit/routing tests, TypeScript check, lint and build. `package.json` has no dedicated type-check script today; define one explicitly. Use synthetic configuration as needed and keep privileged database credentials out of the browser build.
4. **Engine integration parity:** regenerate the kit and compare the embedded Python source/manifest plus worker contract against the frontend assets. Gate Python changes that affect the exported module set and frontend changes that consume it.
5. **Hosted database integration:** separately provision an approved disposable test database, apply migrations and run isolation/RPC checks. `workspace-isolation.integration.test.ts` silently skips its suite unless all three Supabase environment variables are present; an ordinary green `npm test` therefore does not establish live isolation. Make required integration execution fail clearly when its configuration is missing, and preserve a distinct skipped/not-run status elsewhere.
6. **Research/public-data refresh:** run model tournaments and evidence refresh checks separately from operational engine checks. Preserve frozen inputs and provenance; avoid live external downloads in correctness tests. Report their failures separately without claiming operational arithmetic is broken.

Use job-level dependency ordering only for genuine prerequisites. Keep meaningful engine and isolation checks required for relevant releases. Independent checks improve diagnosis; they do not justify releasing a coupled feature with a failed dependency. Configure branch protection separately after check names stabilize. Start without path filters; if filters are introduced, include shared fixtures, public evidence, integration generation and workflow/config files so cross-boundary changes still run the right checks.

### P1 — Make environment exclusions explicit before importing more files

Root `.gitignore` excludes `.env`, SQLite ledgers, virtual environments, raw/private data and selected market downloads. The hosted ignore file excludes dependencies, build directories and local tool caches. `git check-ignore` confirmed `hosted/.env` and `hosted/node_modules` are excluded. Environment values were not read for this audit.

Add explicit environment-variant exclusions such as `.env.*` with a deliberate exception for a sanitized `.env.example`; add root build/cache exclusions appropriate to the chosen output directories. Review `git status --ignored` and the staged file list before the frontend import. An ignore rule prevents accidental addition of untracked files; it does not remove already-tracked material or secure practice data. Keep only variable names and placeholder values in a committed example. The hosted live integration test uses a service-role key for throwaway account setup; keep it in the isolated test environment and never in a `VITE_*` variable.

### P2 — Manage generated assets by provenance, not extension

`build_demo` generates `bootstrap.json`, `engine.json`, `engine-manifest.json` and example audit output, and copies a fixed Python module list. `hosted/public/` carries the first three plus the worker and copied guides. Introduce a reproducible integration-kit generation/check command with a source revision, manifest and regeneration instructions; preserve the current byte-identity requirement until deliberately updating that contract. Do not hand-edit the embedded Python JSON. Do not delete its bootstrap snapshot while `src/lib/data.ts` imports it.

`hosted/src/routeTree.gen.ts` identifies itself as generated. Decide whether to retain it as a reproducible checked-in artifact required by the framework/export workflow or regenerate it during builds; document the decision and exclude it from manual formatting as its header requests. Drizzle migration SQL, snapshots and journal are migration history, not generic build trash; keep the coherent migration set and review changes together.

Tracked `data/public/` is about 380 KB and `data/market/` about 216 KB at inspection. `demo_context()` directly reads several public JSON/CSV files and `data/market/report.json`. `drugtreasury/market.py` also writes report/state snapshots. Removing research reports indiscriminately can break demo generation or discard retained evidence. Inventory each report's producer, consumers, frozen inputs and refresh policy before moving it. Archive obsolete material through a reviewed change that updates links and consumers. Retain font licenses alongside tracked web font assets.

### P2 — Resolve contradictory onboarding instructions

`hosted/INTEGRATION.md` describes a synthetic frontend with “No auth/database provision or public deployment,” while `hosted/AGENTS.md` explicitly requires hosted authentication and database-backed clinic records and source includes that work. Mark the former as the original synthetic integration specification and add the current boundary/operating guide. The root README principally describes the original portal and local service. Give incoming engineers one map distinguishing original demo, local clinic API and hosted clinic workspace, with separate commands and release evidence for each.

### P3 — Remove extras only after a consumer check

Safe routine cleanup candidates are ignored local dependencies, caches, logs and generated distribution directories when not in use; they should remain reproducible and outside version control. No such deletion was performed here. The large set of generic hosted UI components may include unused export scaffolding, but filename count is not proof of non-use. Check direct/dynamic imports, route generation and stylesheet dependencies before removing components or dependencies, then run the relevant frontend build and tests. Preserve source guides, fixtures, migration records and public evidence until their consumers and retention purpose are known.

## Suggested implementation order

First establish canonical frontend ownership and synchronization. Then review the staged frontend import and ignore rules, add independent offline frontend and Python checks, and add deterministic engine-kit parity. Finally wire isolated database verification, reorganize onboarding, and remove individually proven-unused assets in small reviewable changes. No branch changes, commits, code edits or file deletion were performed by this audit.
