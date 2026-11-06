# Latest release

The [November6 action queue and engineering hardening release](deployments/2026-11-06-action-queue.md) supersedes the runtime identity below. Historical releases are retained for provenance and rollback.

# Existing Sites project: connected clinic runtime

## Current release — November 5, 2026

**Latest follow-up:** guided financial intake and corrected public instructions were deployed successfully in [the connected clinic release](deployments/2026-11-05-connected-clinic.md). The first runtime activation below remains its historical baseline.

The retained Worker application is now deployed on the existing owner-private Site at https://drugtreasury-marginguard.hz321.chatgpt.site. Project identity and audience were preserved. Public homepage assets and the hydrated clinic login/signup form were checked in the live browser. This proves native asset provisioning and application routing; it does not prove completed account confirmation, recovery, authenticated imports or private downloads. Those checks await owner account activation. Start with fictional financial records; this is not approval to enter patient identifiers.

- Application source: `ff8eed6` (subsequent source improvements require a new publication).
- Site source: `12937a47619f2bb24cd34f33eca31ea0565fbb21`.
- Deployment: `appgdep_6aec98b092688191951b4d665d5d067c`, succeeded November 5 at 14:54:49 UTC.
- Saved version: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_9224b97687848191b3d2e5d8b15e0779`.
- Previous static rollback version: `appgprj_6ae95dfab4988191b2592fdb4be9c359~appgver_f04977e4db1c8191b50657f195018b8c`.

The reproducible source adapter now lives in `deployment/site-runtime/`; follow its README and the runtime CI workflow. Clinic authentication, PostgreSQL and private files remain in the existing Supabase project. No PostgreSQL migrations are packaged into Sites. Root public pages are regenerated with `build-demo`, never copied from the deployed Worker artifact. Generated snapshots are ignored in the application repository.

## Historical prototype assessment

The remaining sections preserve the November 4 local investigation and its evidence. References below to “not deployed,” the original static manifest, pending native asset validation, and ignored prototype paths describe that earlier state, not the current release above.

## Decision

An existing Cloudflare-targeted TanStack Start/Nitro build is technically suitable for a Worker adapter. Using the existing Sites project's supported source/build/archive publication path can avoid **calling Lovable's build or publication service**. This does not establish free hosting, eliminate Supabase service requirements, or guarantee that the Sites control plane accepts every Nitro-generated Wrangler option.

Retain the existing Site repository, project identity, audience and public homepage/demo. Prepare the Sites framework starter separately and port the retained TanStack application/build adapter into it; preserve the starter's `sites()` build integration. Do not replace the existing public Site with the tiny Worker ESM example or merely upload `.output/public` as another static Site.

Two integration checks remain before claiming a ready deployment:

1. The retained-template build must produce Sites' supported Worker artifact **and prove that the published asset binding and routing work**. A correctly exported Nitro handler alone is insufficient.
2. Preserve the confirmed owner-private Sites outer access guard **and** the already-authorized Supabase application login from the retained export. This retains an existing application provider; it does not introduce a new one. Verify that both layers work on the retained Site origin. Sites visitor identity is not automatically a Supabase user/JWT; do not invent an identity bridge or replace clinic authorization with Sites headers.

## Source evidence

| Evidence inspected | Finding |
| --- | --- |
| `work/site/.openai/hosting.json` | Existing `project_id` is `appgprj_6ae95dfab4988191b2592fdb4be9c359`; current source is static with `static.directory="dist"`. Preserve this identity; the owner confirms the Site remains owner-private. The manifest alone does not establish audience. |
| `work/site/dist/` | Existing public homepage, `demo.html`, calculators, guides, CSS/JS/fonts and browser Python engine assets. These must survive the migration. |
| `hosted/vite.config.ts` | Existing `@lovable.dev/vite-tanstack-config` invokes TanStack/Nitro build integration; the server entry is `src/server.ts`. It is a local build dependency, not proof that Lovable publishing credits are required to execute the installed build tool. |
| `hosted/.output/server/wrangler.json` | Cloudflare module build, compatibility date `2026-11-01`, explicit `nodejs_compat`, `no_bundle=true`, ESM rules for JS/MJS, `main="index.mjs"`, asset binding `ASSETS` with directory `../public`. |
| `hosted/.output/server/index.mjs` | Real default Cloudflare module handler with `fetch(request,env,ctx)`; Nitro delegates known public assets to `env.ASSETS.fetch`. Handler also exports scheduled/email/queue/tail/trace methods; the app currently needs HTTP. |
| Compiled module audit | Importing the entry with Node verified `default.fetch` is a function. A TypeScript AST walk of all 85 `.mjs` modules found zero missing relative imports. Only external module specifiers were `node:async_hooks`, `node:buffer`, `node:process`, `node:stream`. Server tree: 86 files, 3,269,315 bytes at audit time. These are module checks, not a workerd execution or deployment test. |
| `hosted/src/routes/_authenticated/route.tsx` | `ssr:false`; client hydration calls Supabase `getUser()` and redirects anonymous users to `/login`. Thus `/app` currently uses a Worker-served shell plus browser authentication and database RLS; it does **not** SSR private clinic records into HTML. |
| `hosted/src/routes/login.tsx`, generated route tree | `/login` supports sign-in/signup/forgot-password modes; `/reset-password` exists. No separate `/signup` route exists in the reviewed tree. An alias alone will not select signup mode unless that mode is made URL-addressable or a dedicated route is added. |
| `hosted/src/lib/engine.tsx`, `hosted/public/engine-worker.js` | Python runs in a browser Web Worker, loading Pyodide from jsDelivr and `/engine.json`. It is not a Python process inside the server Worker. |

The existing `.output` build is an inspected snapshot. Rebuild from the exact reviewed/pushed source before publication; do not assume compiled files represent subsequent source changes.

## Supported Sites workflow and manifest

The installed Sites skill's static-to-Worker instructions require preparing the starter separately, porting existing content/assets/behavior, preserving the repository/project/audience/bindings, and removing `static` from the source manifest. Its packaging helper requires `dist/server/index.js` for Worker artifacts; source and built manifests must both omit `static`. The generic preparer accepts only regular files inside the project; no symlinked output trees.

Proposed source manifest shape, preserving any additional existing declarations:

```json
{
  "project_id": "appgprj_6ae95dfab4988191b2592fdb4be9c359",
  "d1": null,
  "r2": null
}
```

Do not add undocumented `assets`, `wrangler`, `env`, `service_role`, or arbitrary compatibility fields to `.openai/hosting.json`. The framework build emits Worker deployment metadata; environment values go through native Sites environment/secret tools. `d1` and `r2` stay null because canonical data and original files remain in the existing Supabase service. Keep the confirmed owner-private audience and its outer access guard; do not change audience to bypass application authentication.

**Do not copy the hosted PostgreSQL `drizzle/` migrations into the Site's root migration directory.** Sites storage guidance describes automatic **D1** migration application; our SQL uses PostgreSQL `auth` schemas, RLS, UUIDs, functions and PostgreSQL-specific syntax. These are separate deployment systems and cannot be applied to D1 by packaging them into Site metadata. Keep reviewed PostgreSQL deployment independent.

## Required artifact and adapter

A retained framework build should emit this logical layout:

```text
dist/
  .openai/hosting.json          # same existing project; no static field
  server/
    index.js                   # Sites default.fetch entry; adapter source owns behavior
    wrangler.json              # generated metadata, main/asset paths adjusted consistently
    nitro/
      index.mjs                # complete retained Nitro output entry
      _runtime.mjs
      _tanstack-start-manifest_*.mjs
      _chunks/...
      _libs/...
      _ssr/...
  client/
    index.html                 # preserved public homepage
    demo.html                  # preserved public demo
    ...existing static assets
    assets/...                 # matching TanStack hashed client chunks
```

`index.js` can import and delegate to `./nitro/index.mjs`; copying only the entry fails because its dynamic imports need the whole tree. Keep the root `index.js` unambiguously ESM as required by the retained build's generated rules. Preserve all hashed client assets from **the same build** as the server manifest. Do not edit generated Nitro bundles as the source of truth.

The `client` directory is a proposal following the retained framework output convention. Its actual path must match the generated deployment metadata and be accepted by Sites packaging/runtime. This directory-layout proposal is not yet a successful packaged or published artifact. The original Nitro output uses `../public`; copying it under `server/nitro` without adapting metadata would point at the wrong location.

Required generated Worker metadata is equivalent to the following Cloudflare configuration; it belongs in framework output, **not** the source hosting manifest:

```json
{
  "main": "index.js",
  "compatibility_date": "2026-11-01",
  "compatibility_flags": ["nodejs_compat"],
  "no_bundle": true,
  "rules": [{"type": "ESModule", "globs": ["**/*.mjs", "**/*.js"]}],
  "assets": {
    "binding": "ASSETS",
    "directory": "../client",
    "not_found_handling": "none"
  }
}
```

The exact retention of `no_bundle`/module rules and provisioning of `ASSETS` through **Sites** remain validation gates. Cloudflare supports directory-backed static assets and an optional runtime binding, but that does not prove that Sites forwards arbitrary Wrangler options. Preserve the supported starter's metadata-generation path and verify the emitted/published behavior. [Cloudflare assets configuration](https://developers.cloudflare.com/workers/static-assets/binding/), [Wrangler configuration](https://developers.cloudflare.com/workers/wrangler/configuration/).

The tiny Sites Worker ESM starter is **not** a drop-in container for this layout: its README explicitly says its build copies only `worker/index.js` and the manifest, and forbids standalone asset files. Its data-URL validator also cannot validate a multi-module Nitro tree. Use the retained framework starter/build route, not that minimal script unchanged.

### Routing and collision policy

- `/` and `/index.html`: existing public homepage; `/demo.html` and its assets stay available.
- `/app` and `/app/**`: delegate to Nitro/TanStack with method, URL/query, headers, request body and execution context intact.
- `/login` and `/reset-password`: delegate to Nitro. `/signup` needs a reviewed route/URL-mode change or an explicit alias whose destination really opens signup.
- Hashed `/assets/**` files: serve exactly the matching TanStack build. Public static JS/CSS/fonts and guides: serve their existing bytes.
- Preserve Sites-owned `/signin-with-chatgpt`, `/signout-with-chatgpt`, `/callback`; do not shadow or implement these provider routes.
- Do not use an asset SPA fallback that turns missing JS, `/app` or auth routes into the public homepage with HTTP 200. Missing static files should be genuine 404s.

Build a collision report before merging the two static trees. Files such as `engine.json`, `engine-manifest.json`, `engine-worker.js`, `bootstrap.json`, `robots.txt` or common JS/CSS names may exist in both. Choose and verify one mutually compatible engine/manifest pair; fail on unreviewed byte differences instead of letting copy order silently select a version. The static homepage and app must use the same-origin links intended for this existing Site.

Prefer asset-first serving for exact public files and Worker fallback for dynamic routes. If a wrapper is required for homepage rewriting or response policies, use explicit route handling and verify how `run_worker_first` is emitted; Cloudflare's default is asset-first, and Worker-first changes routing semantics. Do not assume a static `/app/index.html` can safely replace the app handler. [Cloudflare binding and routing behavior](https://developers.cloudflare.com/workers/static-assets/binding/).

## Bindings, configuration and runtime limits

| Requirement | Handling |
| --- | --- |
| `ASSETS` | Required for Nitro's current asset-serving path. Confirm a real runtime fetch binding is provided by the retained Sites build/deployment; an environment string named ASSETS is not equivalent. |
| Supabase browser configuration | Build-time `VITE_SUPABASE_URL` and `VITE_SUPABASE_PUBLISHABLE_KEY` are public client settings. Obtain approved values through the existing configuration workflow; never print or invent them. Rebuild if injected values change. |
| Supabase server configuration | `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` where server code needs them. Do not retain a Lovable-internal server-only network address on a different hosting platform; use the authorized reachable endpoint. |
| Service role | Not needed for normal authenticated browser/RPC paths. The source has a lazy server-only admin helper; do not configure or bundle a service-role secret merely to make the client workflow run. Audit actual server usage before enabling it. |
| `d1`, `r2`, MCP/connectors | No new binding required for the existing Supabase workflow. Preserve any already-authorized Site fields; do not declare unused capabilities. |
| Database connections | Supabase SDK uses HTTPS APIs. Sites skill specifies HTTP-based external access and no raw TCP; a direct PostgreSQL socket/driver deployment is not this path. |
| Server memory | Sites skill specifies 128 MB per isolate. Bundle size is not runtime memory measurement; verify SSR startup/requests in workerd and published logs. Keep Pyodide in the browser Worker. |
| Node compatibility | Retain the generated compatibility date/Node behavior for async hooks, streams and Buffer. Cloudflare documents process-env population under compatible Node/date settings; verify Sites runtime env values are available before relying on this. |
| Persistent state | No request-local SQLite files or in-isolate sessions as durable clinic storage. Supabase remains the source of records and RLS authorization. |

Cloudflare documents environment values exposed through `process.env` under the compatible Node/runtime flags. The reviewed Nitro handler sets `globalThis.__env__=env`, but application code reads `process.env`; those are distinct access paths. Test the actual retained build/runtime instead of treating the global assignment as env injection. [Cloudflare environment variables](https://developers.cloudflare.com/workers/configuration/environment-variables/), [Node process API](https://developers.cloudflare.com/workers/runtime-apis/nodejs/process/).

No Sites-specific CPU, script-size, asset-count or upload-size allowance was established by this read-only source review. Do not substitute a generic Cloudflare plan limit for the Sites account's actual deployment allowance. The local 3.27-MB server-tree measurement is uncompressed source, not proof of a compressed bundle or plan limit.

## Authentication and remaining external decisions

Sites platform identity (`oai-authenticated-user-*`) and Supabase Auth/JWT identity are separate. A Sites user ID is not automatically the UUID used by `auth.uid()` or `clinic_members`. The app's current client-side route gate is only navigation behavior; Supabase RLS/RPC checks remain authoritative. Do not globally cache user-dependent responses or inject another visitor's auth state into shared module globals.

Retain Supabase signup/login as already requested for the retained export, under the Sites owner-private access guard. No separate identity-provider selection or account mapping is needed for this packaging task. Validate the existing two-layer behavior on the new runtime; never substitute forged JWTs, browser-supplied identity headers or an admin-service bypass. If the actual supported runtime reports an incompatibility, report that concrete failure before changing the authentication design.

The existing provider's project configuration, mail delivery and current redirect allowlist were not read or changed. Authorized configuration must allow the actual existing Sites origin, signup confirmation return to `/app`, and password recovery return to `/reset-password`. Verify confirmation/login/logout/recovery with controlled accounts; no deployment adapter can prove provider settings or email delivery. Sites-owned ChatGPT signin callbacks must remain separate from Supabase recovery/confirmation routing.

## Required validation and native publication handoff

1. Owner opens the **existing** project through the Sites source helper, retaining project ID and audience. Prepare the retained starter separately, port assets and source, and preserve `sites()` integration. Do not create another Site.
2. Implement a reproducible build adapter that builds the retained app and emits the complete artifact above. Record reviewed asset collisions and configuration **names**, never credentials.
3. Run source/engine checks, the isolated PostgreSQL contract, framework build and workerd preview with real asset binding. Check `/`, `/demo.html`, hashed JS, `/engine-worker.js`, `/app`, `/login`, `/reset-password`, signup selection, expired sessions and genuine missing-file 404s. Confirm browser Python loads and no public page is replaced by an SSR error.
4. Validate server ESM/import closure and artifact metadata; confirm `dist/server/index.js` exists, manifests omit `static`, no secrets/private runtime data are packaged, and PostgreSQL SQL was not copied into D1 migrations. A Node import check is necessary but does not replace workerd/browser QA.
5. Owner uses `site-workflow.mjs` with ordered remaining checks/builds and an archive path. Its verified pushed `commit_sha`, unchanged archive and existing `project_id` go to native save/deploy calls for the Site's actual audience. Do not run `wrangler deploy` as an alternate publication path.
6. Poll only pending/building/publishing native deployments; preserve returned version/deployment IDs. Confirm terminal success and literal returned URL. Then exercise public content and controlled authenticated accounts; inspect native Worker logs for runtime-only failures.

The local-only prototype stops before publication. The strongest supported conclusion is: **the existing Nitro build is a complete Cloudflare-style module graph that can be adapted for the retained Sites framework workflow, with local Worker/asset integration now tested, while native Sites asset provisioning and the retained two-layer authenticated browser flow still require verification**.

## Reviewed local references

Installed Sites plugin version `1.1.3`:

- `skills/sites/SKILL.md`: existing-Site workflow, hosting manifest, build/package/native publish contracts, Worker limits.
- `skills/sites/references/troubleshooting.md`: static-to-Worker migration while preserving identity/audience/bindings.
- `skills/sites/references/identity-and-secrets.md`: platform identity, owned auth paths, external-provider caution and native secret configuration.
- `skills/sites/references/storage.md`: D1/R2 declarations and migration ownership.
- `skills/sites/scripts/prepare-site-build.cjs`: actual required `dist/server/index.js`, static/Worker distinction, metadata and regular-file checks.
- `skills/sites/templates/vinext-starter/vite.config.ts`, `scripts/vite/sites-vite-plugin.ts`, `worker/index.ts`: retained starter build/metadata integration.
- `skills/sites/templates/worker-esm-starter/README.md`, `scripts/validate-artifact.mjs`: tiny starter scope and single-file validator limitations.


## Local adapter prototype: actual results

The prototype lives only at `work/runtime-prototype/project/`; it is ignored by Git and is not the live Site checkout. A sanitized retained template was opened with the official `project-setup.mjs --template-source ...` helper. The helper correctly reported `configured:false` because the retained build does not consume the Vinext execution profile. The existing project ID was persisted **locally only** using `set-project-id.mjs`; there was no create/get/save/deploy call or repository push.

`adapter/build.mjs` copies the complete retained **compiled** Nitro snapshot and merged client/static assets, then executes Vite with the installed starter's actual vendored `sites({mockAuth:false})` plugin. Its `closeBundle` hook copies the source manifest into `dist/.openai/hosting.json`. This exercises the Sites metadata integration without replacing TanStack with Vinext or installing another browser framework. The final local candidate pins checkout-local `vite@8.3.5` and `wrangler@4.157.0` with a package lock, imports its own Vite dependency, and requires Node 24+ for the vendored TypeScript plugin. It no longer depends on a sibling `hosted/node_modules` directory. A separate clean relocated checkout installed dependencies and built a byte-identical 183-file artifact from retained inputs. It does not yet reproduce a fresh TanStack source compilation; the owner must build the final reviewed hosted source and refresh the snapshot first.

`adapter/refresh.mjs` accepts an explicit DrugTreasury source checkout argument or `DRUGTREASURY_SOURCE_ROOT`, and refreshes only prototype inputs from that checkout's `hosted/.output/server`, `.output/public`, existing `work/site/dist`, and a new canonical `build-demo` export. Builds from the retained inputs require neither the source checkout nor that environment variable. It never writes those source directories. Refresh deletes old prototype retained input trees first so stale hashed chunks cannot survive.

### Build and packaging checks

- Official `build-site.mjs` successfully ran the adapter and Sites plugin. The local artifact contains the existing project ID, no `static` field, complete server modules and 93 client/public asset files in the tested snapshot.
- Six differing static collisions were explicitly resolved in favor of the newly generated canonical public/demo versions: `clinic-meeting-data-request.md`, `engine-manifest.json`, `engine-worker.js`, `engine.json`, `model-research.md`, `supplier-procedure-guide.md`. Identical collisions are logged; future differing collisions outside that reviewed list fail the build. The engine trio stays together, and the Node check verifies every engine-source SHA against its manifest.
- Official `package-site.mjs` accepted the Worker artifact. It initially rejected an archive destination under a non-ignored checkout-local `outputs` folder; the accepted archive is outside the prototype project checkout, under `work/runtime-prototype/outputs/`.
- macOS tar initially emitted AppleDouble `._*` metadata. Repeating the official helper with `COPYFILE_DISABLE=1` produced an archive with zero such entries. The checked artifact had 195 archive entries, 86 Nitro `.mjs` modules and zero SQL migration files. The archive was then extracted within the ignored prototype, and the full actual-workerd suite passed against that extracted artifact as well. Do not publish the earlier metadata-bearing archive.
- No PostgreSQL migrations, environment files, service-role values or private clinic records were copied into the artifact.

The adapter uses explicit Worker-first asset routing so its root-homepage rewrite and dynamic-route no-store headers execute consistently. Generated Wrangler metadata explicitly sets `assets.html_handling="none"`; the wrapper maps extensionless public paths to existing `.html` files only when the exact physical file is allowlisted. Query strings are preserved, and there is no general SPA fallback. `ASSETS` points at `dist/client`, its file list is explicit, missing files return 404 and there is no SPA fallback. This is exercised in Miniflare; native Sites control-plane acceptance of the generated Wrangler metadata remains a publication-stage check.

### Actual Workers runtime checks

No suitable Wrangler/Miniflare/workerd was initially installed. The official npm `wrangler` package was installed **only in the ignored prototype**, using the Sites dependency installer. The starter-pinned `wrangler@4.92.0` supplied a May 2026 workerd and concretely failed the November 1 compatibility date; that failure was not hidden by lowering the date. The current official registry version, `wrangler@4.157.0`, supplied `workerd 2026-11-03` and `miniflare 5.20261103.0-beta`, which support the actual emitted date. Its installation reported zero audit findings at that time; this is not a blanket production dependency assurance.

Wrangler CLI local startup did not reach a listening endpoint during the bounded attempt and was stopped. The runtime test therefore uses the official installed Miniflare API directly, its official `convertV4MiniflareOptions`, an explicit ESM module list, the artifact's compatibility date/flags, and real directory-backed `ASSETS`. Miniflare 5 rejects the previous root-option API and its converter rejects `modulesRules`; explicit module definitions preserve the complete graph. Its assets router also requires `has_user_worker:true`, otherwise startup requests return the concrete error “Fetch for user worker without having a user worker binding.” The final test supplies that supported option.

`adapter/workerd-check.mjs` **passed in actual workerd**, with the configured date `2026-11-01`:

| Request | Verified result |
| --- | --- |
| `/`, `/demo.html` | 200; exact bytes from the merged artifact |
| `/engine-worker.js`, `/engine.json`, `/engine-manifest.json` | 200; exact artifact bytes |
| One real hashed `/assets/*.js` | 200 from the asset binding |
| `/login`, `/reset-password`, `/app`, `/app/onboarding` | 200 Nitro HTML shells; `Cache-Control: private, no-store` |
| `/data-entry`, `/data-entry.html`, `/portal-entry`, `/portal-entry.html`, `/home`, `/home.html`, `/data-entry?probe=kept` | 200 exact physical HTML bytes; no redirect/loop |
| `/missing.js`, `/assets/absent.js` | Genuine 404, no public-homepage fallback |
| `/signup` | Genuine 404 by design; account creation uses the retained `/login` signup mode, so no new route is required |
| `/callback` | Local 404; no replacement of Sites-owned provider callback |

The check uses only synthetic local Supabase settings. Its outbound service rejects external requests and recorded **zero external requests**. Workerd is disposed after assertions; no preview is left running. Node checks separately verify the adapter fails visibly with 503 when ASSETS is absent.

These tests establish actual Worker execution and local asset integration. They do not establish browser hydration, Pyodide execution, Sites dispatch/access headers, Supabase login, clinic membership behavior over HTTP, mail delivery or a successful native Sites deployment.

### Reproduce after the owner's final hosted rebuild

From `work/runtime-prototype/project`, after the owner rebuilds `hosted/.output` from the final reviewed commit:

```text
node adapter/refresh.mjs <absolute-DrugTreasury-source-checkout>
node <sites-plugin-root>/scripts/build-site.mjs
node adapter/check.mjs
COPYFILE_DISABLE=1 node <sites-plugin-root>/scripts/package-site.mjs <absolute-prototype-project> <absolute-prototype-parent>/outputs/local-site-prototype.tar.gz
node adapter/workerd-check.mjs
```

`workerd-check.mjs` also accepts an absolute extracted artifact `dist` path as its first argument, enabling QA of the exact officially packaged archive rather than just the pre-package output. Keep the archive unchanged after final checks. The current prototype is not the Site repository source commit and is **not publishable as provenance**; the owner must integrate the reviewed adapter into the same existing Site source through the normal supported helper, then build/push/package that exact state before any native save/deploy.


### Final refreshed candidate and handoff

The final retained inputs were refreshed from the owner's built root commit `a8f28b6364b094da5153649009c272cf8b49fbff` and a fresh root `build-demo` export. Node checks and actual workerd checks passed again, including extensionless/physical HTML aliases. The official archive was extracted and the same actual-workerd suite passed against the extracted files. Its generated asset metadata retains `html_handling: "none"`, `not_found_handling: "none"`, `run_worker_first: true`, `ASSETS` and the expected directory. All three engine files exactly match the current `hosted/public` canonical kit.

- Ready local project: `work/runtime-prototype/project/` (copy source/retained inputs/package lock, excluding `node_modules`, `dist`, `.wrangler` and `outputs`).
- Official local archive: `work/runtime-prototype/outputs/local-site-prototype.tar.gz`. SHA-256: `377f629037eeb45ad30d66a97adbe6c2ad3f1d8d26fa54fbc56dec5bc138d935`.
- Engine JSON SHA-256: `469bb8fc9bcdb167578571c67692bbdead896ed9e33720ee9a51b43109b028bd`.
- Engine manifest file SHA-256: `a74531f7d91326f1860cbd2d63f8ce8e2db10b49b395ba667286baa3e8d852f4`.
- Engine worker SHA-256: `9a41c005d31914ad7f90951a0990898b36e6fe325f3f8c3a556645d96b1b2e5a`.
- Reports: project `outputs/build-report.json`, `node-check-report.json`, `workerd-check-report.json`, `source-review.json`, `relocation-report.json`. These reports are explicitly local-only evidence.

`adapter/serve.mjs` is an unlaunched local-preview helper using the same shared `adapter/runtime.mjs` Miniflare configuration as the successful runtime test. From the project run `node adapter/serve.mjs` (or supply an extracted artifact `dist` path). It binds loopback port **8770**, prints the local URL, and disposes workerd on SIGINT/SIGTERM. No test loop or .env/credential loading is included. The local preview does not simulate the Sites outer owner-private guard; server outbound requests remain blocked and the browser retains the compiled public client configuration. The owner can use it for browser hydration QA before any native publication.

The cloned checkout reproducibility check installed pinned local dependencies and generated a byte-identical artifact from copied retained inputs at another directory depth. `refresh` is a source-maintenance helper, not a build prerequisite. Do not publish the prototype archive under an unrelated source commit: use the same existing Site's normal source helper to push the integrated retained project, rebuild/package that exact state, and retain the owner-private audience before native save/deploy. No native publication has occurred.
