# Clinic action queue and engineering hardening release

Published November6,2026,05:00:27UTC. Existing owner-private access was preserved; this is not an anonymous public launch.

## Sources and release identity

- Application source: `a3f0b36` (merged PR39); incorporated PRs33–39 cover financial receipts, local import concurrency, retained sources, clinic navigation, account cache boundaries, repository handoff and the hosted action queue.
- Sites source: `d0e6354784b5d9c415d4a79b0c83cac2df7c80be`.
- Version: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_70279762a3f48191bad95042a1498acd`.
- Deployment: `appgdep_6aed5ee1b4248191a43298d9a7979aca`; native result **succeeded**.
- URL: https://drugtreasury-marginguard.hz321.chatgpt.site/
- Previous static/app artifact for Worker rollback: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_c90f39bd95508191beb8052895586c27`.

The reviewed hosted build, regenerated public Python examples and complete Nitro graph were copied into the opened Sites checkout. The source helper committed/pushed and packaged that exact state; the returned unchanged archive was published privately. No database SQL, environment file, service credential or private ledger was included. `retained/application-release.json` identifies the application source and included changes. The separate dependency-tooling PR40 does not change this deployed application bundle.

## Live database changes

The existing live ledger matched migrations0000–0002 before writes. Each new migration was applied in a transaction with an advisory lock and an expected-history guard, then recorded with its exact SHA256. No prior migration or clinic evidence was rewritten.

| Migration | Timestamp in ledger | SHA256 |
| --- | --- | --- |
| 0003_retained_import_sources | 1793833028609 | `99c3ef56060969a867601bb59c64dc8f9f13ec3b30edd25b95d542d398927e20` |
| 0004_clinic_follow_up_tasks | 1793833028610 | `7ad85463706ce1084f4c2e50fc09cb50867209969863b2ede8ee26b4ea5791ab` |

Read-only post-application metadata checks passed: both task tables enforce RLS; authenticated users lack direct task INSERT/history UPDATE; anonymous task creation is denied; authenticated update RPC access exists; both retained-source triggers and all four restrictive source policies exist. These are schema/privilege checks, not live authenticated HTTP acceptance.

## Verification

- Python combined suite:405run,401passed,4optionalMLskips.
- Optional-dependency quote/ML discovery suite:42passed. An earlier module-style invocation failed because an existing test helper expects discovery's test-directory import path; rerunning through the supported discovery path passed. No model-performance claim follows.
- Hosted offline suite:43passed,11credentialed integration tests skipped. TypeScript and hosted production build passed.
- Full five-migration disposable PostgreSQL17 contract passed; independent adversarial task/source checks passed. These use synthetic Storage catalog fixtures, not real object bytes.
- Shared Python engine kit parity, adapter routing/static-byte checks and actual workerd/Miniflare checks passed.
- Browser: homepage→clinic entry→hydrated sign-in checked locally. Published homepage reloaded with updated branding/navigation; published `/app/actions` redirected an unauthenticated browser to hydrated sign-in with its return path. No user password was entered and no authenticated action mutation was tested live.
- Registry audit: production dependencies and retained Worker tooling reported zero vulnerabilities at check time. A separate development-tooling fix reduces all hosted development findings11→4moderate; remaining findings are Drizzle's legacy loader/esbuild chain. This is not a guarantee that unreported vulnerabilities do not exist.

## Recovery and remaining gates

Worker rollback restores the previous combined public/app artifact; it does not roll back database state. Both migrations are additive and should remain applied. Preserve task/import history and use a separately reviewed forward correction if needed. Do not drop tables or reverse evidence to roll back a visual release. No live backup/restore rehearsal was performed in this release.

Before private clinic dependence: authenticated multi-user HTTP/browser tests, confirmation/recovery, real private-object upload/download, monitoring/recovery and approved contractual/data controls remain. Trusted ingestion must verify source bytes and canonical linkage; Storage catalog presence does not establish authenticity. Action closure remains an entered workflow assertion, not verified financial recovery. Supplier models still require prospective actual quote outcomes.

See [engineering review](../audits/2026-11-05-engineering.md), [action guide](../HOSTED_ACTION_QUEUE.md), [company next steps](../COMPANY_EXECUTION.md) and [hosted release checklist](../HOSTED_RELEASE_CHECKLIST.md).
