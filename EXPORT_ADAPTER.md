# Explicit clinic export preview

`drugtreasury.export_adapter.preview_export(request)` accepts a JSON object and returns a JSON-safe preview. It uses only Python's standard library and the existing portable quote importer. It does not alter cases, persist data, place orders or fetch supplier data.

```json
{
  "csv": "Offer;Cost\nC;44\n",
  "cases": ["supply actual existing case objects here"],
  "mapping": {
    "delimiter": ";",
    "columns": {"Offer": "quote_id", "Cost": "landed_cost_per_package"},
    "constants": {
      "case_id": "DT-1042", "supplier": "EXAMPLE", "ndc": "00069023801",
      "quoted_date": "2026-10-04", "valid_through": "2026-10-10",
      "available_date": "2026-10-08", "available_packages": "20"
    },
    "ignored_columns": [],
    "date_formats": {}
  }
}
```

Replace the illustrative `cases` entry with the selected canonical case objects, including their current `quotes` lists. Every canonical quote field must have exactly one source: an exact original column name in `columns`, or a string value in `constants`. Targets are `case_id`, `quote_id`, `supplier`, `ndc`, `quoted_date`, `valid_through`, `available_date`, `available_packages`, `landed_cost_per_package`. Unknown targets and overlapping mappings block the batch. Duplicate and empty headers block the batch. Every source column must be mapped or explicitly listed in `ignored_columns`; ignoring is an operator decision recorded in the mapping hash.

Delimiter must explicitly be comma, semicolon, tab or pipe. Dates default to exact `%Y-%m-%d`. To convert a date, set its target field in `date_formats` to `%m/%d/%Y`, `%d/%m/%Y` or `%Y%m%d` (ISO is also accepted). The formats require exact zero-padded input. No date detection, NDC repair, price cleanup, unit conversion, currency conversion or package inference occurs. Values pass unchanged except date conversion; the canonical importer trims fields and applies its existing identifier/numeric validation.

Results always include `can_import`, `diagnostics`, `preview`, `source_rows`, `source_row_count`, `original_headers`, `source_sha256` and `mapping_sha256`. Diagnostics have `severity`, nullable `source_row` and `message`. `preview` contains successfully mapped records with `values` and lineage; it is diagnostic only, and can contain invalid domain values when the entire importer rejects the batch. No preview record is independently approved. Domain errors from the existing atomic importer are batch diagnostics with null `source_row`, because that importer does not supply row-level attribution.

`source_rows` records source record ordinals and physical starting/ending lines, including blank and field-count-invalid records. Embedded newlines therefore remain traceable. A parser-level failure reports an error; records that the parser could not finish are not represented as successfully read rows. Neither blank records nor malformed records are silently skipped. All available normalized records are passed together to `import_quotes` against all supplied cases, validating existing case state and duplicate IDs as well as new values. One failed record blocks the whole batch.

Only success includes `normalized_csv`, `normalized_sha256` and `imported_quotes`. The normalized CSV uses the exact canonical header order and can be submitted to the existing `import_quotes` operation with the same selected cases. Revalidate at final import if cases changed after preview. Failures never return an import-ready CSV or mutated cases.

`source_sha256` hashes the exact supplied text's UTF-8 bytes, including BOM and newline spelling. This is text provenance, not a hash of a pre-decoding binary upload; callers must retain the original file themselves if binary provenance is needed. `mapping_sha256` hashes compact sorted-key UTF-8 JSON (Unicode preserved) of the supplied mapping, including explicit ignored columns and constants. Retain that mapping and source alongside the returned provenance; hashes alone cannot reconstruct them. `normalized_sha256` is the existing importer's SHA-256 of the canonical CSV. Limits are 100 KB source text, 200 source records, and the existing 100 KB normalized-import limit. No source contents are sent elsewhere by this function.

Run tests: `python3 -m unittest discover -s tests -p test_export_adapter.py`.
