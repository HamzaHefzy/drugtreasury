# Local clinic financial work queue

The local SQLite workspace can turn a saved financial review into assigned follow-up tasks. This is a financial evidence queue, not a patient chart, billing system, collection service or verified recovery register. Enter opaque clinic-local case references; do not enter patient names, birth dates, medical record numbers or clinical notes into task notes or evidence references.

Tasks retain the original saved review finding. Creating a queue does not recalculate dollars, mutate imports or contact a supplier/payer. Resolving a task records a user's workflow assertion with a note and evidence reference; it never establishes recovered cash, savings or independent evidence verification. `verified_recovery` remains `false`.

## Derivation and persistence

Explicitly derive tasks from one saved review. Pending review items each produce a pending-evidence task. Invoice reviews produce a task when the engine-reported remaining potential overcharge is nonzero. Contract-payment reviews use their existing `exception_queue`. Rebate programs produce a task when they have engine-reported actions or are earned but unclaimed. Zero-shortfall invoice findings and rebate programs without follow-up conditions do not create tasks.

Repeated derivation for the same review is idempotent and does not reopen or overwrite existing tasks. The same import can appear more than once in a saved audit list; it is handled once per review. A later saved review has its own independent tasks, which may refer to the same underlying evidence. Do not total task findings across reviews as additional opportunities or recovery.

Each task stores the source review, source import when applicable, and an unchanged JSON finding snapshot. Pending tasks link to the review and its retained source-import list rather than guessing a specific import. State and assignment updates append ordered events with the acting user and timestamp. Application-level SQLite triggers reject changes/deletions to events and source findings and reject deletion of tasks. A machine/database administrator can defeat these controls; this is not tamper-proof storage.

Assignment is limited to existing members of that clinic. There are no new invitation, role or notification capabilities. Events, notes and evidence references survive restart and are included in normal SQLite backups. References are text pointers to evidence kept in the approved clinic process, not uploaded attachments or verified external links.

## API contract

All routes use the existing local cookie session and Host/Origin restrictions. POST requests require JSON and the session's `X-CSRF-Token`. Every route checks clinic membership; cross-clinic review/task IDs return 404. The service stays loopback-only.

Base: `/clinic-api/clinics/{clinic_id}`.

| Method and route | Request | Response |
| --- | --- | --- |
| GET `/tasks` | No body | `{tasks: [...], members: [{user_id, email}], verified_recovery: false}` |
| POST `/reviews/{review_id}/tasks` | `{}` | Same queue response; idempotently derives tasks for the specified saved review |
| GET `/tasks/{task_id}` | No body | One task including its ordered events |
| POST `/tasks/{task_id}` | Nonempty subset of `status`, `assigned_to`, `note`, `evidence_reference` | Updated task including events |

Task fields: `task_id`, `clinic_id`, `review_id`, `kind`, `title`, `source_import_id` (nullable), `finding` (unchanged snapshot), `status`, `assigned_to` (nullable member user ID), `created_at`, `updated_at`, `events`, `verified_recovery: false`. `kind` is `pending`, `invoice`, `underpayments` or `rebates`.

Statuses are `open`, `in_progress`, `resolved`, `dismissed`. Tasks may be reopened. Setting `resolved` requires nonempty `note` and `evidence_reference` in that request; `dismissed` requires a nonempty note. Notes are limited to 2,000 characters and evidence references to 500; unsupported fields, amounts and statuses are rejected. Set `assigned_to` to `null` to unassign. A task update is transactional with its event. Notes and references live in event `detail`; they do not edit the immutable finding.

Example update:

```json
{
  "status": "resolved",
  "note": "Reviewed the discrepancy against the retained supplier response.",
  "evidence_reference": "clinic-controlled-evidence:review-2026-11-04"
}
```

Errors follow the existing server contract: 401 for missing/invalid session, 403 for invalid CSRF or Host/Origin, 404 for inaccessible/missing records, 422 for invalid payload, 503 for storage errors. A failed operation does not partially update task state or append an event.

## Stateless mapping endpoints

The same local session, clinic membership and CSRF checks protect POST `/map-headers` and `/map-preview`. Neither endpoint persists source text or imports.

`/map-headers` takes exactly `{kind, csv, delimiter}`, with kind `cases`, `quotes` or `outcomes`, CSV up to 1 MiB, and explicit delimiter comma, tab, semicolon or pipe. It returns `{fields, headers, suggestions}`; suggestions are review-only aliases from the canonical mapping module. Headers must be unique and nonempty, limited to 200 columns and 500 characters per header. This endpoint reads headers only; it does not certify the batch.

`/map-preview` takes exactly the mapping module request `{kind, csv, mapping}` and returns `preview_clinic_csv` diagnostics, normalized CSV and lineage. The operator must explicitly confirm mappings/constants and use the existing preview/commit workflow to persist normalized records. No unit, patient identity or financial assumption is inferred.

## Verification

`python3 -m unittest discover -s tests -p test_clinic_tasks.py -v` covers actual saved-review derivation, snapshot retention, repeat derivation, restart persistence, cross-clinic isolation, assignment validation, closure evidence, reopening, immutable history, HTTP authentication/CSRF and stateless mapping behavior. These local tests do not certify the separate hosted cloud application or production readiness.
