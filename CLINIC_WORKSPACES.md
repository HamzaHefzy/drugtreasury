# Clinic workspaces

This release adds a **persistent local financial intake application**, separate from the hosted fictional demo. Records stay in the configured SQLite database on the machine running the service. The public Sites deployment does not accept or store clinic files.

## Start a controlled pilot

From the repository, create an individual account. The password is requested privately and is not placed in command history:

```sh
python3 -m drugtreasury --db data/private/clinics.sqlite3 clinic-user operator@example.com
python3 -m drugtreasury --db data/private/clinics.sqlite3 clinic-serve --port 8766
```

Create the `data/private` directory first if it does not exist. Open http://127.0.0.1:8766. Use your account to create a clinic profile, then upload files. Additional accounts created by the command receive no access to existing clinics automatically. Each new clinic belongs to its creating account. The membership checks run on the server, not merely in the clinic selector.

## Intake workflow

1. Create a named clinic, specialty and USD currency profile.
2. Download CSV headers for cases, quotes or outcomes. Use the canonical schema from `drugtreasury/intake.py`. Use opaque local references rather than patient names or record numbers.
3. Upload up to 1 MiB of UTF-8 CSV or a structured invoice, underpayment or rebate JSON request. JSON uses the existing documented MVP request schemas; this is not an arbitrary EHR, PDF or 835 ingestion adapter.
4. Inspect normalized records and row diagnostics. A batch containing any invalid row is blocked in full. Nothing enters the committed record set until you choose Commit.
5. Commit cases before quotes; commit the observed quotes before outcomes. The server verifies clinic-local joins, matching NDCs and service/outcome dates. Repeated quote names are scoped to their cases. Identical uploads and repeated commits are idempotent. Duplicate existing record IDs reject the entire batch without overwriting.
6. Run and save a financial review. The saved snapshot contains case decisions, separately reported audit results, outcome comparisons and source import IDs. Incomplete outcomes and unquoted cases are listed as pending, not scored as completed observations. Download the review JSON.
7. Sign out. Profiles, imports and reviews survive application restart.

## Persistence and access

- Passwords use salted scrypt. Session tokens are random, stored hashed and expire after eight hours. Logout revokes the stored session. Login attempts are limited locally.
- Session cookies are HttpOnly and SameSite Strict. Mutations require a session-bound CSRF token. Host and Origin checks restrict access to the local service origin. There is no CORS wildcard or public bind.
- Every clinic read, upload, commit and review checks membership. Source hashes, original text, validated rows and event metadata remain in the database; passwords and source contents are not request-logged.
- Financial model results remain caller-entered, unverified evidence. Saving a document does not authenticate its issuer, demonstrate savings or establish model market performance.
- Committed records cannot currently be edited or deleted through this application. Corrected versions with existing IDs require a future reviewed amendment workflow; do not rename a case simply to evade a conflict. The database records import and review events, but this event log is not tamper-proof against the local machine administrator.

## Deployment boundary

This is a loopback-only controlled pilot, not a production multi-tenant clinical hosting service. Do not port-forward or expose this HTTP server. Patient identifiers/PHI are outside the current ingestion schemas and intended data scope; schema checks cannot detect all sensitive values pasted into permitted free-text fields.

Production launch still requires managed TLS hosting, encrypted storage and backups with tested restores, account recovery and MFA/SSO, role-based clinic administration and invitations, retention/amendment controls, operational monitoring, and appropriate contractual/security review for the data being handled. These are explicit unfinished launch requirements. The code does not claim HIPAA certification, clinical decision support or an EHR integration.

## Tests

`python3 -m unittest discover -s tests -q` covers the existing engines plus clinic-level isolation, HTTP access/CSRF/origin checks, session revocation/expiry, atomic rollback, duplicate quote scope, persistence and full synthetic CSV-to-review flow. Browser QA separately exercises sign-in, profile creation, file preview, commit and saved review.

## Evidence coverage and recovery rehearsal

The clinic overview now shows evidence gates for purchase review, completed outcomes, invoice review, contract payments and rebates. Gates are recomputed from committed payloads, not upload counts. “Available for review” does not mean a profitable order, a supported recovery or operational production readiness; blocked units remain visible.

Create a consistent snapshot with the running service using SQLite's backup API:

```sh
python3 -m drugtreasury --db data/private/clinics.sqlite3 clinic-backup data/private/clinics-backup.sqlite3
```

The output includes a SHA-256 and integrity/foreign-key checks. Retain that SHA-256 separately in your approved recovery record. The destination must not already exist. To rehearse restoration to a **new** path:

```sh
python3 -m drugtreasury --db data/private/recovery-test.sqlite3 clinic-restore data/private/clinics-backup.sqlite3 --sha256 YOUR_RECORDED_SHA256
```

Restore rejects a mismatched hash, checks the database and revokes all copied sessions. Existing users must sign in again. Backups are created with owner-only file permissions, but are not encrypted or offsite. They contain sensitive records and password hashes. A managed encryption/retention/offsite policy and an actual deployment restore drill remain required. Never commit backups or include them in the hosted Site archive.
