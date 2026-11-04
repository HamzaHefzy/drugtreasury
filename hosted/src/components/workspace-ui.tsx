import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function WsHeading({ eyebrow, title, children }: { eyebrow?: string; title: string; children?: ReactNode }) {
  return (
    <div className="mb-8 border-b border-rule pb-6">
      {eyebrow && <p className="eyebrow mb-2">{eyebrow}</p>}
      <h1 className="display text-3xl md:text-4xl">{title}</h1>
      {children && <div className="mt-3 max-w-3xl text-muted-foreground">{children}</div>}
    </div>
  );
}

export function WsButton({ className, variant = "primary", ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "quiet" | "danger" }) {
  return (
    <button
      {...p}
      className={cn(
        "inline-flex items-center justify-center rounded-md px-4 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-50",
        variant === "primary" && "bg-primary text-primary-foreground hover:bg-primary/90",
        variant === "quiet" && "border border-rule-strong bg-card hover:bg-muted",
        variant === "danger" && "border border-destructive text-destructive hover:bg-destructive hover:text-destructive-foreground",
        className,
      )}
    />
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted-foreground">{hint}</span>}
    </label>
  );
}

export function Alert({ tone = "error", children }: { tone?: "error" | "ok" | "info"; children: ReactNode }) {
  return (
    <div
      role={tone === "error" ? "alert" : "status"}
      className={cn(
        "rounded-md border px-4 py-3 text-sm",
        tone === "error" && "border-destructive/40 bg-destructive/5 text-destructive",
        tone === "ok" && "border-positive/40 bg-positive-soft text-positive",
        tone === "info" && "border-rule bg-ledger",
      )}
    >
      {children}
    </div>
  );
}

export const STATUS_CLS: Record<string, string> = {
  staged: "text-caution",
  committed: "text-positive",
  rejected: "text-destructive",
  discarded: "text-muted-foreground",
};

export const fmtDate = (s: string | null | undefined) => (s ? new Date(s).toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" }) : "—");

