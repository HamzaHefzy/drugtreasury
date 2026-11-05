# Entering clinic financial information

DrugTreasury accepts **financial treatment cases, not full patient charts**. There is no patient directory, chart upload or EHR connection. Use a random financial case reference such as CASE-104; keep the patient-to-case lookup in the clinic's approved system. Do not enter patient names, birth dates, addresses, medical record numbers, insurance member IDs or clinical notes. Dates, references and financial details can still be sensitive; removing names alone does not establish de-identification.

## Start in the hosted workspace

Open [DrugTreasury sign-in](https://drugtreasury-marginguard.hz321.chatgpt.site/login). The hosted sign-in page is live, and hosted manual-entry, upload and saved-review workflows are implemented. **Account activation and a full authenticated walkthrough on the live deployment remain pending.** A live page or deployed interface does not establish that every account, storage, import or review flow has passed live acceptance checks.

Start with fictional records while those checks are completed. Do not use the fictional demo for clinic records. Real clinic use requires authorization and an approved data-handling process for the actual deployment; this guide makes no PHI-handling or production-readiness claim. A hosted account and a local installation account are separate.

## Hosted: enter one treatment financial case

1. Sign in after your account is activated. Create or select the correct clinic profile.
2. Open **Imports**. Under **Enter one financial record**, choose **Treatment financial case** in **Record to enter**. The file-upload form is a separate option; no file selection is required for manual entry.
3. Fill every required field. Values start blank; no financial defaults are assumed:
   - **Case reference:** an opaque financial reference, not a patient identifier.
   - **Decision date** and **Service date:** the purchasing decision date and scheduled administration date.
   - **Drug NDC:** exactly 11 digits, including any leading zeros.
   - **Billable units**, **Consumed units** and **Units per package:** explicit compatible unit conventions. Billing units are not automatically vials.
   - **Inventory available** and **Inventory cost per unit:** confirmed stock and documented acquisition cost. Enter zero only when supported.
   - **Expected collectible per billable unit** and **Downside collectible per billable unit:** supported net-collection assumptions. Do not substitute billed charges or a CMS payment limit for expected collections.
   - **Minimum case contribution** and **Purchase cash limit:** the clinic's explicit financial thresholds.
4. Select **Validate and stage record**. The entry becomes a CSV source, follows the shared Python validation and canonical staging workflow, and is retained separately in private clinic storage. Staging does not commit clinic records.
5. Inspect the import review, normalized values and diagnostics, then select **Commit all rows**. Resolve errors before continuing. A failed original-file upload leaves the canonical import staged with retry instructions; do not assume the source was retained or the records committed.
6. Return to **Imports → Enter one financial record**, choose **Supplier quote**, and enter the same case reference, a quote reference, supplier, exact NDC, quoted/valid-through/available dates, available packages and full landed cost per package. Validate, review and commit. Repeat for other comparable quotes. Cases must be committed before their related quotes.
7. Open **Financial reviews** and select **Run and save financial review**. The shared Python engine reviews the clinic's committed canonical records. Inspect purchase eligibility, quote timing, pending evidence and any invoice, contract-payment or rebate reports. Saved reviews retain source-import references and engine/input evidence; reload a saved review from the history to inspect that snapshot. Run a new review after committing additional evidence.
8. When actual collection evidence is available, choose **Observed treatment outcome** in the manual-entry form. Enter the case and purchased-quote references, outcome date, actual consumed drug cost, actual collected revenue and documented CMS comparator. Explicitly choose whether collections are complete. Commit the referenced case and quote first, then validate, review and commit the outcome before running another financial review.

The model reports financial findings from entered assumptions and evidence. It does not place an order, determine clinical treatment, verify a supplier document or establish recovered cash. Case contribution is not a complete practice profit-and-loss statement; assess staff, administration, overhead and other excluded costs separately.

## Hosted: upload an existing canonical file

In **Imports**, choose **Source type**, select a prepared file and use **Check and stage file**. Review the staged import and select **Commit all rows** before running a financial review.

Cases, supplier quotes and collection outcomes use UTF-8 CSV with the exact canonical headers and column order shown in the format examples. Standard quoted CSV fields are supported. Invoice evidence, contract-payment evidence and rebate evidence use one structured JSON request object in the documented schemas, with monetary amounts as decimal strings. JSON audit evidence is not an arbitrary invoice/PDF, screenshot, spreadsheet or raw 835 upload.

The upload limit is 1 MiB; canonical CSV batches support up to 5,000 rows. Export Excel as UTF-8 CSV and prepare its canonical columns before upload. Remove identifiers before selecting a file: the hosted workflow retains the original source separately in private clinic storage. Ignoring a column elsewhere is not a privacy filter. Duplicate canonical batches preserve any existing original rather than replacing it.

Invalid dates, units, identifiers and inconsistent case/quote/outcome references are blocked. Commits are all-or-nothing, and existing record identifiers are not silently overwritten. Correct a rejected batch and submit it again as instructed; amendment of already committed records needs an explicit correction workflow, not renamed identifiers to evade conflicts.

**Hosted column mapping and task assignment are not available in this workflow.** The hosted review history is separate from the local work queue described below.

## Optional local installation: mapping and work queue

The separately installed local clinic workspace runs at http://127.0.0.1:8766/ and uses its own local account and SQLite database. This address means your own computer; it is not the hosted portal. See `CLINIC_WORKSPACES.md` for installation/startup and local access boundaries. Local records and hosted records do not synchronize automatically.

In the local workspace, **Enter a treatment → Enter one record** supports cases, quotes and observed outcomes. Its buttons are **Validate record** and **Commit validated batch**. The local **Map a clinic CSV** option lets you explicitly map or ignore every source column, choose a delimiter/date convention, inspect the normalized preview, then stage and commit. Source files reach the local server before columns are selected, so remove identifiers before selecting a file. No units or monetary assumptions are guessed.

The local **Work queue** can derive follow-up tasks from a saved review, assign an existing clinic member and retain investigation notes and evidence references. Resolution requires a note and evidence reference; closing a task does not prove recovered cash. These mapping and queue features are local capabilities, not controls on the hosted Imports or Financial reviews pages.

## Supplier-price research

The purchasing quote form alone does not provide all context needed for supplier-price research. Historical observations additionally require supplier/site/contract IDs, exact product/package/quantity-tier/currency, landed price, issue date, when the clinic received the quote, and a source reference. Preserve quotes that were not purchased as well. See `ML_PROSPECTIVE_TRIAL.md` and `SUPPLIER_PROCEDURE.md`. CMS reimbursement benchmarks are not supplier quotes.
