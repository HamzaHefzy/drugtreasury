# DrugTreasury hosted practice application

This directory is the hosted React/TanStack/Supabase application inside the canonical DrugTreasury monorepo. It was manually exported from the Lovable project at source revision `608fe…`; that abbreviated provenance identifies the supplied export, not a deployed release. Preserve the full original revision in the release record when available. Do not assume this monorepo automatically synchronizes with Lovable. Read `AGENTS.md` before working with any Lovable-connected branch; do not rewrite published history.

Start with the [financial data-entry workflow](../docs/CLINIC_DATA_ENTRY.md) or run the [fictional browser demo](../DEMO.md#browser-demo) to see the financial engine without a cloud account. Live application behavior depends on the deployed Worker revision, applied database migrations and authenticated checks. The [release checklist](../docs/HOSTED_RELEASE_CHECKLIST.md) tracks the requirements for real clinic uploads.

## Development

Use Node.js 22 and the committed npm lockfile. From this directory:

```sh
npm ci
cp .env.example .env
npm exec tsc -- --noEmit
npm test
npm run build
npm run dev
```

Set `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` in the ignored private `.env` for an approved development project. Never put service-role credentials in browser variables or `VITE_` names. Server-only code can use `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SERVICE_ROLE_KEY` as appropriate; provide secrets privately in the trusted runtime. Neither a publishable key nor a route guard replaces database authorization.

All financial arithmetic stays in root Python. TypeScript formats returned decimal strings and orchestrates the worker. Read `INTEGRATION.md`; it documents the original synthetic integration kit, whose earlier absence of auth/database provisioning does not describe the later workspace implementation. Keep the engine kit byte-identical to the canonical root export. From the repository root, run:

```sh
python3 scripts/check_engine_kit.py
```

To update it, generate `python3 -m drugtreasury build-demo /tmp/drugtreasury-engine-kit`, review the output, and copy `engine.json`, `engine-manifest.json` and `engine-worker.js` together into `public/`. Review `bootstrap.json` alongside any changed example inputs/results. Do not implement a replacement financial calculator in JavaScript.

## Independent checks and live database verification

GitHub checks run TypeScript, offline tests, the production build and Python engine-kit parity as independent jobs. They receive no privileged cloud secrets. Passing offline checks does not establish live authentication, tenant isolation or an applied migration.

The live suite `src/test/workspace-isolation.integration.test.ts` skips when its three credentials are absent. A skip is **not a pass for live database readiness**. Run it manually only against an approved disposable project: it creates and deletes test accounts and clinic records. Supply `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` and `SUPABASE_SERVICE_ROLE_KEY` through an approved private shell environment, then run:

```sh
npm test -- src/test/workspace-isolation.integration.test.ts
```

Record the target, source commit, actual executed test count and outcome privately. Missing credentials mean live verification remains pending; do not label required cloud release checks green based on offline skips.

## Migrations and release

`drizzle/migrations/` retains the exported SQL history. Compare it with the actual cloud migration history before applying changes; configuration files and generated types do not prove deployment. Existing applied migrations are immutable. Correct them with new ordered forward migrations, preserving evidence and testing upgrade/recovery paths rather than editing the original SQL or resetting shared data.

Forward SQL migrations 0001/0002 passed the hosted SQL/role checks in the [canonical deployment record](../docs/deployments/2026-11-04-hosted-canonical.md). The deployed app still requires the authenticated checks in the [release checklist](../docs/HOSTED_RELEASE_CHECKLIST.md). Record the deployed commit, migration versions, executed checks and recovery plan.

The Worker serves the marketing assets and hosted app routes together. Check both route families for a Worker release. Applying a cloud migration is a separate operation. [System boundaries](../docs/SYSTEM_BOUNDARIES.md) · [Release readiness](../docs/RELEASE_READINESS.md)
