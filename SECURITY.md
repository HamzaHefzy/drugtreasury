# Security reporting and current scope

DrugTreasury is a pilot implementation. The browser demonstration uses fictional data; the backend is a local pilot service. This repository does not establish HIPAA compliance, SOC 2 certification, production identity controls or approval to process patient information. See [release readiness](docs/RELEASE_READINESS.md) for known deployment gaps.

## Report a vulnerability privately

If GitHub displays **Security → Report a vulnerability** for this repository, use that private reporting option. Its availability depends on repository settings; this document does not assert that it is enabled. Otherwise, contact the repository owner through an existing private channel and request a secure reporting method. No dedicated security mailbox, response-time commitment or formal vulnerability program is currently published here.

Do not post exploit details, secrets, patient information or clinic documents in a normal issue, pull request or public discussion. If no private channel is available, wait for the owner to establish one; do not include sensitive details in a public request for contact.

A useful private report includes the affected commit/version, affected component, impact, minimal reproduction with synthetic data, and any safe mitigation. Never send real patient records or live credentials to demonstrate an issue. If credentials were exposed, revoke or rotate them through the issuing service promptly; deleting a comment or commit alone does not revoke access.

## Maintenance scope

No supported-version or security-patch SLA has been declared. Maintainers should assess reports against the affected revision and document fixes through reviewed changes with synthetic regression cases. Do not infer a security guarantee from repository visibility, authentication in the local API, a passing CI run or an ignored data directory.
