import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useWorkspace } from "@/lib/workspace";
import { Alert, Field, WsButton, WsHeading } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/onboarding")({
  head: () => ({
    meta: [
      { title: "Create a clinic — DrugTreasury workspace" },
      { name: "description", content: "Create a clinic profile in the DrugTreasury workspace." },
      { property: "og:title", content: "Create a clinic — DrugTreasury workspace" },
      { property: "og:description", content: "Clinic onboarding for the DrugTreasury workspace." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Onboarding,
});

function Onboarding() {
  const { selectClinic, userId } = useWorkspace();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [state, setState] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const { data, error } = await supabase.rpc("create_clinic", { p_name: name, ...(state ? {p_state_code:state} : {}) });
    setBusy(false);
    if (error) return setError(error.message.includes("check") ? "Use a clinic name of 2–120 characters and a two-letter state code." : error.message);
    await qc.invalidateQueries({ queryKey: ["clinics", userId] });
    selectClinic(data as string);
    navigate({ to: "/app" });
  }

  return (
    <div className="max-w-xl">
      <WsHeading eyebrow="Onboarding" title="Create a clinic">
        You become the clinic's owner. Its records are visible only to its members; other clinics cannot see them.
      </WsHeading>
      <form onSubmit={submit} className="space-y-5">
        <Field label="Clinic name" hint="The practice's business name. No patient information.">
          <input className="field" required minLength={2} maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="State (optional)" hint="Two-letter code, e.g. TX.">
          <input className="field !w-24 uppercase" maxLength={2} pattern="[A-Za-z]{2}" value={state} onChange={(e) => setState(e.target.value.toUpperCase())} />
        </Field>
        {error && <Alert>{error}</Alert>}
        <WsButton type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create clinic"}
        </WsButton>
      </form>
    </div>
  );
}

