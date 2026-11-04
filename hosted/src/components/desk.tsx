import { cva, type VariantProps } from "class-variance-authority";
import { Link } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";
import { cn } from "@/lib/utils";
import { useEngine } from "@/lib/engine";
import { isNeg, usd } from "@/lib/data";

export const btn = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-55",
  {
    variants: {
      variant: {
        primary: "bg-primary text-primary-foreground hover:bg-primary/90 px-4 py-2",
        secondary: "border border-rule-strong bg-card text-foreground hover:bg-ledger px-4 py-2",
        quiet: "text-primary underline-offset-4 hover:underline px-0 py-1",
      },
    },
    defaultVariants: { variant: "primary" },
  },
);

type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof btn>;
export function Button({ className, variant, ...p }: BtnProps) {
  return <button className={cn(btn({ variant }), className)} {...p} />;
}

/** Financial action: waits for engine readiness and shows progress. */
export function EngineButton({ busy, children, disabled, ...p }: BtnProps & { busy?: boolean }) {
  const { status } = useEngine();
  const waiting = status !== "ready";
  return (
    <Button disabled={waiting || busy || disabled} aria-busy={busy} {...p}>
      {(busy || status === "loading") && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
      {status === "loading" ? "Engine starting…" : status === "failed" ? "Engine unavailable" : busy ? "Calculating…" : children}
    </Button>
  );
}

export function EngineError({ error }: { error: string | null }) {
  if (!error) return null;
  return (
    <p role="alert" className="mt-3 border-l-2 border-destructive bg-card px-3 py-2 text-sm text-destructive">
      {error}
    </p>
  );
}

export function Provenance({ live }: { live: boolean }) {
  return (
    <span className="eyebrow inline-flex items-center gap-1.5">
      <span className={cn("inline-block h-1.5 w-1.5 rounded-full", live ? "bg-positive" : "bg-rule-strong")} aria-hidden />
      {live ? "Live Python result" : "Saved Python output"}
    </span>
  );
}

export function PageHeader({ eyebrow, title, children, actions }: { eyebrow?: string; title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="flex flex-col gap-4 border-b border-rule pb-6 md:flex-row md:items-end md:justify-between">
      <div className="max-w-2xl">
        {eyebrow && <p className="eyebrow mb-2">{eyebrow}</p>}
        <h1 className="display text-3xl md:text-[2.4rem]">{title}</h1>
        {children && <div className="mt-3 text-muted-foreground">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Section({ title, aside, children, className }: { title: string; aside?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cn("mt-10", className)}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 border-b border-rule pb-2">
        <h2 className="display text-xl">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function Money({ v, className, sign }: { v: string | null | undefined; className?: string; sign?: boolean | undefined }) {
  return <span className={cn("num", isNeg(v) && "text-destructive", className)}>{usd(v, { sign })}</span>;
}

/** A labeled row in a ledger-style statement. */
export function Line({ label, children, strong, note }: { label: ReactNode; children: ReactNode; strong?: boolean; note?: ReactNode }) {
  return (
    <div className={cn("flex items-baseline justify-between gap-4 border-b border-rule py-2 text-sm", strong && "border-rule-strong font-semibold")}>
      <span>
        {label}
        {note && <span className="block text-xs font-normal text-muted-foreground">{note}</span>}
      </span>
      <span className="num text-right">{children}</span>
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string | undefined; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted-foreground">{hint}</span>}
    </label>
  );
}

export function Assumptions({ title = "Assumptions and limits", items, children }: { title?: string; items?: string[]; children?: ReactNode }) {
  return (
    <details className="group mt-6 border-t border-rule pt-3 text-sm">
      <summary className="cursor-pointer select-none font-medium text-primary marker:text-muted-foreground">{title}</summary>
      <div className="mt-3 text-muted-foreground">
        {items && (
          <ul className="list-disc space-y-1 pl-5">
            {items.map((i) => (
              <li key={i}>{i}</li>
            ))}
          </ul>
        )}
        {children}
      </div>
    </details>
  );
}

export function LocalNav({ links }: { links: { to: string; label: string }[] }) {
  return (
    <nav aria-label="Section" className="-mx-1 mb-8 flex gap-1 overflow-x-auto border-b border-rule">
      {links.map((l) => (
        <Link
          key={l.to}
          to={l.to}
          className="whitespace-nowrap border-b-2 border-transparent px-3 py-2.5 text-sm font-medium text-muted-foreground hover:text-foreground"
          activeProps={{ className: "!border-primary !text-foreground" }}
        >
          {l.label}
        </Link>
      ))}
    </nav>
  );
}

export function Status({ tone, children }: { tone: "ok" | "warn" | "bad" | "neutral"; children: ReactNode }) {
  const tones = {
    ok: "text-positive",
    warn: "text-caution",
    bad: "text-destructive",
    neutral: "text-muted-foreground",
  };
  return <span className={cn("text-sm font-medium", tones[tone])}>{children}</span>;
}

