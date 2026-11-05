# Connected private clinic release — November 5, 2026

## Exact release

- Application source: `bd68b65` on PR #25, https://github.com/HamzaHefzy/drugtreasury/pull/25.
- Existing Site: `appgprj_6ae95dfab4988191b2592fdb4be9c359`; audience remains owner-private.
- URL: https://drugtreasury-marginguard.hz321.chatgpt.site.
- Site source: `e282ea907e1a728a82310ec673c72b93014fc509`.
- Saved version: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_e4ef368e09d481918e273df10435bb8c`.
- Deployment: `appgdep_6aec9bea9c088191bcc001fcf264b239`; native status succeeded at `2026-11-05T15:08:36.334231+00:00`.

The same Worker serves the public company/demo assets and retained clinic login/application. Clinic records and original files remain in Supabase with clinic membership authorization. Sites identity is a separate outer access boundary, not a database JWT. There is no automatic local/cloud synchronization.

## Changes

Individual cases, supplier quotes and observed outcomes can be entered in Imports. Manual entries serialize to CSV and use the same Python validation, canonical preview/commit and private original-file retention as uploads. Required financial values begin blank; NDC identifiers retain leading zeros. Public access and entry instructions now distinguish the hosted workspace from optional local mapping and work queues.

The versioned build adapter and dedicated CI are in `deployment/site-runtime/` and `.github/workflows/site-runtime.yml`. Forward PostgreSQL migrations were deployed separately; no SQL or PostgreSQL migration directory is included in the Site artifact.

## Verification

- Hosted TypeScript and production build passed; 33 offline tests passed and 11 live tests skipped.
- Node routing/static-byte checks and actual workerd/Miniflare asset/dynamic-route checks passed. The exact packaged archive was extracted and its actual-workerd checks passed. It contained 195 entries and no SQL, environment files, dependencies or AppleDouble metadata.
- GitHub checks for the application release passed: Python 3.11/3.14, CLI/static smoke, optional quote ML, research checks, hosted tests/types/build/engine parity and Worker runtime.
- Live browser: access page, new wordmark and hosted entry-guide link/content verified. Prior release verified hydrated login and signup-mode toggle. The new private forms are deployed but the full authenticated walkthrough has not been completed.

## Remaining acceptance gates

Owner account activation, email confirmation, password recovery, two-account HTTP tenant isolation, real private source upload/download and saved-review reload must be checked through the actual signed-in application. SQL contract tests and offline mocks do not replace those checks. Begin with fictional records; no PHI or production-readiness claim is made. No market-performance claim follows from synthetic predictive tests.

## Rollback

Previous connected runtime saved version: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_9224b97687848191b3d2e5d8b15e0779`. Previous static-only saved version: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_f04977e4db1c8191b50657f195018b8c`. Use the native deployment tool with an existing saved version; preserve project/audience. A Worker rollback changes public and clinic application code together; it does not undo Supabase migrations or delete financial evidence.
