# Automation and server decision

Decision proposal, November6,2026. The existing website runs through a Sites Cloudflare Worker; Supabase provides Auth, PostgreSQL and private Storage. Browser Python supports interactive calculations. No dedicated AWS backend, automatic document receiver or production background worker is deployed.

## Recommended next server layer

Run the shared Python engine in AWS ECS on Fargate, separating authenticated API requests from background jobs. Use SQS for durable work delivery and EventBridge for schedules. Keep Supabase only within an approved BAA/HIPAA project configuration if PHI is ever authorized. Move authenticated clinic pages to an approved hosting boundary before PHI if Sites cannot establish appropriate agreements and logging controls. Marketing pages can remain separate and contain no private clinic data.

AWS lists ECS, Fargate, SQS and EventBridge among HIPAA-eligible services, subject to its BAA and shared responsibility. Eligibility does not establish application compliance. Use an approved US region, least-privilege task roles, TLS, encrypted storage/queues, managed secrets, private networking where appropriate, monitored access and documented recovery. No account purchase, cloud contract or infrastructure provisioning was performed.

## First automation flows

| Trigger | Proposed job | Human boundary |
| --- | --- | --- |
| Operator approves source upload | Download retained bytes, hash them, parse through Python, compare canonical linkage, retain validation result | Explicit commit after source review |
| Canonical evidence commits | Save a deterministic financial review with input/source hashes and engine version | Staff confirms findings and follow-up |
| Public CMS publication check | Retain new official source vintages and report changes | Effective dates/source selection must not silently change clinic assumptions |
| New comparable supplier observations | Freeze prospective predictions under a fixed protocol and later score outcomes | No automatic purchasing or clinical decisions |
| Action becomes overdue | Internal queue indicator and a notification proposal | No outreach enabled without approved recipients/channel |

## Reliability contract

Use a PostgreSQL transactional outbox when recording the business event and job request. Deliver opaque job identifiers to SQS, not raw financial or patient content. Treat identifiers as private when linkable. Delivery is at least once; make effects idempotent using clinic, job kind, input hash and engine version. A retry cannot duplicate a saved review, action or benefit.

Workers claim a bounded lease and fencing token. Completion checks that token before atomically saving output and final status, preventing expired workers overwriting later work. Retry transient failures with bounded exponential backoff and jitter; quarantine permanent validation failures and use a dead-letter queue after the configured attempt limit. Keep failed jobs visible. Never replace failures with successful-looking sample results.

Job states: queued, running, retry_wait, failed, succeeded, cancelled. Track received/start/finish times, attempts, engine version and non-sensitive error codes. Cancellation stops work where safe; it does not erase evidence already committed. Monitor queue age, failed jobs, source/review mismatch and restore health without logging payloads.

## Bedrock decision

Bedrock is optional generative AI, not required for the financial engine, tabular quote models or scheduling automation. First consider deterministic parsers and structured exports. A later extraction assistant must beat those baselines on approved representative documents and expose field-level confidence/source evidence for review. It must not set contract terms or financial amounts without verification.

Before any Bedrock use: confirm the exact model/region eligibility and terms, sign applicable agreements, grant only necessary model invocation permissions, set cost limits, validate outputs and configure retention/logging. AWS documents per-region retention modes; model defaults can retain prompts for safety review, and store=false alone does not guarantee zero retention. If zero retention is required, enforce the documented none policy and fail closed for incompatible models. No Bedrock integration is enabled now.

## Deployment prerequisites

An accountable owner must establish the AWS account, approved budget, region and BAA, domain/DNS ownership, Supabase project/add-on agreement, identity/MFA policy and operational responsibilities. Engineering can then implement infrastructure-as-code and deploy a synthetic staging environment, test replay/retry/isolation/recovery and obtain clinic acceptance before production dependence. Do not start by adding an LLM or exposing the loopback Python service to the internet.

Sources checked November6,2026:
- [AWS HIPAA eligibility](https://aws.amazon.com/compliance/hipaa-eligible-services-reference/)
- [ECS security and compliance](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/security-compliance.html)
- [Supabase HIPAA projects](https://supabase.com/docs/guides/platform/hipaa-projects)
- [Bedrock data protection](https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html)
- [Bedrock retention modes](https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html)
- [HHS cloud guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/health-information-technology/cloud-computing/index.html)
