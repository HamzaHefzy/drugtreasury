import { useState } from "react";
import { createFileRoute, Link, Outlet, redirect, useNavigate } from "@tanstack/react-router";
import { EngineProvider } from "@/lib/engine";
import { supabase } from "@/integrations/supabase/client";
import { PYTHON_EXAMPLE_URL, WorkspaceProvider, useWorkspace } from "@/lib/workspace";

export const Route = createFileRoute("/_authenticated")({
  ssr: false,
  beforeLoad: async ({ location }) => {
    const { data } = await supabase.auth.getUser();
    if (!data.user) throw redirect({ to: "/login", search: { next: location.pathname } });
    return { user: data.user };
  },
  component: WorkspaceLayout,
});

function WorkspaceLayout() {
  const { user } = Route.useRouteContext();
  return (
    <WorkspaceProvider userId={user.id} email={user.email ?? ""}>
      <EngineProvider>
        <div className="flex min-h-screen flex-col">
          <p className="bg-notice px-5 py-1.5 text-center text-xs text-notice-foreground">
            <strong>Financial records only.</strong> No patient identifiers or
            clinical notes. Not HIPAA-ready; no business associate agreement.
          </p>
          <WorkspaceHeader />
          <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-8 md:px-8 md:py-10">
            <Outlet />
          </main>
          <footer className="border-t border-rule">
            <div className="mx-auto flex max-w-6xl flex-wrap justify-between gap-3 px-5 py-4 text-xs text-muted-foreground md:px-8">
              <span>
                Saved records are your clinic's own inputs. They are not externally verified.
              </span>
              <a href={PYTHON_EXAMPLE_URL} className="underline">
                Python example portal (fictional data)
              </a>
            </div>
          </footer>
        </div>
      </EngineProvider>
    </WorkspaceProvider>
  );
}

const nav =
  "text-sm text-muted-foreground hover:text-foreground border-b-2 border-transparent py-1";
const active = { className: "!border-primary !text-foreground" };

function WorkspaceHeader() {
  const { clinics, clinic, selectClinic } = useWorkspace();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = useState(false);
  const [signOutError, setSignOutError] = useState<string | null>(null);
  return (
    <header className="border-b border-rule bg-card">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-3 px-5 py-3 md:px-8">
        <Link to="/app" className="dt-wordmark">
          DrugTreasury{" "}
          <span className="eyebrow ml-1">Workspace</span>
        </Link>
        {clinics.length > 0 && (
          <label className="flex items-center gap-2 text-sm">
            <span className="sr-only">Clinic</span>
            <select
              className="field !w-auto !py-1"
              value={clinic?.id ?? ""}
              onChange={(e) => selectClinic(e.target.value)}
              aria-label="Select clinic"
            >
              {clinics.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </label>
        )}
        <nav aria-label="Workspace" className="flex flex-wrap gap-x-5 gap-y-2">
          <Link to="/app" activeOptions={{ exact: true }} className={nav} activeProps={active}>
            Overview
          </Link>
          <Link to="/app/imports" className={nav} activeProps={active}>
            Imports
          </Link>
          <Link to="/app/financial-reviews" className={nav} activeProps={active}>
            Financial reviews
          </Link>
          <Link to="/app/actions" className={nav} activeProps={active}>
            Actions
          </Link>
          <Link to="/app/onboarding" className={nav} activeProps={active}>
            New clinic
          </Link>
          <Link to="/app/profile" className={nav} activeProps={active}>
            Profile
          </Link>
          <a href="/" className={nav}>Company website</a>
        </nav>
        <button
          className="ml-auto text-sm text-muted-foreground underline hover:text-foreground"
          disabled={signingOut}
          onClick={async () => {
            setSigningOut(true);
            setSignOutError(null);
            try {
              const { error } = await supabase.auth.signOut();
              if (error) throw error;
              await navigate({ to: "/login", search: {} });
            } catch {
              setSignOutError("Sign out could not be completed. Please try again.");
            } finally {
              setSigningOut(false);
            }
          }}
        >
          {signingOut ? "Signing out…" : "Sign out"}
        </button>
      </div>
      {signOutError && <p role="alert" className="mx-auto max-w-6xl px-5 pb-3 text-sm text-destructive md:px-8">{signOutError}</p>}
    </header>
  );
}
