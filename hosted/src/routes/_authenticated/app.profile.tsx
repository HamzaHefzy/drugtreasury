import { createFileRoute } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useWorkspace } from "@/lib/workspace";
import { Alert, Field, WsButton, WsHeading } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/profile")({
  head: () => ({
    meta: [
      { title: "Profile — DrugTreasury workspace" },
      { name: "description", content: "Your DrugTreasury workspace profile and clinic memberships." },
      { property: "og:title", content: "Profile — DrugTreasury workspace" },
      { property: "og:description", content: "Account profile in the DrugTreasury workspace." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Profile,
});

function Profile() {
  const { userId, email, clinics } = useWorkspace();
  const qc = useQueryClient();
  const profile = useQuery({
    queryKey: ["profile", userId],
    queryFn: async () => {
      const { data, error } = await supabase.from("profiles").select("display_name, created_at").eq("id", userId).maybeSingle();
      if (error) throw error;
      return data;
    },
  });
  const [name, setName] = useState("");
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  useEffect(() => setName(profile.data?.display_name ?? ""), [profile.data]);

  async function save(e: FormEvent) {
    e.preventDefault();
    const { error } = await supabase.from("profiles").update({ display_name: name.trim().slice(0, 80), updated_at: new Date().toISOString() }).eq("id", userId);
    setMsg(error ? { tone: "error", text: error.message } : { tone: "ok", text: "Saved." });
    qc.invalidateQueries({ queryKey: ["profile", userId] });
  }
  async function reset() {
    const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: `${window.location.origin}/reset-password` });
    setMsg(error ? { tone: "error", text: error.message } : { tone: "ok", text: "A password reset link was sent to your email." });
  }

  return (
    <div className="max-w-xl">
      <WsHeading eyebrow="Account" title="Your profile" />
      {profile.data === null && <Alert>No profile row was found for this account.</Alert>}
      <form onSubmit={save} className="space-y-5">
        <Field label="Email">
          <input className="field" value={email} disabled />
        </Field>
        <Field label="Display name">
          <input className="field" value={name} maxLength={80} onChange={(e) => setName(e.target.value)} />
        </Field>
        {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}
        <div className="flex gap-3">
          <WsButton type="submit">Save profile</WsButton>
          <WsButton type="button" variant="quiet" onClick={reset}>
            Email me a password reset link
          </WsButton>
        </div>
      </form>
      <h2 className="eyebrow mb-3 mt-10">Clinic memberships</h2>
      <ul className="divide-y divide-rule border-y border-rule text-sm">
        {clinics.map((c) => (
          <li key={c.id} className="flex justify-between py-2">
            <span>{c.name}</span>
            <span className="text-muted-foreground">{c.role}</span>
          </li>
        ))}
        {!clinics.length && <li className="py-2 text-muted-foreground">None yet.</li>}
      </ul>
    </div>
  );
}

