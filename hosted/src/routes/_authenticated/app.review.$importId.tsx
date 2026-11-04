import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { KIND_LABEL } from "@/lib/workspace";
import { Alert, STATUS_CLS, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/review/$importId")({
  head: () => ({
    meta: [
      { title: "Review import — DrugTreasury workspace" },
      { name: "description", content: "Review staged rows and commit or discard an import." },
      { property: "og:title", content: "Review import — DrugTreasury workspace" },
      { property: "og:description", content: "Staged import review in the DrugTreasury workspace." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Review,
});

function Review() {
  const { importId } = Route.useParams();
  const qc = useQueryClient();
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const q = useQuery({
    queryKey: ["import", importId],
    queryFn: async () => {
      const [imp, rows] = await Promise.all([
        supabase.from("imports").select("*").eq("id", importId).maybeSingle(),
        supabase.from("staged_rows").select("row_no, payload").eq("import_id", importId).order("row_no").limit(200),
      ]);
      if (imp.error) throw imp.error;
      if (rows.error) throw rows.error;
      return { imp: imp.data, rows: rows.data };
    },
  });

  async function act(op: "commit" | "discard") {
    setBusy(true);
    setMsg(null);
    if (op === "commit") {
      const { data, error } = await supabase.rpc("commit_import", { p_import: importId });
      const r = data as { status: string; rows?: number; error?: string } | null;
      if (error) setMsg({ tone: "error", text: error.message });
      else if (r?.status === "committed") setMsg({ tone: "ok", text: `Committed ${r.rows} records to the clinic.` });
      else setMsg({ tone: "error", text: r?.error ?? "Commit was rolled back." });
    } else {
      const { error } = await supabase.rpc("discard_import", { p_import: importId });
      setMsg(error ? { tone: "error", text: error.message } : { tone: "ok", text: "Import discarded. Nothing was saved." });
    }
    setBusy(false);
    await Promise.all([qc.invalidateQueries({ queryKey: ["import", importId] }), qc.invalidateQueries({ queryKey: ["imports"] }), qc.invalidateQueries({ queryKey: ["overview"] })]);
  }

  if (q.isLoading) return <p className="text-muted-foreground">Loading…</p>;
  if (q.error) return <Alert>{(q.error as Error).message}</Alert>;
  const imp = q.data?.imp;
  if (!imp) return <Alert>Import not found, or it belongs to a clinic you are not a member of.</Alert>;
  const rows = q.data!.rows;
  const errors = (imp.errors as string[]) ?? [];
  const first = rows[0];
  const cols = first ? Object.keys(first.payload as object) : [];

  return (
    <div>
      <p className="mb-4 text-sm">
        <Link to="/app/imports" className="text-primary underline">
          ← Imports
        </Link>
      </p>
      <WsHeading eyebrow={KIND_LABEL[imp.kind] ?? imp.kind} title={imp.filename}>
        <span className={`font-medium ${STATUS_CLS[imp.status]}`}>{imp.status}</span> · {imp.row_count} rows · {imp.byte_size.toLocaleString()} bytes · uploaded {fmtDate(imp.created_at)}
        <span className="mt-1 block break-all font-mono text-xs">SHA-256 {imp.source_sha256}</span>
      </WsHeading>

      {msg && (
        <div className="mb-6">
          <Alert tone={msg.tone}>{msg.text}</Alert>
        </div>
      )}
      {errors.length > 0 && (
        <div className="mb-6">
          <Alert>
            <ul className="list-disc pl-5">
              {errors.map((e) => (
                <li key={e}>{e}</li>
              ))}
            </ul>
          </Alert>
        </div>
      )}
      {imp.status === "staged" && (
        <div className="mb-8 flex flex-wrap items-center gap-3">
          <WsButton disabled={busy} onClick={() => act("commit")}>
            Commit all rows
          </WsButton>
          <WsButton variant="quiet" disabled={busy} onClick={() => act("discard")}>
            Discard
          </WsButton>
          <span className="text-sm text-muted-foreground">Commit is all-or-nothing: if any row duplicates a saved record or fails a cross-check, nothing is saved.</span>
        </div>
      )}

      {rows.length > 0 && (
        <>
          <h2 className="eyebrow mb-3">Staged rows{imp.row_count > rows.length ? ` (first ${rows.length})` : ""}</h2>
          <div className="overflow-x-auto">
            <table className="num w-full text-sm">
              <thead className="border-b border-rule-strong text-left">
                <tr>
                  <th className="py-2 pr-4 font-medium">#</th>
                  {cols.map((c) => (
                    <th key={c} className="py-2 pr-4 font-medium">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const p = r.payload as Record<string, unknown>;
                  return (
                    <tr key={r.row_no} className="border-b border-rule">
                      <td className="py-2 pr-4 text-muted-foreground">{r.row_no}</td>
                      {cols.map((c) => (
                        <td key={c} className="py-2 pr-4 align-top">
                          {typeof p[c] === "string" ? (p[c] as string) : `${(p[c] as unknown[])?.length ?? 0} lines`}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

