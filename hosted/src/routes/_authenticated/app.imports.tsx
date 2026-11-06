import { createFileRoute, Link, useNavigate } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { KIND_LABEL, MAX_SOURCE_BYTES, TEMPLATES, useWorkspace } from "@/lib/workspace";
import { useEngine } from "@/lib/engine";
import {
  prepareFinancialImport,
  type Diagnostic,
  type ImportPreview,
  type StageResult,
} from "@/lib/financial-imports";
import { GuidedUpload } from "@/components/guided-upload";
import { ManualFinancialEntry } from "@/components/manual-financial-entry";
import { preserveSource } from "@/lib/source-files";
import { Alert, Field, STATUS_CLS, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/imports")({
  head: () => ({
    meta: [
      { title: "Imports — DrugTreasury workspace" },
      {
        name: "description",
        content: "Upload canonical CSV and JSON source files and review import history.",
      },
      { property: "og:title", content: "Imports — DrugTreasury workspace" },
      { property: "og:description", content: "Source file imports for a DrugTreasury clinic." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Imports,
});

function Imports() {
  const { clinic, userId } = useWorkspace();
  return <ClinicImports key={`${userId}:${clinic?.id ?? "none"}`} />;
}

function ClinicImports() {
  const mounted = useRef(true);
  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);
  const { clinic } = useWorkspace();
  const engine = useEngine();
  const [validation, setValidation] = useState<Diagnostic[]>([]);
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [kind, setKind] = useState("cases");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<StageResult | null>(null);

  const history = useQuery({
    enabled: !!clinic,
    queryKey: ["imports", clinic?.id],
    queryFn: async () => {
      const { data, error } = await supabase
        .from("financial_imports")
        .select(
          "id, kind, filename, source_sha256, normalized_sha256, status, row_count, created_at",
        )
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

  async function stageSource(sourceKind: string, sourceFile: File, normalizedContent?: string) {
    if (!clinic || busy || engine.status !== "ready") return;
    setError(null);
    setResult(null);
    setValidation([]);
    if (sourceFile.size > MAX_SOURCE_BYTES)
      return setError("This file is larger than 1 MiB. Split it and import each part.");
    setBusy(true);
    try {
      const text = normalizedContent ?? await sourceFile.text();
      const preview = await prepareFinancialImport(
        (input) => engine.run<ImportPreview>("clinic-import-preview", input),
        sourceKind,
        text,
      );
      if (preview.status !== "validated" || !preview.canonical_content) {
        setValidation(preview.diagnostics);
        setError("This file needs corrections before it can be staged.");
        return;
      }
      if (!mounted.current) return;
      const { data, error } = await supabase.rpc("stage_financial_import", {
        p_clinic: clinic.id,
        p_kind: sourceKind,
        p_filename: `${sourceKind}.${["cases", "quotes", "outcomes"].includes(sourceKind) ? "csv" : "json"}`,
        p_content: preview.canonical_content,
      });
      if (error) throw error;
      const r = data as unknown as StageResult;
      await qc.invalidateQueries({ queryKey: ["imports", clinic.id] });
      setResult(r);
      await qc.invalidateQueries({ queryKey: ["overview", clinic.id] });
      if (r.status === "staged") {
        try {
          const source = await preserveSource(clinic.id, r, sourceKind, sourceFile);
          if (source.status === "already_exists") {
            setError(
              "An original source already exists for this canonical import. It was not replaced; this selected file was not newly stored. Open the import to download the retained original.",
            );
            return;
          }
          if (!mounted.current) return;
          await navigate({ to: "/app/review/$importId", params: { importId: r.import_id } });
        } catch (sourceError) {
          setError(
            `Canonical import ${r.import_id} is staged, but the original file was not preserved. ${sourceError instanceof Error ? sourceError.message : "Retry with the same file."} Nothing was committed or discarded.`,
          );
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Import failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <WsHeading eyebrow={clinic.name} title="Imports">
        Choose a file and check it locally before approving transmission, or enter one financial record below. Review the staged records before committing the batch to your clinic. Validation
        checks the supplied evidence; it does not verify the original source. Original file bytes
        are uploaded separately to private clinic storage before review. If that upload fails, the
        staged import remains available for retry; nothing is committed automatically.
      </WsHeading>
      <div className="grid gap-10 lg:grid-cols-[1fr_1fr]">
        <GuidedUpload disabled={busy || engine.status !== "ready"} run={(op, input) => engine.run(op, input)} onStage={stageSource} />
        <details className="self-start rounded-md border border-rule bg-ledger p-4 text-sm">
          <summary className="cursor-pointer font-medium">Supported file formats and synthetic examples</summary>
          <div className="mt-4"><Field label="Format reference"><select className="field" value={kind} onChange={e => setKind(e.target.value)}>{Object.entries(KIND_LABEL).map(([key,label]) => <option key={key} value={key}>{label}</option>)}</select></Field></div>
          <pre className="mt-3 overflow-x-auto whitespace-pre text-xs">{TEMPLATES[kind]}</pre>
          <p className="mt-3 text-xs text-muted-foreground">
            These are synthetic examples, not your clinic records. IDs are your own opaque
            references, never patient identifiers. NDC is the exact 11-digit code. Unknown columns
            or fields cause rejection.
          </p>
        </details>
      </div>

      <ManualFinancialEntry
        key={clinic.id}
        disabled={busy || engine.status !== "ready"}
        onStage={stageSource}
      />
      <div className="mt-5 space-y-3" aria-live="polite">
        {error && <Alert>{error}</Alert>}
        {engine.status !== "ready" && (
          <Alert tone="info">
            {engine.status === "failed"
              ? "Validation could not start. Refresh before importing."
              : "Preparing file validation…"}
          </Alert>
        )}
        {validation.length > 0 && (
          <ul className="list-disc pl-5 text-sm" aria-label="Validation diagnostics">
            {validation.map((d, index) => (
              <li key={index}>
                Row {d.row}: {d.message}
              </li>
            ))}
          </ul>
        )}
        {result?.duplicate && (
          <Alert tone="info">
            This canonical batch already exists ({result.status}). Any previously retained original
            remains unchanged. This selected file was not stored.{" "}
            <Link
              to="/app/review/$importId"
              params={{ importId: result.import_id }}
              className="underline"
            >
              Open it
            </Link>
          </Alert>
        )}
        {result?.status === "rejected" && (
          <Alert>
            <p className="font-semibold">Batch rejected. No clinic records were committed.</p>
            <ul className="mt-2 list-disc pl-5">
              {result.diagnostics.map((e, index) => (
                <li key={index}>
                  Row {e.row}: {e.message}
                </li>
              ))}
            </ul>
          </Alert>
        )}
      </div>

      <h2 className="eyebrow mb-3 mt-12">Import history</h2>
      {history.error && <Alert>Import history could not be loaded. {(history.error as Error).message}<div className="mt-3"><WsButton variant="quiet" onClick={() => history.refetch()}>Try again</WsButton></div></Alert>}
      {history.isPending && <p role="status" className="mb-3 text-sm text-muted-foreground">Loading import history…</p>}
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
                  <Link
                    to="/app/review/$importId"
                    params={{ importId: i.id }}
                    className="text-primary underline"
                  >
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
                  No imports yet. Add a record or stage a file above, then review it before committing.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
