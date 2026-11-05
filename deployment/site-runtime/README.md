# DrugTreasury Site runtime

Build adapter for the existing owner-private Site. It combines the canonical public homepage/demo with the retained TanStack Start/Nitro clinic application. The application continues using Supabase authentication and PostgreSQL row-level security; Sites identity is an outer access boundary and is not mapped to a database JWT.

Requires Node 24+, Python 3.11+ and an approved Supabase development configuration for actual browser authentication. Do not place service-role keys in any VITE variable. A pure offline runtime test can use placeholder public URL/key values. No cloud account or secrets are needed for the local workerd checks.

From the repository root:

```sh
npm ci --prefix hosted
npm run build --prefix hosted
npm ci --prefix deployment/site-runtime
node deployment/site-runtime/adapter/refresh.mjs "$PWD"
npm run build --prefix deployment/site-runtime
node deployment/site-runtime/adapter/check.mjs
node deployment/site-runtime/adapter/workerd-check.mjs
node deployment/site-runtime/adapter/serve.mjs
```

The preview uses port8770. Stop it with Ctrl-C. It simulates the actual Worker runtime and ASSETS binding but does not simulate the Sites access guard. Outbound server fetches are disabled in these offline checks; a browser uses the client configuration compiled into the approved hosted build.

`refresh` copies only the compiled Nitro server/public assets and regenerates the public demo from root source. It never reads clinic databases or copies PostgreSQL migrations into Sites. Generated `retained`, `dist`, local state and node_modules are ignored. Source of truth remains `hosted/`, `web/` and `drugtreasury/`; do not edit retained compiled files.

The adapter preserves native Sites sign-in/callback routes for dispatch, serves only known public files/HTML aliases, and delegates `/login`, `/reset-password` and `/app` to Nitro with private,no-store headers. Account creation is a mode on `/login`; there is no separate `/signup` route. Browser hydration, authentication, confirmation/recovery URLs and private file operations require live verification after publication.

Publication uses the Sites skill's existing-project source helper and native private publishing tools. Keep the same project ID and audience, build from the exact reviewed/pushed source, and retain the previous saved version for rollback. Do not upload a source tree, .env, PostgreSQL migration directory, local record database or npm dependencies as the deployment artifact. Only the helper's built archive is published.
