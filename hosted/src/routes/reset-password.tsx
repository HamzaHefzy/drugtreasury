import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useEffect, useState, type FormEvent } from "react";
import { supabase } from "@/integrations/supabase/client";
import { Alert, Field, WsButton } from "@/components/workspace-ui";

export const Route = createFileRoute("/reset-password")({
  head: () => ({
    meta: [
      { title: "Set a new password — DrugTreasury" },
      { name: "description", content: "Choose a new password for your DrugTreasury clinic workspace account." },
      { property: "og:title", content: "Set a new password — DrugTreasury" },
      { property: "og:description", content: "Password recovery for the DrugTreasury clinic workspace." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: ResetPassword,
});

function ResetPassword() {
  const navigate = useNavigate();
  const [ready, setReady] = useState(false);
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === "PASSWORD_RECOVERY" || session) setReady(true);
    });
    supabase.auth.getSession().then(({ data: d }) => d.session && setReady(true));
    return () => data.subscription.unsubscribe();
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const { error } = await supabase.auth.updateUser({ password });
    setBusy(false);
    if (error) setError(error.message);
    else navigate({ to: "/app" });
  }

  return (
    <div className="mx-auto max-w-md px-5 py-20">
      <h1 className="display text-3xl">Set a new password</h1>
      {!ready ? (
        <div className="mt-6 space-y-4">
          <Alert tone="info">Open this page from the reset link in your email. The link signs you in for this one step.</Alert>
          <Link to="/login" className="text-sm text-primary underline">
            Back to sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={submit} className="mt-6 space-y-4">
          <Field label="New password" hint="At least 14 characters.">
            <input className="field" type="password" required minLength={14} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
          </Field>
          {error && <Alert>{error}</Alert>}
          <WsButton type="submit" disabled={busy}>
            {busy ? "Saving…" : "Save password"}
          </WsButton>
        </form>
      )}
    </div>
  );
}

