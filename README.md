# DrugTreasury backend

An executable first backend for MarginGuard: deterministic drug economics, effective-dated CMS reference data, and a balanced financial subledger. No frontend or third-party runtime dependencies. Python 3.11+.

## Run now

From this repository:

```sh
python3 -m unittest discover -s tests -v
python3 -m drugtreasury --db demo.sqlite3 demo
```

The synthetic example purchases a $900 package, bills 10 units against a $120.123 per-unit benchmark, and receives $800 payer cash. It reports $301.23 benchmark contribution and **-$100.00 cash contribution**. The $200 patient responsibility is a receivable, not cash. All fixture identifiers and amounts are fictional.

For an isolated development environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m unittest discover -s tests -v
```

No database server, cloud account, API key, or paid subscription is needed. SQLite persists locally. GitHub Actions runs tests and the demo on Python 3.11 and 3.14.

## Official CMS imports

Download quarterly payment-limit and ASP NDC-HCPCS ZIP files from:
https://www.cms.gov/medicare/payment/part-b-drugs/asp-pricing-files

```sh
python3 -m drugtreasury --db reference.sqlite3 import-cms prices /path/to/prices.zip --start 2026-10-01 --end 2026-12-31 --origin https://www.cms.gov/files/zip/october-2026-medicare-part-b-payment-limit-files-final.zip
python3 -m drugtreasury --db reference.sqlite3 import-cms mappings /path/to/crosswalk.zip --start 2026-10-01 --end 2026-12-31 --origin https://www.cms.gov/files/zip/october-2026-ndc-hcpcs-crosswalk-final.zip
```

The ZIP adapter selects the accessible payment-limit CSV or **ASP** crosswalk CSV; it does not conflate AWP, OPPS, or PrEP files. Handles UTF-8/Windows-1252, preambles, numeric CPT codes, annual crosswalk headers and BILLUNITSPKG. It stores CSV SHA-256, source URL/member, effective interval and all rejected row contents/reasons. Output also reports archive SHA-256. Effective dates are explicit operator inputs and must match the source release.

Direct CSV input is also accepted and defaults to strict validation. Normalized columns: prices `hcpcs,payment_limit`; mappings `ndc,hcpcs,units_per_package`. ZIP ingestion quarantines invalid records visibly; it never substitutes a guessed price or NDC. Repeated identical imports are idempotent. Overlapping releases cause ambiguous lookups to fail; selecting a superseding release remains future work.

Live verification against October 2026 CMS downloads loaded **917 prices and 7,402 crosswalk rows**. One N/A payment limit (A9606) and one 12-digit NDC (J7331) were retained as rejected records. These exceptions are not usable numeric rates/mappings.

CMS file presence does not establish coverage. Payment limits are already published benchmark amounts: do not multiply them again by 1.06. The backend does not infer payer contracts, sequestration, coinsurance collection, or clinical suitability.

## Modules and accounting boundaries

- `drugtreasury/core.py`: decimal validation, NDC normalization, SQLite imports, append-only journal, invoice/835 ingestion, margin calculations.
- `drugtreasury/cms.py`: official ZIP member selection and import reports.
- `drugtreasury/__main__.py`: demo and import commands.
- `fixtures/`: synthetic invoice, price, mapping and 835 transaction.
- `tests/`: meaningful checks for arithmetic, cash vs receivable, waste, idempotency, conflicts, persistence, atomic rollback, immutable records, malformed data and source dates.

Money uses Decimal with half-up cent rounding at calculation boundaries. Fractional package allocation uses HCPCS billing units per purchased package, including consumed but unbilled waste. Package acquisition UOM must match the crosswalk's package UOM; invoice adapters must verify this before real use. Gross drug contribution excludes administration, overhead, financing and taxes.

Invoice postings debit inventory and credit accounts payable. Remittance postings debit payer cash, patient receivable and adjustment accounts and credit billed receivable. This is an import subledger: claim origination, inventory consumption/COGS, cash bank reconciliation, credit notes and journal reversal workflows are not implemented. Append-only triggers protect against application-level updates/deletes, not a database administrator.

835 parsing intentionally accepts only the documented synthetic ST/SE subset, one positive primary claim, service-level CAS, service date and REF*6R line identifiers. Full ISA/GS envelopes, production reconciliation, BPR/TRN, PLB, reversals, secondary claims and payer-specific variations are rejected. It is not a production EDI receiver. Postings are atomic across a transaction and conflicting duplicate identifiers fail.

## Repository and next integration

Target: https://github.com/HamzaHefzy/drugtreasury (private).

The connected GitHub app has write access. Local shell Git authentication is separate; if using the terminal, run `gh auth login --hostname github.com`, then `gh auth setup-git`. Never put tokens in source files.

Next backend work: production invoice/835 adapters using de-identified samples, explicit claim-to-inventory allocations, payer-contract rules, reversals and bank reconciliation, source revision selection, then a versioned API. No predictive risk score or proprietary advantage is claimed by this foundation.
