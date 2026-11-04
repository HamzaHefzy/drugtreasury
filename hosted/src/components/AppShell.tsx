import { Link, useRouterState } from "@tanstack/react-router";
import { Menu, X } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { useEngine } from "@/lib/engine";
import { bootstrap } from "@/lib/data";
import { cn } from "@/lib/utils";

const MAIN = [
  { to: "/", label: "Today", exact: true },
  { to: "/purchasing", label: "Purchasing" },
  { to: "/treatment-economics", label: "Treatment economics" },
  { to: "/payments", label: "Payments" },
  { to: "/research", label: "Research" },
] as const;
const UTILITY = [
  { to: "/clinic-setup", label: "Clinic setup" },
  { to: "/sources", label: "Sources" },
  { to: "/home", label: "Company site" },
] as const;

export function Wordmark() {
  return (
    <Link to="/" className="flex items-center gap-3" aria-label="DrugTreasury Practice Desk, Today">
      <svg viewBox="0 0 40 40" className="h-8 w-8 shrink-0 rounded-[3px]" aria-hidden>
        <path className="fill-primary" d="M0 0h40v40H0z" />
        <path className="fill-primary-foreground" d="M10 8h9c9 0 14 5 14 12S28 32 19 32h-9V8zm6 5v14h3c5 0 8-3 8-7s-3-7-8-7h-3z" />
        <path className="fill-accent" d="M5 35h30v1H5z" />
      </svg>
      <span className="leading-none">
        <span className="display block text-[1.32rem] tracking-tight">
          Drug<span className="italic">Treasury</span>
        </span>
        <span className="mt-1 block text-[0.62rem] font-semibold uppercase tracking-[0.2em] text-muted-foreground">Practice Desk</span>
      </span>
    </Link>
  );
}

function EngineIndicator() {
  const { status } = useEngine();
  const label = status === "ready" ? "Engine ready" : status === "failed" ? "Engine failed" : "Engine starting";
  return (
    <span className="inline-flex items-center gap-2 text-xs text-muted-foreground" role="status" aria-live="polite">
      <span
        className={cn(
          "h-2 w-2 rounded-full",
          status === "ready" ? "bg-positive" : status === "failed" ? "bg-destructive" : "animate-pulse bg-caution",
        )}
        aria-hidden
      />
      {label}
    </span>
  );
}

const linkCls = "text-sm font-medium text-muted-foreground hover:text-foreground";

export function AppShell({ children }: { children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const path = useRouterState({ select: (s) => s.location.pathname });
  useEffect(() => setOpen(false), [path]);
  const { error } = useEngine();

  return (
    <div className="flex min-h-screen flex-col">
      <div className="bg-notice text-notice-foreground">
        <p className="mx-auto max-w-6xl px-5 py-1.5 text-xs md:px-8">
          <strong className="font-semibold">Example data only.</strong> Every clinic, supplier, quote and payment here is fictional; CMS benchmarks are real public files and are not supplier prices.{" "}
          <Link to="/sources" className="underline underline-offset-2">
            Details
          </Link>
        </p>
      </div>
      <header className="border-b border-rule bg-card">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-6 px-5 py-3.5 md:px-8">
          <Wordmark />
          <nav aria-label="Main" className="hidden items-center gap-6 lg:flex">
            {MAIN.map((m) => (
              <Link
                key={m.to}
                to={m.to}
                activeOptions={{ exact: "exact" in m }}
                className={cn(linkCls, "border-b-2 border-transparent py-1")}
                activeProps={{ className: "!border-primary !text-foreground" }}
              >
                {m.label}
              </Link>
            ))}
          </nav>
          <div className="hidden items-center gap-5 lg:flex">
            {UTILITY.map((u) => (
              <Link key={u.to} to={u.to} className="text-xs text-muted-foreground hover:text-foreground" activeProps={{ className: "!text-foreground underline" }}>
                {u.label}
              </Link>
            ))}
          </div>
          <button
            className="inline-flex items-center gap-2 rounded-md border border-rule-strong px-3 py-1.5 text-sm lg:hidden"
            aria-expanded={open}
            aria-controls="mobile-nav"
            onClick={() => setOpen((o) => !o)}
          >
            {open ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />} Menu
          </button>
        </div>
        {open && (
          <nav id="mobile-nav" aria-label="Main" className="border-t border-rule px-5 pb-5 lg:hidden">
            <ul className="divide-y divide-rule">
              {MAIN.map((m) => (
                <li key={m.to}>
                  <Link to={m.to} activeOptions={{ exact: "exact" in m }} className="block py-3 text-base" activeProps={{ className: "font-semibold text-primary" }}>
                    {m.label}
                  </Link>
                </li>
              ))}
            </ul>
            <div className="mt-3 flex gap-5 border-t border-rule-strong pt-3">
              {UTILITY.map((u) => (
                <Link key={u.to} to={u.to} className="text-sm text-muted-foreground">
                  {u.label}
                </Link>
              ))}
            </div>
          </nav>
        )}
      </header>
      {error && (
        <p role="alert" className="bg-destructive px-5 py-2 text-center text-sm text-destructive-foreground">
          {error} Saved results remain visible; calculations are unavailable.
        </p>
      )}
      <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-8 md:px-8 md:py-10">{children}</main>
      <footer className="border-t border-rule">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-5 py-4 text-xs text-muted-foreground md:px-8">
          <span>
            {bootstrap.build_version} · Engine {bootstrap.engine_version}
          </span>
          <EngineIndicator />
        </div>
      </footer>
    </div>
  );
}

