# Prepare a clinic import

Use a clinic-approved export containing only the fields needed for the review. Keep patient details and other unrelated private columns out of the source file. This importer supports cases, supplier quotes and completed outcomes from CSV or tab-separated text, including Excel exports. It does not provide universal EHR, PDF, raw 835 or supplier-system ingestion. Those adapters require separate authorized samples and validation.

1. Export a worksheet as UTF-8 CSV or tab-separated text. Keep one header row with unique, nonempty names and one record per case (or case/quote pair). Preserve NDCs as text; Excel may otherwise remove leading zeroes.
2. Select cases, quotes or outcomes and the actual delimiter. The preview does not guess the delimiter.
3. Review suggested column names and explicitly confirm every mapping. Every source column must be mapped or explicitly ignored. Every required canonical field must have one source column or one constant for the whole batch. A constant and column cannot both supply the same field.
4. Confirm dates and units. ISO dates use `YYYY-MM-DD`. For another supported date convention, select it explicitly for that entire canonical column: `MM/DD/YYYY`, `DD/MM/YYYY` or `YYYYMMDD`. `01/02/2026` is never guessed. Convert mixed-format columns at the source.
5. Review diagnostics by source line, correct the export or mapping, and repeat. Only a fully valid batch returns normalized CSV and rows. Preview does not save, stage or commit clinic records; use the separate authorized workspace workflow after review.

The batch limit is 1 MiB and 5,000 data records. The normalized result must also fit 1 MiB. CSV quoting and embedded newlines are parsed as records; diagnostic row numbers refer to the physical line where a record ends. A malformed header or mapping produces a batch-level diagnostic at row zero. Hashes identify the exact source text, effective mapping and successful normalized CSV without reproducing source values in diagnostics. Lineage connects each canonical row to its source line; mapping preview identifies source columns and whether constants are used. Preview results themselves contain private records when the upload does: handle them within the approved clinic environment.

## Required fields

| Kind | Required canonical columns |
| --- | --- |
| Cases | `case_id`, `decision_date`, `service_date`, `ndc`, `billable_units`, `consumed_units`, `units_per_package`, `available_inventory_units`, `inventory_cost_per_unit`, `net_collectible_per_unit`, `downside_net_collectible_per_unit`, `minimum_contribution`, `capital_limit` |
| Quotes | `case_id`, `quote_id`, `supplier`, `ndc`, `quoted_date`, `valid_through`, `available_date`, `available_packages`, `landed_cost_per_package` |
| Outcomes | `case_id`, `observed_quote_id`, `outcome_date`, `collections_complete`, `actual_consumed_cost`, `actual_collected_revenue`, `cms_payment_limit` |

Use exactly 11 normalized NDC digits; no zero-padding or package conversion is inferred. Use plain nonnegative decimal strings such as `123.45`, without currency symbols, thousands separators or scientific notation. Package count must be whole. Confirm the supplier's package definition and the financial meaning of each amount before mapping it. “Quantity” does not establish packages versus billing units; “SupplierPrice” does not establish landed cost per package. These generic columns receive no automatic mapping. Suggestions match exact canonical names or a small set of explicit aliases, require review, and suppress conflicting target suggestions.

Case validation checks decision/service chronology, consumed versus billed units and downside/base collection relationships. Quote dates must respect quoted/available/valid-through chronology. Outcome collection completion uses `true` or `false`. Duplicate case identities, or duplicate case/quote pairs, block the entire batch. Cross-file references and workspace permissions remain the responsibility of the separate staging/commit workflow.

## Mapping interface

`preview_clinic_csv` accepts exactly `kind`, `csv` and `mapping`. Mapping supports `delimiter` (comma by default; tab, semicolon and pipe also supported), `columns` (source header to canonical field), `constants` (canonical field to text), `ignored_columns` (source header list), and `date_formats` (canonical date field to one supported Python format: `%Y-%m-%d`, `%m/%d/%Y`, `%d/%m/%Y`, `%Y%m%d`). Unspecified optional mapping objects/lists default to empty. Unknown fields and duplicate target mappings are rejected. JSON transport must reject duplicate object keys before constructing this dictionary; duplicate CSV headers are rejected by the preview itself.

`can_import` is true only for a valid whole batch. On failure, `rows` is empty, `normalized_csv` and `normalized_sha256` are null, and diagnostics explain the correction without source cell values. This status establishes schema validation, not independently verified prices, collections, savings, coverage or deployment readiness.
