import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { downloadSource, MissingSourceError } from "@/lib/source-files";
import { diagnostics, importRows } from "@/lib/financial-imports";
import { KIND_LABEL, useWorkspace } from "@/lib/workspace";
import { Alert, STATUS_CLS, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/review/$importId")({
  head: () => ({
    meta: [
      { title: "Review import — DrugTreasury workspace" },
      { name: "description", content: "Review canonical inputs and commit an import." },
      { property: "og:title", content: "Review import — DrugTreasury workspace" },
      {
        property: "og:description",
        content: "Staged import review in the DrugTreasury workspace.",
      },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Review,
});

function Review() {
  const { importId } = Route.useParams();
  const { clinic } = useWorkspace();
  const qc = useQueryClient();
  const [sourceMessage, setSourceMessage] = useState<string | null>(null);
  const [sourceBusy, setSourceBusy] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  const q = useQuery({
    enabled: !!clinic,
    queryKey: ["import", clinic?.id, importId],
    queryFn: async () => {
      const { data, error } = await supabase
        .from("financial_imports")
        .select("*")
        .eq("clinic_id", clinic!.id)
        .eq("id", importId)
        .maybeSingle();
      if (error) throw error;
      return data;
    },
  });

  async function commit() {
    if (!q.data || !clinic || q.data.clinic_id !== clinic.id) return;
    setBusy(true);
    setMsg(null);
    try {
      await downloadSource(clinic.id, importId, q.data.kind);
      const { data, error } = await supabase.rpc("commit_financial_import", { p_import: importId });
      if (error) throw error;
      const result = data as {
        status?: string;
        rows?: number;
        diagnostics?: import("@/integrations/supabase/types").Json;
      } | null;
      if (result?.status === "committed")
        setMsg({ tone: "ok", text: `Committed ${result.rows ?? 0} records to the clinic.` });
      else
        setMsg({
          tone: "error",
          text: result?.diagnostics
            ? diagnostics(result.diagnostics)
                .map((d) => d.message)
                .join(" ") || "The batch was not committed."
            : "The batch was not committed.",
        });
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["import"] }),
        qc.invalidateQueries({ queryKey: ["imports"] }),
        qc.invalidateQueries({ queryKey: ["overview"] }),
      ]);
    } catch (error) {
      setMsg({
        tone: "error",
        text:
          error instanceof Error
            ? error.message
            : "Commit failed. Retry after checking the import status.",
      });
    } finally {
      setBusy(false);
    }
  }

  async function downloadOriginal() {
    if (!clinic || !q.data || q.data.clinic_id !== clinic.id) return;
    setSourceBusy(true);
    setSourceMessage(null);
    try {
      const blob = await downloadSource(clinic.id, importId, q.data.kind);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = ["cases", "quotes", "outcomes"].includes(q.data.kind)
        ? "source.csv"
        : "source.json";
      link.click();
      URL.revokeObjectURL(url);
      setSourceMessage("Retained original downloaded through your signed-in clinic membership.");
    } catch (error) {
      setSourceMessage(
        error instanceof MissingSourceError
          ? error.message
          : error instanceof Error
            ? error.message
            : "Original download failed; canonical records remain available below.",
      );
    } finally {
      setSourceBusy(false);
    }
  }

  if (q.isLoading) return <p className="text-muted-foreground">Loading…</p>;
  if (q.error) return <Alert>{(q.error as Error).message}</Alert>;
  const imp = q.data;
  if (!imp)
    return <Alert>Import not found, or it belongs to a clinic you are not a member of.</Alert>;
  const allRows = importRows(imp.normalized_payload);
  const rows = allRows.slice(0, 200);
  const errors = diagnostics(imp.diagnostics);

  return (
    <div>
      <p className="mb-4 text-sm">
        <Link to="/app/imports" className="text-primary underline">
          ← Imports
        </Link>
      </p>
      <WsHeading eyebrow={KIND_LABEL[imp.kind] ?? imp.kind} title={imp.filename}>
        <span className={`font-medium ${STATUS_CLS[imp.status]}`}>{imp.status}</span> ·{" "}
        {imp.row_count} rows · uploaded {fmtDate(imp.created_at)}
        <span className="mt-1 block break-all font-mono text-xs">
          Canonical source SHA-256 {imp.source_sha256}
        </span>
        <span className="mt-1 block break-all font-mono text-xs">
          Normalized SHA-256 {imp.normalized_sha256 ?? "Unavailable for rejected batch"}
        </span>
      </WsHeading>

      <div className="mb-6 space-y-2">
        <WsButton
          disabled={sourceBusy || !clinic || clinic.id !== imp.clinic_id}
          onClick={downloadOriginal}
        >
          {sourceBusy ? "Downloading…" : "Download retained original"}
        </WsButton>
        <p className="text-sm text-muted-foreground">
          Original storage is separate from canonical records. Historical imports may have no
          retained original. Downloads require current clinic membership.
        </p>
        {sourceMessage && <Alert tone="info">{sourceMessage}</Alert>}
      </div>
      {msg && (
        <div className="mb-6">
          <Alert tone={msg.tone}>{msg.text}</Alert>
        </div>
      )}
      {errors.length > 0 && (
        <div className="mb-6">
          <Alert>
            <ul className="list-disc pl-5">
              {errors.map((e, index) => (
                <li key={index}>
                  Row {e.row}: {e.message}
                </li>
              ))}
            </ul>
          </Alert>
        </div>
      )}
      {imp.status === "staged" && (
        <div className="mb-8 flex flex-wrap items-center gap-3">
          <WsButton disabled={busy} onClick={commit}>
            Commit all rows
          </WsButton>
          <span className="text-sm text-muted-foreground">
            Commit is all-or-nothing: if any row duplicates a saved record or fails a cross-check,
            nothing is saved.
          </span>
        </div>
      )}

      {rows.length > 0 && (
        <>
          <h2 className="eyebrow mb-3">
            Canonical records{imp.row_count > rows.length ? ` (first ${rows.length})` : ""}
          </h2>
          <p className="mb-3 text-sm text-muted-foreground">
            These are retained canonical inputs, not calculated results or verified recovery. Nested
            source evidence is shown in full for each displayed row. Historical legacy imports are
            separate and are not included here.
          </p>
          <div className="space-y-4">
            {rows.map((row, index) => (
              <details
                key={index}
                className="rounded-md border border-rule p-4"
                open={rows.length === 1}
              >
                <summary className="cursor-pointer text-sm font-medium">Record {index + 1}</summary>
                <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">
                  {JSON.stringify(row, null, 2)}
                </pre>
              </details>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
