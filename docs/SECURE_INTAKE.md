# Financial intake privacy and guided uploads

DrugTreasury currently accepts approved financial-only records. Patient information remains outside the authorized data-handling scope. This implementation is a set of safeguards, not HIPAA certification or a deidentification method.

## Guided intake

Choosing or dropping a file does not parse it, invoke the engine or transmit it. An explicit local inspection reads CSV headers and proposes a dataset only when matching is unambiguous. The operator selects the type and confirms column mapping, date format and explicit constants. Shared Python validates the mapped records locally. A separate approval allows staging and original-file retention; committing remains an explicit database operation.

Supported input is UTF-8 CSV/JSON up to1MiB. PDFs, Excel workbooks, images and OCR are unsupported. Manual entry remains available. Header allowlisting rejects unsupported columns even if an operator attempts to ignore or remap them. This cannot detect identifiers hidden in otherwise allowed values, and opaque references are not automatically deidentified.

## Retention and logging controls

Migration0005 uses generic newly stored import filenames, omits rejected canonical source content/payload and supplies neutral diagnostics. It does not remove historical records. Source uploads use anonymous Blob content with a digest instead of local filename metadata. A conflicting retry downloads the existing private object and compares its SHA256; mismatch or access failure leaves the source unresolved without overwrite. Browser comparison is not trusted server ingestion verification.

Application-owned exception capture and optional preview forwarding withhold raw messages, stacks, contexts, filenames and URLs. Provider-injected telemetry and infrastructure logs remain separate deployment controls requiring assessment. Operational monitoring must use approved structured error codes and correlation references without raw clinical/financial payloads.

## HIPAA readiness gates

HHS requires a risk analysis covering all ePHI created, received, maintained or transmitted, and relevant business-associate agreements for cloud services. Supabase explicitly requires a signed BAA and its HIPAA add-on before PHI. No such agreement or add-on was established by these code changes. Sites hosting/telemetry contractual suitability is unconfirmed.

Before PHI: establish the approved data flow and all vendors, agreements, access/MFA policy, minimum-necessary use, trusted ingestion, log/retention rules, backup and recovery evidence, incident response, workforce responsibilities and live multi-user authorization tests. Keep patient information out until an accountable owner verifies those controls. Names removed from a spreadsheet do not by themselves establish deidentification.

Sources checked November6,2026:
- [HHS cloud computing](https://www.hhs.gov/hipaa/for-professionals/special-topics/health-information-technology/cloud-computing/index.html)
- [HHS risk analysis](https://www.hhs.gov/hipaa/for-professionals/security/guidance/guidance-risk-analysis/index.html)
- [Supabase HIPAA projects](https://supabase.com/docs/guides/platform/hipaa-projects)
