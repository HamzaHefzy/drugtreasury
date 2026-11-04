# Entering clinic financial information

DrugTreasury currently accepts **financial treatment cases, not full patient charts**. It has no patient-directory, chart upload or EHR connection. Use a random case reference such as CASE-104; keep the patient-to-case lookup in the clinic's approved system. Names, birth dates, addresses, MRNs, member IDs and clinical notes are not requested. Removing names alone does not guarantee that a record is de-identified; dates and financial details can still be sensitive. Obtain the clinic's authorization and approved data-handling scope first.

## Where to enter it

Open the locally running clinic workspace at http://127.0.0.1:8766/ and sign in with the local account configured for that installation. This address refers to your own computer, not a public cloud portal. If it is not running, follow CLINIC_WORKSPACES.md. The public fictional demo is not a place for real clinic records. Hosted canonical intake remains a separate release gate.

## Start with one treatment

1. Create or choose the correct clinic profile.
2. Select **Enter a treatment** in the workspace navigation.
3. Under **Enter one record**, choose **Treatment financial case**.
4. Enter a random case reference, decision/service dates, drug NDC, billing/consumption/package units, available inventory and its cost, supported expected/downside collection assumptions, minimum contribution and cash limit. Each input has an explanation. No financial defaults are assumed. If a required assumption is unavailable, obtain it rather than filling it with zero or a CMS payment limit.
5. Select **Validate record**, inspect the normalized values, then **Commit validated batch**.
6. Choose **Supplier quote**, enter the same case reference and exact NDC, supplier quote reference/dates, availability and complete landed cost per package. Validate and commit. Add other comparable quotes the same way.
7. Choose **Run & save review**. The review retains its source import references. Inspect eligibility, timing, evidence and missing information; the software does not place an order.
8. In **Work queue**, choose a saved review and add its findings. Assign a clinic member and document the investigation. A resolved task needs a note and evidence reference; closure does not establish recovered cash.
9. When actual collection evidence is available, enter **Observed treatment outcome**, referencing the purchased quote. Distinguish complete collections from payments still outstanding. The CMS payment limit is a separate comparator, not actual revenue.

This is a contribution model on supplied financial assumptions, not a complete practice P&L or medical treatment recommendation. Staff, administration, overhead and other costs must be assessed separately where not included by the model.

## Import an existing export

Choose **Map a clinic CSV**, record type, UTF-8 CSV file and delimiter. Every source column must be mapped or explicitly ignored. Review suggested exact/limited alias matches; generic prices and quantities are never guessed. Choose the date convention, validate, inspect normalized rows and stage, then explicitly commit. Export .xlsx as UTF-8 CSV first. The current mapper does not extract arbitrary PDFs, screenshots or raw 835 files. Additional financial audit requests use the documented structured JSON schemas.

Remove patient identifiers before selecting a file. Choosing “ignore” in the mapper is not a privacy filter: the source file is sent to the local server for parsing before columns are selected.

Limits: 1 MiB per CSV, 5,000 data rows per batch. Cases must precede related quotes and outcomes. Duplicate identifiers, invalid dates/units and inconsistent references are blocked. No silent record overwrite occurs. Correct a rejected file and submit a new batch; replacement of already committed records needs an explicit correction workflow rather than reusing identifiers.

## For supplier-price prediction

The purchasing quote form alone does not establish the context needed for ML. Historical supplier observations additionally require supplier/site/contract IDs, exact product/package/quantity-tier/currency, landed price, issue date, timestamp when the clinic received the quote, and a source reference. Preserve all quotes, including ones not purchased. See ML_PROSPECTIVE_TRIAL.md and SUPPLIER_PROCEDURE.md. Do not substitute CMS reimbursement prices for supplier quotes.
