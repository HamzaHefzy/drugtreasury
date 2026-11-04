# Hosted canonical financial intake contract

Migration: `hosted/drizzle/migrations/0002_canonical_financial_records.sql`.

This is a forward-only addition. It preserves the legacy `imports`, `staged_rows`, `cases`, `quotes`, `financial_documents` tables, migration `0000`, and their RPCs. Canonical financial imports use new tables and new RPCs; the old schemas must not be presented as compatible with Python intake.

## Authority and validation boundary

SQL validates JSON structure, bounded scalar types and canonical relationships. It does **not** execute the financial engines, establish financial correctness, verify a supplier/contract/payment, or certify a file as free of sensitive information. A structurally accepted but financially inconsistent invoice or underpayment context can remain staged/committed evidence while the Python engine withholds monetary results. UI copy must distinguish “structure accepted” or “saved evidence” from “financial review passed.”

Every authenticated RPC checks current clinic membership using `auth.uid()`. New tables grant authenticated members `SELECT` only, with clinic-scoped RLS. Inserts and state transitions go exclusively through the authorized `SECURITY DEFINER` RPCs with fixed search paths. Direct writes are not granted to browser roles or `service_role`. Internal JSON/schema helpers explicitly revoke `PUBLIC`, `anon`, `authenticated` and `service_role` execute privileges, including ambient default grants. Existing audit writer privileges remain revoked by migration `0001`.

## Tables

`public.financial_imports`:

| Column | Contract |
| --- | --- |
| `id`, `clinic_id`, `kind`, `filename` | UUID import and clinic; supported kind; 1–200 character label |
| `source_text`, `source_sha256` | Exact submitted canonical JSON text and server-computed SHA-256 of its UTF-8 bytes |
| `normalized_payload`, `normalized_sha256` | Parsed JSONB and SHA-256 of PostgreSQL JSONB text; null on structural rejection |
| `status` | `staged`, `committed`, or `rejected` |
| `row_count` | Canonical row count; one for a financial request object; zero for rejected structure |
| `diagnostics` | JSON array of `{row, message}`; generic messages avoid echoing submitted values |
| `created_by`, `created_at`, `decided_at` | Authenticated principal, server-created timestamp, transition timestamp |

`public.financial_records` stores `clinic_id`, `kind`, `record_key`, canonical `payload`, `import_id`, `created_at`. Its primary key is `(clinic_id, kind, record_key)`. The import reference records provenance; existing records are never silently overwritten.

`public.financial_reviews` stores `id`, `clinic_id`, `snapshot`, `engine_version`, `engine_manifest_sha256`, `input_sha256`, `source_import_ids`, `externally_verified`, `created_by`, `created_at`. `externally_verified` is forced false by the RPC and a table check. The snapshot is caller-provided output, not an attested execution; engine/version/hash metadata does not establish that the named code ran or that an input hash matches a clinical source.

## `stage_financial_import`

Signature: `stage_financial_import(p_clinic uuid, p_kind text, p_filename text, p_content text) -> jsonb`.

Supported kinds: `cases`, `quotes`, `outcomes`, `invoice`, `underpayments`, `rebates`. Singular legacy `underpayment`/`rebate` are deliberately not accepted here.

`p_content` must be JSON text, 1 byte through 1 MiB. A CSV mapping wizard must explicitly preview its conversion and submit canonical JSON. This RPC does not parse CSV or spreadsheets. Keep the original source separately in the private Storage bucket. `source_sha256` hashes the submitted JSON text, **not** the original CSV/XLSX bytes. Preserve an original-file hash in the client/provenance workflow if needed; do not confuse these two artifacts.

Recursive duplicate object keys are rejected on PostgreSQL's `json` representation **before** conversion to `jsonb`. JSON floating point is rejected recursively; nonfinite JSON tokens are rejected by the JSON parser. Decimal amounts must be bounded nonnegative strings (up to 12 integer digits and 6 fractional digits at this structural layer). The Python engines can impose narrower precision, positivity, currency, package, eligibility and financial constraints. Dates must be real `YYYY-MM-DD` dates; NDCs must contain exactly 11 digits. Scalar strings are bounded at 500 characters and reject control characters. JSON nesting is bounded to 32 levels and each array to 5000 entries. Numeric JSON integers are allowed only for invoice `packages`/`tier_*_packages` and rebate `warning_days`, up to 1,000,000,000 at this layer. Canonical identifiers use up to 128 letters/digits/underscore/period/colon/hyphen.

Cases, quotes and outcomes require nonempty arrays of at most 5000 objects with **exactly** the fields from `drugtreasury/intake.py`:

- Cases: `case_id`, `decision_date`, `service_date`, `ndc`, `billable_units`, `consumed_units`, `units_per_package`, `available_inventory_units`, `inventory_cost_per_unit`, `net_collectible_per_unit`, `downside_net_collectible_per_unit`, `minimum_contribution`, `capital_limit`.
- Quotes: `case_id`, `quote_id`, `supplier`, `ndc`, `quoted_date`, `valid_through`, `available_date`, `available_packages`, `landed_cost_per_package`.
- Outcomes: `case_id`, `observed_quote_id`, `outcome_date`, `collections_complete`, `actual_consumed_cost`, `actual_collected_revenue`, `cms_payment_limit`. `collections_complete` is a JSON boolean after mapping CSV `True`/`False` text. Monetary/numeric quantities remain decimal strings.

The other kinds require one request object with the exact root fields of existing Python engines:

| Kind | Root fields | Nested allowlists |
| --- | --- | --- |
| `invoice` | `evidence_type`, `selected_reference`, `purchase_eligibility`, `selected`, `invoice`, `credits` | Selected/invoice context and price fields, eligibility evidence, issued credits, matching `clinic_imports._json_schema` |
| `underpayments` | `as_of`, `evidence_type`, `lines` | `LINE_FIELDS`, `CONTRACT_FIELDS`, `ACTUAL_FIELDS`, filing deadlines, subsequent adjustments, CAS entries from `underpayments.py` |
| `rebates` | `as_of_date`, `evidence_type`, `warning_days`, `programs` | `PROGRAM`, `PURCHASE`, `CLAIM`, `CREDIT`, `RECEIPT`, tier fields from `rebate_tracker.py` |

Unknown root or nested fields are rejected. Nested evidence objects use allowlists and may omit financial context; missing/unsupported financial evidence remains the Python engine's responsibility. Underpayment contract/adjudication/deadline may be null, and rebate claim may be null. This deliberately supports storing a structurally valid manual-review request without asserting a financial pass. Changing Python request field constants requires a reviewed forward migration and new fixtures; this SQL migration is an explicit versioned contract, not dynamically coupled Python execution.

Response example:

```json
{
  "import_id": "<uuid>",
  "status": "staged",
  "duplicate": false,
  "row_count": 3,
  "diagnostics": [],
  "source_sha256": "<64 lowercase hex>",
  "normalized_sha256": "<64 lowercase hex>",
  "validation_scope": "structure_only"
}
```

Malformed structure returns a saved `rejected` import with generic diagnostics, null normalized fields and zero rows. Invalid kind/clinic access/filename or content outside the byte limit raises an RPC error instead of storing an unbounded row.

Unique indexes on `(clinic_id,kind,source_sha256)` and `(clinic_id,kind,normalized_sha256)` make staging idempotent and concurrency-safe. Key-order/whitespace aliases of the same JSON request return the original import (`duplicate=true`) and its original source hash/text. Array order and decimal-string spelling are preserved; the server does not infer equivalence between different rows/order or `"1"` and `"1.00"`. Rejected imports are immutable evidence for their submitted identity; a correction must produce a genuinely different request. These hashes differ from Python's canonical serialization and must not be substituted for the Python engine's `input_sha256`.

## `commit_financial_import`

Signature: `commit_financial_import(p_import uuid) -> jsonb`.

The RPC locks the import row, checks membership and serializes clinic commits with a transaction advisory lock. It inserts a whole batch within a rollback boundary. On any duplicate canonical key or relationship failure, no record from that batch remains; the import becomes `rejected` with diagnostics. Already committed or rejected imports return their existing status without inserting again.

Keys:

- Cases and outcomes: `case_id`.
- Quotes: JSON-array text `[case_id, quote_id]`. A supplier's repeated quote ID across different cases does not collide.
- Invoice/underpayment/rebate requests: server SHA-256 of the full normalized request JSONB text.

Quotes must reference a committed canonical case in the same clinic and match its exact NDC. Outcomes must reference that clinic's committed case and its exact observed quote. `outcome_date` must be on/after service. A completed outcome must use a quote with `quoted_date <= decision_date`. No nearest-quote substitution or correction overwrite occurs. Other financial request kinds do not refer to legacy case/quote IDs; their exact evidence context is reviewed by the Python engines.

Response: `{import_id, status, rows, diagnostics}`. `rows` is the committed row count, or zero on rejection. Do not treat `committed` as external verification or a financial-engine pass.

## `save_financial_review`

Signature: `save_financial_review(p_clinic uuid, p_snapshot jsonb, p_engine_version text, p_engine_manifest_sha256 text, p_input_sha256 text, p_source_import_ids uuid[]) -> uuid`.

Requires authenticated membership, an object snapshot of at most 1 MiB, a 1–120 character version, lowercase 64-hex manifest/input hashes, and 1–5000 non-null source import IDs. Every source must be committed in the same clinic. Unknown, rejected, staged and cross-clinic source IDs fail. Client snapshots that claim `externally_verified=true` at any nesting level are rejected. The stored database flag is always false. The server does not reproduce browser calculations or check the claimed Python hash against a snapshot; genuine server-side engine attestation would require another versioned protocol.

## Private original-file Storage

The existing `sources` bucket stays private with its migration-0001 1-MiB file limit. `can_upload_source(name)` preserves the legacy path/check rules and adds canonical imports: `<clinic_uuid>/<import_uuid>/<filename>`, current member, import status staged, and import creator equals caller. Upload the original source while the import is staged. Committed/rejected imports cannot authorize a new upload. No overwrite/update policy is added.

`can_read_source(name)` preserves legacy member-only clinic namespace reads, safely rejecting malformed UUID paths. This includes both legacy and canonical source objects. Paths do not prove source-byte equivalence, verification or content suitability. No public buckets or anonymous reads are introduced.

## Verification and rollout

The migration has been applied only to an isolated disposable PostgreSQL 17 database for local QA; this does not imply a hosted deployment. Run `hosted/tests/database/bootstrap.sql`, migrations in order, then `hosted/tests/database/canonical.sql` with `psql -v ON_ERROR_STOP=1`. The contract test rolls its data back.

The PostgreSQL suite uses two actual UUID users, `SET ROLE authenticated`, and JWT `sub` claims. It checks all six current canonical fixtures, exact quote composite keys, alias deduplication, direct-write/helper/audit denial, two-clinic RLS and RPC isolation, full-batch rollback including within-file duplicates, duplicate JSON keys before JSONB, floating-point/NaN rejection, real dates/NDCs, byte/row bounds, missing case/quote and NDC relationships, outcome chronology, unverified snapshots and committed same-clinic source provenance, and private original-file access. Hosted migrations should be reviewed and applied separately through the authorized deployment process; local QA is not a claim that the hosted database has changed.
