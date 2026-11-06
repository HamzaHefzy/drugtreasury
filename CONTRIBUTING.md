# Contributing

DrugTreasury is under active development with fictional browser examples and a local backend. A passing test suite does not establish production readiness or clinical, financial or market validation.

## Branches and pull requests

Create a focused branch from the current default branch, using a descriptive name such as `fix/quote-date-validation` or `docs/evidence-protocol`. Submit a pull request for review before merging. Keep unrelated backend, browser and repository-maintenance changes in separate PRs where practical. These are contribution expectations; repository branch protection and required approvals must be configured separately by the owner.

Describe the problem, resulting behavior and evidence in the PR template. Identify breaking request/schema changes, migrations, changed financial assumptions and browser/backend parity implications. Do not commit generated builds, private exports, credentials or local ledgers. Inspect the full diff and untracked files before submitting.

## Validation

Use Python 3.11 or later. From the repository root:

```sh
python3 -m unittest discover -s tests -v
```

Run focused tests during development and the full suite before requesting review. Existing GitHub Actions additionally runs command-line and demo smoke checks on Python 3.11 and 3.14; inspect its result for the PR's current commit. Report actual commands and results, including failures or checks not run. Do not substitute a previous PR's test count for current evidence.

For financial changes, add meaningful regression coverage for the changed behavior: exact arithmetic, dates, incomplete evidence, duplicates and atomic failure as applicable. For browser changes, build the demo with the existing `build-demo` command, exercise the affected flow, check console errors and verify narrow-screen and keyboard behavior. Browser screens should call the shared Python engine rather than duplicate financial calculations in JavaScript. Screenshots must contain fictional data only.

## Data and claims

Use synthetic fixtures or documented public reference data. Never place patient information, clinic exports, invoices, remittances, tokens or confidential contract terms in issues, PRs, screenshots, logs or committed fixtures. Removing names alone does not establish de-identification. The ignored private-data directory is not an authorization or security control for handling real clinic data; arrange an approved clinic-controlled process first.

Keep modeled opportunities, entered evidence, posted credits, collections and verified cash distinct. Preserve source references, date context, row lineage and hashes where the feature supports them. Do not describe synthetic demonstrations, public benchmark research or entered assertions as observed customer savings or independent verification. Follow [release readiness](docs/RELEASE_READINESS.md) before changing deployment or readiness claims.

Report vulnerabilities using [SECURITY.md](SECURITY.md), rather than a normal bug issue.
