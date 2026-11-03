# Release readiness

This is a review checklist, not a certification or an assertion that unchecked capabilities exist. The package version in `pyproject.toml` identifies the code release. Publishing a GitHub release or deploying the fictional demo does not make the system ready for clinic production.

## Current scope

The repository includes deterministic Python financial calculations, a local pilot API and ledger, synthetic fixtures, public reference-data research and a browser demonstration using the shared Python engine. Existing CI targets Python 3.11 and 3.14. Exact passing checks and screenshots belong to the release commit and must be recorded rather than inferred from this document.

Modeled quote differences, caller-entered evidence and posted credits do not establish realized cash savings. Public CMS benchmarks do not establish an individual clinic's collectible reimbursement. Synthetic workflows do not demonstrate customer value, retention or willingness to pay.

## Before a pilot/demo release

- [ ] Review focused PRs and the combined release diff; record the version and exact commit.
- [ ] Confirm CI passes for the release commit; record meaningful regression and command-line smoke results.
- [ ] Build and inspect the browser demo, including edited inputs, blocked invalid batches, evidence downloads, keyboard use and narrow-screen layout.
- [ ] Verify shipped fixtures, screenshots, downloads and generated assets contain synthetic or documented public data only.
- [ ] Review evidence labels, source/date provenance, duplicate handling and atomic failure for changed workflows.
- [ ] Document compatibility changes, known limitations and rollback steps for the actual release target.
- [ ] Record unresolved issues and state whether the release is a local pilot, fictional demonstration or another explicitly approved scope.

## Clinic production work remains

The following work is not established as complete by this repository or its tests:

| Area | Evidence required before a production claim |
| --- | --- |
| Real clinic integrations | Approved source contracts and adapters, representative authorized samples, reconciliation and operational acceptance; the current synthetic 835 subset is not a production EDI receiver. |
| Identity and authorization | Production authentication, role and tenant isolation, access review, session/token lifecycle and adversarial checks; local API authentication alone is insufficient. |
| Secure hosting and data handling | Reviewed deployment configuration, transport/storage protections, secrets management, data-flow review, retention/deletion and an approved clinic-controlled process. |
| Monitoring and operations | Actionable monitoring, incident ownership, logs that exclude sensitive content, dependency/update process and tested response procedures. |
| Backup and recovery | Defined recovery objectives, protected backups and demonstrated restoration for the actual deployed data store. |
| Deployment and rollback | Reproducible environment-specific deployment, migrations, rollback/recovery rehearsal and clear release ownership. |
| Financial and evidence validation | Prospective clinic evidence for comparable purchases, eligibility, final rebates, credits, staff burden and collections; incomplete and negative results retained. |

Assign owners and retain review evidence in the appropriate approved system. Do not attach private clinic evidence to GitHub issues or PRs. Contractual, privacy and security obligations must be assessed for the actual deployment; no HIPAA, SOC 2 or other certification claim is made here.
