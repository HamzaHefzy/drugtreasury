<!-- LOVABLE:BEGIN -->
> [!IMPORTANT]
> This project is connected to [Lovable](https://lovable.dev). Avoid rewriting
> published git history — force pushing, or rebasing/amending/squashing commits
> that are already pushed — as it rewrites history on Lovable's side and the
> user will likely lose their project history.
>
> Commits you push to the connected branch sync back to Lovable and show up in
> the editor, so keep the branch in a working state.
<!-- LOVABLE:END -->

## DrugTreasury Practice Desk
- All money arithmetic runs in the Python engine via the single worker in `src/lib/engine.tsx` (public/engine-worker.js + engine.json); JS only formats engine strings — never reimplement financial math in TS.
- `public/engine.json`, `engine-worker.js`, `bootstrap.json` are the integration kit (see INTEGRATION.md); keep them byte-identical to the supplied kit.
- The user now explicitly requires hosted authentication and database-backed clinic records. Keep individual clinic memberships and row-level policies on all private records. Public examples remain synthetic and separate from authenticated workspaces. No financial arithmetic in TypeScript.

