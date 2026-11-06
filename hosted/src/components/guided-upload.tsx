import { useEffect, useRef, useState } from "react";
import { Alert, Field, WsButton } from "@/components/workspace-ui";
import { KIND_LABEL, MAX_SOURCE_BYTES } from "@/lib/workspace";
import type { ImportPreview } from "@/lib/financial-imports";

type Inspection = { status?: string; diagnostics?: { row: number; message: string }[]; headers: string[]; fields: string[]; suggestions: { source: string; canonical: string }[]; suggested_kind?: string | null };
type MappingPreview = { status: string; normalized_csv: string | null; row_count: number; diagnostics: { row: number; message: string }[] };
type Preview = { content: string; rows: number };
export function GuidedUpload({ disabled, run, onStage }: { disabled: boolean; run: <T>(op: "clinic-map-preview" | "clinic-import-preview", input: unknown) => Promise<T>; onStage: (kind: string, file: File, content: string) => Promise<void> }) {
  const [file, setFile] = useState<File | null>(null);
  const [kind, setKind] = useState(""); const [text, setText] = useState("");
  const [delimiter, setDelimiter] = useState(",");
  const [inspection, setInspection] = useState<Inspection | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [constants, setConstants] = useState<Record<string, string>>({});
  const [dateFormat, setDateFormat] = useState("%Y-%m-%d");
  const [preview, setPreview] = useState<Preview | null>(null);
  const [confirmed, setConfirmed] = useState(false); const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState(false); const [error, setError] = useState<string | null>(null);
  const [diagnostics, setDiagnostics] = useState<{ row: number; message: string }[]>([]);
  const generation = useRef(0);
  useEffect(() => () => { generation.current++; }, []);
  function resetPreview() { generation.current++; setPreview(null); setApproved(false); setDiagnostics([]); setError(null); }
  function choose(files: FileList | File[] | null) {
    resetPreview(); setInspection(null); setKind(""); setText(""); setConfirmed(false); setMapping({}); setConstants({});
    const chosen = files?.[0]; setFile(null);
    if (!chosen) return;
    if (files?.length !== 1) return setError("Choose one file at a time.");
    if (chosen.size > MAX_SOURCE_BYTES) return setError("This file exceeds 1 MiB (1,048,576 bytes). Split the source into smaller files.");
    if (!/\.(csv|json)$/i.test(chosen.name)) return setError("Choose a .csv or .json file. PDF, spreadsheet and image extraction are not supported. Export a CSV or use manual entry below.");
    setFile(chosen);
  }
  async function inspect(selectedKind = kind) {
    if (!file || disabled || busy) return;
    const token = ++generation.current; setBusy(true); setError(null); setPreview(null); setApproved(false); setDiagnostics([]);
    try {
      const content = await file.text();
      if (token !== generation.current) return;
      setText(content);
      if (/\.json$/i.test(file.name)) { setInspection(null); return; }
      const result = await run<Inspection>("clinic-map-preview", { inspect: true, kind: selectedKind || undefined, csv: content, delimiter });
      if (token !== generation.current) return;
      if (result.status === "blocked") { setDiagnostics(result.diagnostics ?? []); setError("The source file is not ready for mapping. Correct the source before continuing."); setInspection(null); return; }
      setInspection(result); setMapping(Object.fromEntries((result.suggestions ?? []).map(s => [s.source, s.canonical])));
    } catch { if (token === generation.current) setError("The local file check could not complete. Check UTF-8 text, CSV quoting and the selected delimiter, then try again."); }
    finally { setBusy(false); }
  }
  async function check() {
    if (!file || !kind || !confirmed || disabled || busy) return;
    const token = ++generation.current; setBusy(true); setPreview(null); setError(null); setDiagnostics([]); setApproved(false);
    try {
      if (/\.csv$/i.test(file.name)) {
        if (!inspection) throw new Error();
        const columns = Object.fromEntries(Object.entries(mapping).filter(([,value]) => value && value !== "__ignore"));
        const ignored_columns = Object.entries(mapping).filter(([,value]) => value === "__ignore").map(([header]) => header);
        const confirmedConstants = Object.fromEntries(Object.entries(constants).filter(([,value]) => value !== ""));
        const date_formats = Object.fromEntries(inspection.fields.filter(f => f.endsWith("_date") || f === "valid_through").map(f => [f, dateFormat]));
        const result = await run<MappingPreview>("clinic-map-preview", { kind, csv: text, mapping: { delimiter, columns, constants: confirmedConstants, ignored_columns, date_formats } });
        if (token !== generation.current) return;
        if (result.status !== "validated" || !result.normalized_csv) { setDiagnostics(result.diagnostics); setError("Correct the mapping or rows, then retry. Nothing uploaded."); return; }
        setPreview({ content: result.normalized_csv, rows: result.row_count });
      } else {
        const result = await run<ImportPreview>("clinic-import-preview", { kind, content: text || await file.text() });
        if (token !== generation.current) return;
        if (result.status !== "validated" || !result.canonical_content) { setDiagnostics(result.diagnostics.map(d => ({ row: d.row, message: "Check the required JSON structure and supported financial values against the format guide." }))); setError("Correct the JSON file, then retry. Nothing uploaded."); return; }
        setPreview({ content: result.canonical_content, rows: result.row_count });
      }
    } catch { if (token === generation.current) setError("Local validation failed. Check the format guide and retry. Nothing staged."); }
    finally { setBusy(false); }
  }
  const csv = !!file && /\.csv$/i.test(file.name);
  return <section aria-labelledby="guided-upload-title" className="rounded-md border border-rule bg-ledger p-5">
    <p className="eyebrow mb-2">1 · Choose  2 · Check  3 · Approve</p>
    <h2 id="guided-upload-title" className="display text-2xl">Add a financial file</h2>
    <p className="my-3 text-sm text-muted-foreground">Financial files only. No patient identifiers. CSV: cases, quotes or outcomes. JSON: invoice, contract-payment or rebate evidence. Maximum 1 MiB (1,048,576 bytes); no PDF, Excel or image extraction.</p>
    <div className="rounded-md border-2 border-dashed border-rule-strong bg-card p-5" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); if (!disabled && !busy) choose(e.dataTransfer.files); }}>
      <Field label="Choose a CSV or JSON file" hint="Or drop one file here. Choosing does not upload or stage it."><input className="field" type="file" aria-label="Choose a CSV or JSON file" accept=".csv,.json,text/csv,application/json" disabled={disabled || busy} onChange={e => choose(e.target.files)} /></Field>
      {file && <p className="mt-3 text-sm" role="status">Selected file · {file.size.toLocaleString()} bytes · {csv ? "CSV" : "JSON"}. Not uploaded.</p>}
    </div>
    {file && <div className="mt-5 space-y-4">
      {csv && <Field label="CSV delimiter"><select className="field" value={delimiter} disabled={busy} onChange={e => { resetPreview(); setDelimiter(e.target.value); setInspection(null); setConfirmed(false); }}>{[[",", "Comma"], ["\t", "Tab"], [";", "Semicolon"], ["|", "Pipe"]].map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></Field>}
      <WsButton variant="quiet" disabled={disabled || busy} onClick={() => inspect()}>{busy ? "Checking locally…" : csv ? "Inspect column names locally" : "Prepare local JSON check"}</WsButton>
      {(inspection || text || !csv) && <>
        {inspection?.suggested_kind && <Alert tone="info">Recognized headers suggest {KIND_LABEL[inspection.suggested_kind]}. Choose the source type below.</Alert>}
        <Field label="Confirm source type"><select className="field" value={kind} disabled={busy} onChange={e => { resetPreview(); setKind(e.target.value); setConfirmed(false); setConstants({}); if (csv) { setInspection(null); setMapping({}); } }}><option value="">Choose the dataset…</option>{Object.entries(KIND_LABEL).filter(([key]) => csv ? ["cases", "quotes", "outcomes"].includes(key) : !["cases", "quotes", "outcomes"].includes(key)).map(([key,label]) => <option key={key} value={key}>{label}</option>)}</select></Field>
      </>}
      {csv && kind && !inspection && <p className="text-sm">Inspect column names again for the selected source type.</p>}
      {inspection && kind && <fieldset className="space-y-3" disabled={busy}><legend className="mb-2 font-semibold">Confirm column mapping</legend><p className="text-xs text-muted-foreground">Confirm each column. Ignored columns remain in the retained original; remove unsupported data before choosing a file.</p>{inspection.headers.map((header,index) => <Field key={header} label={`Column ${index + 1}: ${header}`}><select className="field" value={mapping[header] ?? ""} onChange={e => { resetPreview(); setConfirmed(false); setMapping({...mapping, [header]: e.target.value}); }}><option value="">Choose a field…</option><option value="__ignore">Ignore this column</option>{inspection.fields.map(field => <option key={field} value={field}>{field.replaceAll("_", " ")}</option>)}</select></Field>)}
        <details><summary className="cursor-pointer text-sm font-medium">Add one value for every row</summary><p className="my-2 text-xs text-muted-foreground">Use only confirmed values that apply to every row.</p>{inspection.fields.filter(f => !Object.values(mapping).includes(f)).map(field => <Field key={field} label={field.replaceAll("_", " ")}><input className="field" value={constants[field] ?? ""} onChange={e => { resetPreview(); setConfirmed(false); setConstants({...constants, [field]: e.target.value}); }} /></Field>)}</details>
        <Field label="Date format in the source"><select className="field" value={dateFormat} onChange={e => { resetPreview(); setConfirmed(false); setDateFormat(e.target.value); }}>{[["%Y-%m-%d", "YYYY-MM-DD"], ["%m/%d/%Y", "MM/DD/YYYY"], ["%d/%m/%Y", "DD/MM/YYYY"], ["%Y%m%d", "YYYYMMDD"]].map(([value,label]) => <option key={value} value={value}>{label}</option>)}</select></Field>
      </fieldset>}
      {kind && (!csv || inspection) && <><label className="flex gap-3 text-sm"><input type="checkbox" checked={confirmed} onChange={e => { resetPreview(); setConfirmed(e.target.checked); }} />I confirm this source type{csv ? ", mapping and date format" : ""}. I checked the entire original against the permitted financial data scope.</label><WsButton disabled={disabled || busy || !confirmed} onClick={check}>Check file locally</WsButton></>}
      {preview && <div className="space-y-4 rounded-md border border-rule bg-card p-4"><Alert tone="ok">Local validation passed: {preview.rows} {preview.rows === 1 ? "record" : "records"} for {KIND_LABEL[kind]}. Not uploaded or staged.</Alert><label className="flex gap-3 text-sm"><input type="checkbox" checked={approved} onChange={e => setApproved(e.target.checked)} />I approve sending these normalized records and the original file to this clinic’s private storage. Server checks, review and a separate commit are still required.</label><WsButton disabled={disabled || busy || !approved} onClick={async () => { if (!approved || !file) return; setBusy(true); try { await onStage(kind, file, preview.content); } finally { setBusy(false); } }}>Send file for staged review</WsButton></div>}
    </div>}
    {error && <div className="mt-4"><Alert>{error}</Alert></div>}{diagnostics.length > 0 && <ul className="mt-3 list-disc pl-5 text-sm" aria-label="Local file diagnostics">{diagnostics.map((d,index) => <li key={index}>Source row {d.row}: {d.message}</li>)}</ul>}
    <p className="mt-4 text-xs text-muted-foreground">Or use manual entry below. Local checks validate inputs, not evidence.</p>
  </section>;
}
