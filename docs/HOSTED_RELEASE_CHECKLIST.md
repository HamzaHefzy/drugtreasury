# Hosted canonical workflow release checklist

Local audit: November 4, 2026. This checklist distinguishes a tested database contract from a functioning hosted, authenticated financial workflow. It is not evidence that any migration, frontend build or auth configuration has been deployed.

## Verified locally

- [x] PostgreSQL 17 can bootstrap the test harness and apply `0000_clinic_workspace.sql`, `0001_internal_privileges.sql`, then `0002_canonical_financial_records.sql` in that order.
- [x] The actual PostgreSQL canonical contract suite passes with current synthetic fixtures for cases, quotes, outcomes, invoice variance, underpayments and rebates.
- [x] Two UUID users under `SET ROLE authenticated` and distinct JWT `sub` claims exercise clinic-scoped RLS and RPC isolation.
- [x] Canonical import deduplication, atomic commit rollback, source hashes, exact relationships, outcome chronology, strict JSON handling, privileged-helper denial and unverified review/source gating pass the contract assertions.
- [x] A repeatable runner creates a fresh, randomly named local QA database, runs these checks, and removes only that run's database afterward.

Run from the repository root:

```text
python3 scripts/test_hosted_database.py --container drugtreasury-postgres-qa
```

The explicitly named `drugtreasury-postgres-qa` container must already be running from a `postgres:17` image. The runner requires a local Unix-socket Docker daemon and connects to PostgreSQL over the Unix socket **inside that container**. It refuses arbitrary container names, connection URLs, database names, remote Docker endpoints and non-17 servers. It never reads `.env` files, hosted URLs/keys, container environment secrets, or private clinic data. A unique `dt_canonical_qa_<uuid>` database is created without `IF NOT EXISTS`; an existing database is never reused or dropped. Cleanup failure makes the run fail and reports that run's database name.

The runner reads the SQL migration files directly, not Drizzle's journal. It intentionally warns about journal omissions rather than treating local SQL success as deployment readiness. It does not invoke a hosted migration service or the credentialed live integration suite.

### Fixture settings

`canonical.sql` runs within a transaction, sets up its two synthetic principals/clinics and rolls the test data back. Its six `dt.fixture_*` settings are required before its assertion block. The runner replaces the checked-in fixture-setting statements in memory using the current repository fixtures; it does not modify SQL or fixture files:

| Setting | Current source | Conversion |
| --- | --- | --- |
| `dt.fixture_cases` | `fixtures/pilot_cases.csv` | Array of field dictionaries; decimal quantities remain strings |
| `dt.fixture_quotes` | `fixtures/pilot_quotes.csv` | Array of field dictionaries |
| `dt.fixture_outcomes` | `fixtures/pilot_outcomes.csv` | Array; CSV true/false becomes JSON boolean |
| `dt.fixture_invoice` | `fixtures/variance_demo.json` | One request object |
| `dt.fixture_underpayments` | `fixtures/underpayment_review.json` | One request object, including intentionally incomplete evidence |
| `dt.fixture_rebates` | `fixtures/rebate_tracker.json` | One request object |

Directly running `canonical.sql` uses its embedded synthetic fixture snapshots. Use the Python runner when verifying current fixture/schema compatibility. Neither route proves that real-world financial outputs are correct or that a browser authenticated through the hosted identity provider.

## Database deployment gates

- [ ] Reconcile `hosted/drizzle/migrations/meta/_journal.json` with the actual deployment mechanism. At audit time it lists only `0000_clinic_workspace`; SQL files `0001_internal_privileges` and `0002_canonical_financial_records` are absent. A runner that follows only that journal will not discover those files. Do not claim that their presence on disk means they deployed.
- [ ] Inspect the authorized hosted migration ledger and schema through the deployment service before selecting pending changes. Preserve the already-applied `0000` and every legacy table. Apply only unapplied forward migrations. Do not replay `0000` or overwrite its recorded history.
- [ ] Choose one reviewed migration tracking path. If Drizzle is the deployment mechanism, register the later migration entries using the project's migration workflow and verify the generated plan. If another service applies explicit SQL, record the ordered `0001`/`0002` deployment in that service and reconcile the repository journal before later Drizzle use.
- [ ] Address `hosted/drizzle/schema.ts`, which is an intentionally blank generated file at audit time. It is not a representation of the live schema. Do not generate destructive schema-diff operations from this empty file or use a schema push as a substitute for the reviewed forward migrations.
- [ ] After authorized deployment, verify new table/RPC existence, fixed function search paths, explicit execute/write grants, RLS policies, private `sources` bucket and 1-MiB limit. Confirm internal audit/helpers are not callable by browser, anonymous or service roles.
- [ ] Regenerate/update Supabase types against the deployed canonical schema and verify canonical RPC signatures, especially plural `underpayments`/`rebates`, boolean outcomes and UUID-array review provenance.
- [ ] Retain a deployment record identifying the environment, exact migration files/hashes and resulting ledger. Local test output cannot fill this gate.

The three canonical tables and their detailed contracts are documented in `docs/HOSTED_DATABASE_CONTRACT.md`. Staging/commit is structural evidence acceptance, not a financial-engine pass. A saved review is caller-provided output with `externally_verified=false`.

## Hosted UI and RPC gates

The initial audit found the following legacy path in the checked-in hosted app. These are integration checks to close and re-run against the final frontend changes:

| Surface | Observed audit path | Required canonical behavior |
| --- | --- | --- |
| Imports | `app.imports.tsx` reads `imports`, calls `stage_import`, uses legacy templates | Mapping/preview submits canonical JSON to `stage_financial_import`, shows `diagnostics` and structure-only status, and lists `financial_imports` |
| Review | `app.review.$importId.tsx` reads `imports`/`staged_rows`, calls `commit_import`/`discard_import` | Reads canonical `normalized_payload`, calls `commit_financial_import`, reports full-batch rejection and exact provenance; no canonical discard RPC currently exists |
| Overview | `app.index.tsx` counts legacy `cases`/`quotes`/`financial_documents` | Counts the intended canonical records and reviews, without merging legacy and canonical counts as if their schemas matched |
| Supabase types | `integrations/supabase/types.ts` contains legacy tables/RPCs | Canonical tables/RPCs typed after actual deployment |
| Integration tests | `workspace-isolation.integration.test.ts` exercises legacy RPCs | Add canonical browser/API coverage and verify the final hosted workflow; local SQL assertions do not replace it |

- [ ] Make the manual entry and mapping wizard produce the exact Python canonical fields; preview the submitted case, quote and outcome data before saving. Keep decimal amounts as strings and completed collections as a boolean.
- [ ] Upload the original file to private Storage while its import is staged. Preserve a recoverable failure state if the upload fails. The server's `source_sha256` hashes submitted JSON text, not original CSV bytes; do not label it as the original-file hash.
- [ ] Load committed canonical payloads into the intended Python/Pyodide engine. Withhold calculations when required financial evidence is missing or invalid. Keep origin/decision-time restrictions intact.
- [ ] Save review snapshots with actual engine version/manifest/input metadata and all committed same-clinic source import IDs using `save_financial_review`. A client hash is provenance metadata, not server attestation.
- [ ] Keep rejected/staged/committed/saved-review states distinct. A staged or committed import must not display “financial checks passed” solely because SQL accepted it.
- [ ] Handle structural rejection diagnostics, duplicate imports, duplicate canonical record keys, missing case/quote joins, failed original-file upload, engine load failure and expired sessions with useful recovery paths.
- [ ] Verify reload persistence and clinic switching in the final UI: records/reviews must come from the selected clinic and remain isolated from another signed-in account.

## Treatment case entry and patient data scope

The feasible current product is a **financial treatment case** tied to an opaque clinic-controlled case reference. `intake.py` defines financial assumptions and exact NDC/quote relationships; it does not define patient names, birth dates, medical record/member numbers, clinical notes or a patient chart. A case-entry form can capture those existing financial fields and run the existing calculation without introducing patient identifiers.

- [ ] Label this as treatment-case/financial entry and explain how the clinic supplies its opaque case reference. Keep any patient-to-case mapping in the clinic's approved system.
- [ ] Do not present patient registration, patient identity lookup, chart storage, clinical decision support or a patient portal as delivered by this canonical database foundation.
- [ ] Preserve the current hosted scope notices until an authorized review changes the product's permitted data scope. Existing code states financial records only, no patient identifiers/clinical notes, and no HIPAA-ready/BAA claim. This audit does not establish that a vendor agreement or privacy/security approval exists.
- [ ] Do not interpret strict JSON field allowlists as a sensitive-data detector: free-text values or source uploads can still contain inappropriate information. Any expansion to identified patient data requires a separately designed and approved workflow, controls and external arrangements before release.

## External settings and final hosted smoke test

These items cannot be established or completed from the local database harness alone. No private credentials were inspected during this audit:

- [ ] Confirm the intended hosted project, published application origin and authorized deployment target. Deploy the reviewed database and frontend versions to that same environment.
- [ ] Supply the deployment's Supabase public URL/publishable key to the client build and required server configuration through the approved hosting settings. A service-role key must not be added to browser code. Presence in local files is not proof that the published build received the settings.
- [ ] Configure/verify the identity provider's site URL and allowed redirects for the actual published origin, `/app` email confirmation and `/reset-password` recovery flow.
- [ ] Verify email confirmation, password reset and outbound mail delivery for real controlled test accounts. Existing form code invokes these APIs but cannot prove provider settings or delivery.
- [ ] Run the final published flow with two controlled accounts: sign up/confirm, sign in, create separate clinics, enter a synthetic treatment case, stage/preview canonical quotes and outcomes, save a financial review, reload, switch clinics, sign out and recover a password. Verify cross-clinic record and source access is denied.
- [ ] Keep test accounts/data confined to the authorized test environment. The existing credentialed integration test creates/deletes remote users and legacy rows; it is not a read-only test and should not be pointed casually at a production project.

A release is complete only when the relevant database, UI, auth and published-environment gates are closed with evidence. Passing the local PostgreSQL runner establishes the isolated SQL contract; it does not establish hosted deployment, email delivery, patient-data authorization, or external financial verification.

## Canonical intake implementation follow-up

The subsequent canonical-intake change replaces the legacy paths in the historical audit table above for imports, import review/commit and overview counts. All six kinds use the shared Python `clinic-import-preview` operation; CSV parsing and evidence validation are not reimplemented in TypeScript. Canonical table/RPC types were added from the reviewed SQL contract, not regenerated from a verified live deployment. Hosted TypeScript, production build and 14 offline tests pass; 11 credentialed legacy tests remain skipped.

The implementation deliberately retains canonical JSON rather than original uploaded CSV bytes and says so in the UI. Original-file Storage upload remains an open gate. Canonical discard is not implemented, so its incompatible legacy action was removed. Cloud saved financial reviews and work queues still require integration. The working guided one-record form, mapping wizard and queue currently belong to the local clinic application. None of these local/offline checks closes the live migration/auth/published-environment gates above.

## Hosted deployment verification update

On November 4 the database action limit cleared. Forward migrations 0001/0002 were applied transactionally and recorded in the existing live Drizzle ledger; the repository journal now registers both entries. Seven hosted privilege/RLS/bucket checks and the full synthetic SQL contract passed in the actual hosted database, with all contract test records rolled back. See `docs/deployments/2026-11-04-hosted-canonical.md` for exact hashes, scope and evidence.

This closes the earlier **unapplied forward migrations** and **missing journal registrations** findings, plus the tested database role/structural/clinic-isolation gates. The baseline export/hash discrepancy and empty schema snapshot remain unresolved; do not generate schema diffs from them. HTTP/browser auth, deployment, original-file uploads, cloud reviews/queues and production data handling remain open. Earlier audit sections are historical observations, not a claim that those database fixes are still unapplied.

## Financial review and source-retention implementation follow-up

The next frontend revision adds `/app/financial-reviews`, loading the complete clinic-scoped canonical record set, running the shared Python review operation and saving/reloading snapshots with exact source IDs, input hash, engine version and manifest hash. Results and task-like pending evidence remain explicitly unverified; the cloud work queue is still separate unfinished work. The new shared Python function has local Workspace result-parity and strict cross-file tests.

The import UI now uploads original bytes into private `sources` Storage after staging, without overwrite. An upload failure leaves a recoverable staged import; committed duplicate imports do not overwrite or claim to retain a newly selected alias. Detail pages use authenticated downloads, never public object URLs. UI commit checks original-file availability. This is a frontend workflow check; the structural commit RPC itself does not require that a Storage object exist, and uploaded metadata is not external verification. Actual HTTP Storage/auth browser tests remain open.

TypeScript, production build, 29 offline frontend tests and 373 backend tests passed locally for this combined revision; eleven credentialed legacy frontend tests remain skipped. These implementation checks do not establish final published browser behavior.

The November 5 baseline reconciliation found the export's extra trailing newline and restored 0000 to the exact SHA-256 already in the live ledger. The baseline source/hash discrepancy is closed; no database replay or ledger rewrite occurred. The blank schema/snapshot still must be reconstructed before generated schema diffs are allowed.
