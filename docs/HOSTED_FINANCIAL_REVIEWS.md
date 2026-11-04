# Hosted financial review cycle

The canonical frontend uses six record kinds: cases, quotes, outcomes, invoice, underpayments and rebates. These have the same Python canonical schemas as the local application. Legacy generated records are not silently merged into canonical records.

## Source to review

1. Upload an authorized, de-identified CSV or structured JSON request. The browser's shared Python engine validates it and emits canonical JSON. SQL staging independently checks structure; neither stage nor commit establishes verified financial outcomes.
2. Upload original bytes into the private `sources` bucket under clinic/import scope with `upsert:false`. Browser-computed original-byte SHA-256 is metadata; database import hashes refer to submitted canonical JSON, not that original file. An upload error preserves the staged import with explicit recovery instructions. A committed duplicate never overwrites the original source.
3. Inspect canonical evidence and original-file availability, then commit the full batch. The current UI requires original-file availability before committing, but the server structural RPC can also be called without an object. That distinction remains explicit.
4. Open **Financial reviews**, run the complete committed clinic record set through Python, then save the returned snapshot. The loader paginates and rejects count drift, duplicated keys, more than 5,000 records or more than 1 MiB rather than silently reviewing a partial clinic.
5. Reopen the saved review. Decisions, quotes, pending evidence and audit results are rendered from the saved Python snapshot. Source import IDs link to their evidence. The saved input hash covers the exact serialized worker request; the engine manifest hash covers fetched manifest bytes. These are provenance metadata, not server attestation that the browser actually executed the indicated code.

## Shared engine and trust boundaries

`drugtreasury.clinic_review.review_clinic_records` accepts exactly `{financial_records:[{kind,payload,import_id}],source_imports:[id,...]}`. It validates all records, exact provenance sets, canonical fields, duplicate identities, related cases/NDCs and outcome chronology before using the existing purchase and audit engines. It recomputes audits, never trusts supplied precomputed audit results. The caller must load authorized committed rows; Python does not authorize database membership.

SQL `save_financial_review` requires same-clinic committed source imports and fixes `externally_verified=false`. Reviews also carry `verified_market_value=false`. No review or closed task proves recovered cash. Actual paid/credited/received evidence and independent reconciliation remain separate.

## Still pending

The current local clinic application has guided manual entry, a mapping wizard and an assignment/history work queue. Those are not all mirrored into the hosted frontend. Live app publication, confirmation/recovery redirects, authenticated HTTP Storage operations, complete two-account browser verification and real-clinic data handling remain release gates. See HOSTED_RELEASE_CHECKLIST.md and the deployment evidence record.
