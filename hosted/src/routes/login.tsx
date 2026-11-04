import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useState, type FormEvent } from "react";
import { supabase } from "@/integrations/supabase/client";
import { Alert, Field, WsButton } from "@/components/workspace-ui";

type Mode = "signin" | "signup" | "forgot";

export const Route = createFileRoute("/login")({
  validateSearch: (s: Record<string, unknown>): {next?: string} => typeof s["next"] === "string" ? {next:s["next"]} : {},
  head: () => ({
    meta: [
      { title: "Sign in — DrugTreasury clinic workspace" },
      { name: "description", content: "Sign in or create an account for the DrugTreasury clinic workspace pilot." },
      { property: "og:title", content: "Sign in — DrugTreasury clinic workspace" },
      { property: "og:description", content: "Account access for the DrugTreasury clinic workspace pilot." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: LoginPage,
});

const safeNext = (n?: string) => (n && /^\/app(\/|$)/.test(n) ? n : "/app");

function LoginPage() {
  const { next } = Route.useSearch();
  const navigate = useNavigate();
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setInfo(null);
    try {
      if (mode === "signin") {
        const { error } = await supabase.auth.signInWithPassword({ email, password });
        if (error) throw error;
        navigate({ to: safeNext(next) });
      } else if (mode === "signup") {
        const { data, error } = await supabase.auth.signUp({
          email,
          password,
          options: { emailRedirectTo: `${window.location.origin}/app`, data: { display_name: name.trim().slice(0, 80) } },
        });
        if (error) throw error;
        if (data.session) navigate({ to: "/app" });
        else setInfo("Check your email and open the confirmation link to finish creating your account.");
      } else {
        const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: `${window.location.origin}/reset-password` });
        if (error) throw error;
        setInfo("If an account exists for that address, a password reset link is on its way.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  const title = mode === "signin" ? "Sign in" : mode === "signup" ? "Create an account" : "Reset your password";
  return (
    <div className="min-h-screen bg-background">
      <div className="mx-auto grid max-w-5xl gap-12 px-5 py-12 md:grid-cols-[1fr_380px] md:py-20">
        <div>
          <Link to="/home" className="display text-xl">
            Drug<span className="italic">Treasury</span>
          </Link>
          <h1 className="display mt-10 text-4xl">Clinic workspace</h1>
          <p className="mt-4 max-w-md text-muted-foreground">
            Store your clinic's supplier quotes, invoices, contract shortfalls and rebate records, separated by clinic.
          </p>
          <div className="mt-8 max-w-md border-l-2 border-caution pl-4 text-sm">
            <p className="font-semibold">Controlled pilot. Financial records only.</p>
            <p className="mt-1 text-muted-foreground">
              Do not upload patient names, dates of birth, member IDs, medical record numbers or clinical notes. This workspace is not HIPAA-ready and no business associate agreement is in place.
            </p>
          </div>
        </div>
        <form onSubmit={submit} className="space-y-4 rounded-md border border-rule bg-card p-6" aria-labelledby="auth-title">
          <h2 id="auth-title" className="text-lg font-semibold">
            {title}
          </h2>
          {mode === "signup" && (
            <Field label="Your name" hint="Shown to people in your clinic.">
              <input className="field" value={name} onChange={(e) => setName(e.target.value)} maxLength={80} autoComplete="name" />
            </Field>
          )}
          <Field label="Email">
            <input className="field" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
          </Field>
          {mode !== "forgot" && (
            <Field label="Password" {...(mode === "signup" ? {hint:"At least 14 characters."} : {})}>
              <input
                className="field"
                type="password"
                required
                minLength={mode === "signup" ? 14 : undefined}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
              />
            </Field>
          )}
          {error && <Alert>{error}</Alert>}
          {info && <Alert tone="ok">{info}</Alert>}
          <WsButton type="submit" disabled={busy} className="w-full">
            {busy ? "Please wait…" : mode === "signin" ? "Sign in" : mode === "signup" ? "Create account" : "Send reset link"}
          </WsButton>
          <div className="flex flex-wrap justify-between gap-2 border-t border-rule pt-4 text-sm">
            {mode !== "signin" && (
              <button type="button" className="text-primary underline" onClick={() => setMode("signin")}>
                Back to sign in
              </button>
            )}
            {mode === "signin" && (
              <>
                <button type="button" className="text-primary underline" onClick={() => setMode("signup")}>
                  Create an account
                </button>
                <button type="button" className="text-muted-foreground underline" onClick={() => setMode("forgot")}>
                  Forgot password?
                </button>
              </>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}

