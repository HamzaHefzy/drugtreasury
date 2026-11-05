# Hosted canonical database deployment — November 4, 2026

Environment: existing DrugTreasury Lovable project `e3131447-8dcc-4524-9e8b-e04943cd9861`, PostgreSQL backend. Authorized existing clinic schema retained. No application audience change or patient-data launch occurred.

## Forward changes

Applied `0001_internal_privileges.sql` and `0002_canonical_financial_records.sql` together in one transaction, guarded against an unexpected baseline ledger, extra ledger rows, or existing canonical tables. The same transaction appended the two forward hashes/timestamps to the existing `drizzle.__drizzle_migrations` ledger. No earlier ledger entry was changed and `0000` was not replayed.

| Entry | SHA-256 recorded | Drizzle timestamp |
| --- | --- | --- |
| 0001_internal_privileges | 307d066ed33096263301a35637d854f54c17f854c39ae63803a1b0e75a8d30b5 | 1793833028607 |
| 0002_canonical_financial_records | 5543531ff906e08f341c469619fec8ff041b13dc84e45074fd4fca5e40eb47e9 | 1793833028608 |

Repository journal now includes those same forward entries. The preexisting ledger's 0000 hash is `8f1462f045b5f23210b4ca451b237d7fa35180214f7817c8bd7f15fb947f7ada`, timestamp `1793829339585`. The exported repository 0000 text hashes to `2970d60533a581ee255089456e89d087ea11d844ba0ca73deda6ba420e3fa49c`. This source/history discrepancy was observed, not repaired by rewriting history. Do not assert byte identity between the export and originally applied 0000. Recover/reconcile the original source before future schema-diff generation. The existing `schema.ts` and empty baseline snapshot are not authoritative live-schema representations.

## Verification actually executed

A separate hosted metadata query returned true for all seven checks:

- Authenticated users cannot execute the internal audit function.
- Anonymous users cannot stage financial imports.
- Authenticated users can execute the intended staging RPC.
- Internal JSON validation helper is not a browser RPC.
- Authenticated users cannot directly insert financial records.
- All three canonical tables have row-level security enabled.
- Source bucket is private and limited to 1,048,576 bytes.

Then the canonical SQL contract from `hosted/tests/database/canonical.sql` ran against the hosted schema inside a transaction. The local-only bootstrap was not applied. Its two synthetic principal UUIDs were replaced with fresh unique test UUIDs; fixtures were rebuilt from the current six synthetic repository sources. Tests switched to the authenticated database role and supplied transaction-local claims. All assertions passed, including staging/commit/review isolation, strict JSON and chronology, duplicate rollback, immutable verification boundary and Storage helper paths. The script ended with ROLLBACK and returned `rolled_back_contract_completed=true`; test users, clinics and records were not committed.

This is actual hosted SQL/role verification. It is not browser authentication or proof that an HTTP JWT, confirmation email, password reset, complete application deployment or Storage object upload/download works. Eleven credentialed application integration tests still remain skipped without their approved test setup. No real clinic records were inspected for these checks.

## Remaining release gates

- Publish and verify the canonical frontend in its intended authenticated hosting environment.
- Test sign-up/confirmation, recovery/redirects, sign-out and two real controlled browser sessions.
- Exercise canonical API requests through authenticated HTTP tokens and actual private Storage operations.
- Wire cloud saved financial reviews/work queues and original-source retention; current cloud intake retains canonical JSON only.
- Verify backups/restore, monitoring and approved data handling before real clinic data.
- Reconcile the baseline source/snapshot before any generated schema push. Never regenerate from the blank schema file.

## Baseline source reconciliation — November 5

The baseline hash discrepancy above was resolved without replaying SQL or changing the live ledger. The export had one surplus trailing newline. Removing only that export-added byte produces SHA-256 `8f1462f045b5f23210b4ca451b237d7fa35180214f7817c8bd7f15fb947f7ada`, exactly matching the preexisting live 0000 ledger. The repository baseline file is now restored to those already-applied bytes in a new ordinary commit; no pushed history was rewritten and no SQL statement changed. The empty generated schema/snapshot remains a separate unresolved issue, so schema generation/push stays guarded.
