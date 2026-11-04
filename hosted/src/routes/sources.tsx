import { createFileRoute } from "@tanstack/react-router";
import { Button, Line, PageHeader, Section } from "@/components/desk";
import { bootstrap, downloadJson, manifest } from "@/lib/data";

export const Route = createFileRoute("/sources")({
  head: () => ({
    meta: [
      { title: "Sources · DrugTreasury Practice Desk" },
      { name: "description", content: "Data provenance, CMS source files and calculation engine fingerprints." },
      { property: "og:title", content: "Sources · DrugTreasury" },
      { property: "og:description", content: "Where every number comes from." },
    ],
  }),
  component: Sources,
});

function Sources() {
  const se = bootstrap.source_evidence;
  return (
    <div>
      <PageHeader title="Sources" actions={<Button variant="secondary" onClick={() => downloadJson("engine-manifest.json", manifest)}>Export manifest</Button>}>
        {bootstrap.data_type}. Scenario date {bootstrap.scenario_date}.
      </PageHeader>
      <Section title="What is real and what is not">
        <ul className="max-w-3xl list-disc space-y-1.5 pl-5 text-sm">
          <li>Clinic, schedule, suppliers, quotes, stock, payments and invoices are fictional examples.</li>
          <li>CMS Medicare Part B payment limits and NDC–HCPCS crosswalks are real public files. They are reimbursement benchmarks, not supplier prices.</li>
          <li>Every amount is calculated by the shared Python engine running in your browser. Saved outputs were produced by the same engine.</li>
          <li>Drafts are kept only in this browser. Nothing is sent to a server, supplier or bank.</li>
          <li>No screen approves a purchase, a treatment or a billing decision.</li>
        </ul>
      </Section>
      <Section title="CMS source files">
        {Object.entries(se).map(([k, v]: [string, any]) => (
          <div key={k} className="mb-5">
            <h3 className="eyebrow mb-1">{k}</h3>
            <Line label="Origin"><a className="break-all text-xs text-primary underline" href={String(v.origin).split("#")[0]} target="_blank" rel="noreferrer">{v.origin}</a></Line>
            <Line label="Effective">{v.start} – {v.end}</Line>
            <Line label="File SHA-256"><span className="font-mono text-xs break-all">{v.sha256}</span></Line>
          </div>
        ))}
      </Section>
      <Section title="Calculation engine">
        <Line label="Runtime">{manifest.runtime} · Pyodide in a Web Worker</Line>
        <Line label="Engine version">{bootstrap.engine_version}</Line>
        {Object.entries(manifest.source_sha256).map(([f, h]) => (
          <Line key={f} label={<span className="font-mono text-xs">{f}</span>}><span className="font-mono text-xs break-all">{String(h).slice(0, 24)}…</span></Line>
        ))}
      </Section>
    </div>
  );
}

