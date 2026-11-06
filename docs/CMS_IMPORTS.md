# CMS reference imports

Use the [official CMS ASP pricing files](https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files). Select the payment-limit and **ASP** NDC–HCPCS crosswalk for the intended quarter. Do not substitute AWP, OPPS or PrEP tables. Download and retain the original archives in an approved location; the imported CSV member and archive hashes identify the source bytes.

```sh
python3 -m drugtreasury --db /tmp/reference.sqlite3 import-cms prices /path/to/prices.zip --start 2026-10-01 --end 2026-12-31 --origin https://www.cms.gov/files/zip/october-2026-medicare-part-b-payment-limit-files-final.zip
python3 -m drugtreasury --db /tmp/reference.sqlite3 import-cms mappings /path/to/crosswalk.zip --start 2026-10-01 --end 2026-12-31 --origin https://www.cms.gov/files/zip/october-2026-ndc-hcpcs-crosswalk-final.zip
```

The dates and URLs above are an example release selection, not an instruction to reuse a quarter after it expires. Effective dates are explicit operator inputs and must match the source release. Quarantined rows are reported with reasons; an N/A amount or invalid NDC is never replaced with a guessed value. Repeated identical imports are idempotent. Overlapping releases fail ambiguous lookups unless the retained source is explicitly selected.

Normalized CSV input is also supported: prices use `hcpcs,payment_limit`; mappings use `ndc,hcpcs,units_per_package`. Package acquisition units must match the mapping package units. Money and conversion validation happen in Python.

CMS payment limits are published benchmark amounts: do not multiply them again by 1.06. Their presence does not establish coverage, collectible reimbursement, clinical suitability, a supplier price, or a clinic acquisition cost. Contract assumptions and actual collections require their own dated evidence.
