import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { supabase } from "@/integrations/supabase/client";
import { KIND_LABEL, MAX_SOURCE_BYTES, TEMPLATES, useWorkspace } from "@/lib/workspace";
import { Alert, Field, STATUS_CLS, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/imports")({
  head: () => ({
    meta: [
      { title: "Imports — DrugTreasury workspace" },
      { name: "description", content: "Upload canonical CSV and JSON source files and review import history." },
      { property: "og:title", content: "Imports — DrugTreasury workspace" },
      { property: "og:description", content: "Source file imports for a DrugTreasury clinic." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Imports,
});

type StageResult = { import_id: string; status: string; duplicate: boolean; errors: string[] };

function Imports() {
  const { clinic } = useWorkspace();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [kind, setKind] = useState("cases");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<StageResult | null>(null);

  const history = useQuery({
    enabled: !!clinic,
    queryKey: ["imports", clinic?.id],
    queryFn: async () => {
      const { data, error } = await supabase
        .from("imports")
        .select("id, kind, filename, source_sha256, byte_size, status, row_count, created_at")
        .eq("clinic_id", clinic!.id)
        .order("created_at", { ascending: false })
        .limit(100);
      if (error) throw error;
      return data;
    },
  });

  if (!clinic)
    return (
      <p>
        <Link to="/app/onboarding" className="text-primary underline">
          Create a clinic
        </Link>{" "}
        before importing.
      </p>
    );

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file || !clinic) return;
    setError(null);
    setResult(null);
    if (file.size > MAX_SOURCE_BYTES) return setError("This file is larger than 1 MiB. Split it and import each part.");
    setBusy(true);
    try {
      const text = await file.text();
      const { data, error } = await supabase.rpc("stage_import", { p_clinic: clinic.id, p_kind: kind, p_filename: file.name.slice(0, 200), p_content: text });
      if (error) throw error;
      const r = data as unknown as StageResult;
      if (r.status === "staged" && !r.duplicate) {
        const up = await supabase.storage.from("sources").upload(`${clinic.id}/${r.import_id}`, file, { contentType: file.type || "text/plain" });
        if (up.error) setError(`The records are staged, but the original file copy could not be stored (${up.error.message}).`);
      }
      await qc.invalidateQueries({ queryKey: ["imports", clinic.id] });
      if (r.status === "staged" && !r.duplicate) navigate({ to: "/app/review/$importId", params: { importId: r.import_id } });
      else setResult(r);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <WsHeading eyebrow={clinic.name} title="Imports">
        Files are checked by the server against the canonical format. Valid files are staged for your review; nothing is saved to the clinic's records until you commit.
      </WsHeading>
      <div className="grid gap-10 lg:grid-cols-[1fr_1fr]">
        <form onSubmit={submit} className="space-y-5">
          <Field label="Source type">
            <select className="field" value={kind} onChange={(e) => setKind(e.target.value)}>
              {Object.entries(KIND_LABEL).map(([k, l]) => (
                <option key={k} value={k}>
                  {l}
                </option>
              ))}
            </select>
          </Field>
          <Field label="File" hint="Up to 1 MiB. CSV: plain comma-separated, no quoted fields, exact headers. JSON: an array of documents with every amount as a decimal string.">
            <input className="field" type="file" required accept={kind === "cases" || kind === "quotes" ? ".csv,text/csv" : ".json,application/json"} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </Field>
          {error && <Alert>{error}</Alert>}
          {result?.duplicate && (
            <Alert tone="info">
              This exact file was already imported ({result.status}).{" "}
              <Link to="/app/review/$importId" params={{ importId: result.import_id }} className="underline">
                Open it
              </Link>
            </Alert>
          )}
          {result?.status === "rejected" && (
            <Alert>
              <p className="font-semibold">File rejected. Nothing was saved.</p>
              <ul className="mt-2 list-disc pl-5">
                {result.errors.map((e) => (
                  <li key={e}>{e}</li>
                ))}
              </ul>
            </Alert>
          )}
          <WsButton type="submit" disabled={busy || !file}>
            {busy ? "Checking…" : "Check and stage file"}
          </WsButton>
        </form>
        <details className="rounded-md border border-rule bg-ledger p-4 text-sm" open>
          <summary className="cursor-pointer font-medium">Format for {KIND_LABEL[kind]}</summary>
          <pre className="mt-3 overflow-x-auto whitespace-pre text-xs">{TEMPLATES[kind]}</pre>
          <p className="mt-3 text-xs text-muted-foreground">
            IDs are your own opaque references (letters, digits, - and _), never patient identifiers. NDC is the exact 11-digit code. Unknown columns or fields cause rejection.
          </p>
        </details>
      </div>

      <h2 className="eyebrow mb-3 mt-12">Import history</h2>
      {history.error && <Alert>{(history.error as Error).message}</Alert>}
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead className="border-b border-rule-strong text-left">
            <tr>
              <th className="py-2 pr-4 font-medium">File</th>
              <th className="py-2 pr-4 font-medium">Type</th>
              <th className="py-2 pr-4 font-medium">Status</th>
              <th className="py-2 pr-4 font-medium">Rows</th>
              <th className="py-2 pr-4 font-medium">SHA-256</th>
              <th className="py-2 font-medium">Uploaded</th>
            </tr>
          </thead>
          <tbody>
            {history.data?.map((i) => (
              <tr key={i.id} className="border-b border-rule">
                <td className="py-2 pr-4">
                  <Link to="/app/review/$importId" params={{ importId: i.id }} className="text-primary underline">
                    {i.filename}
                  </Link>
                </td>
                <td className="py-2 pr-4">{KIND_LABEL[i.kind]}</td>
                <td className={`py-2 pr-4 font-medium ${STATUS_CLS[i.status]}`}>{i.status}</td>
                <td className="num py-2 pr-4">{i.row_count}</td>
                <td className="py-2 pr-4 font-mono text-xs" title={i.source_sha256}>
                  {i.source_sha256.slice(0, 12)}…
                </td>
                <td className="py-2">{fmtDate(i.created_at)}</td>
              </tr>
            ))}
            {history.data?.length === 0 && (
              <tr>
                <td colSpan={6} className="py-4 text-muted-foreground">
                  No imports yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

