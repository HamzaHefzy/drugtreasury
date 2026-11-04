import { createFileRoute } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Button, PageHeader, Section } from "@/components/desk";
import { bootstrap, cases, downloadJson } from "@/lib/data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/clinic-setup")({
  head: () => ({
    meta: [
      { title: "Clinic setup · DrugTreasury Practice Desk" },
      { name: "description", content: "Clinic data request guides, supplier history method and example input templates." },
      { property: "og:title", content: "Clinic setup · DrugTreasury" },
      { property: "og:description", content: "Data guides and templates for connecting a clinic." },
    ],
  }),
  component: ClinicSetup,
});

const GUIDES = [
  { file: "clinic-meeting-data-request.md", label: "Clinic meeting brief" },
  { file: "supplier-procedure-guide.md", label: "Supplier quotes & procedure guide" },
  { file: "model-research.md", label: "Supplier model research" },
];

const EXPORTS = [
  { name: "example-cases.json", label: "Selected infusion cases", data: () => cases.map((c) => c.case) },
  { name: "procedure-request.json", label: "Procedure estimate request", data: () => bootstrap.procedure_request },
  { name: "supplier-history-request.json", label: "Supplier forecast request", data: () => bootstrap.supplier_request },
  { name: "purchase-review.json", label: "Saved purchase review output", data: () => bootstrap.purchase_review },
];

function ClinicSetup() {
  const [file, setFile] = useState(GUIDES[0]!.file);
  const [text, setText] = useState<string | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    setText(null);
    setErr(false);
    fetch("/" + file)
      .then((r) => (r.ok ? r.text() : Promise.reject()))
      .then(setText)
      .catch(() => setErr(true));
  }, [file]);

  return (
    <div>
      <PageHeader title="Clinic setup">No real clinic data is connected. Use these guides to request a first sample, and these files as the exact input shape.</PageHeader>
      <Section title="Templates and example inputs">
        <ul className="divide-y divide-rule border-y border-rule">
          {EXPORTS.map((e) => (
            <li key={e.name} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
              <span>
                {e.label} <span className="font-mono text-xs text-muted-foreground">{e.name}</span>
              </span>
              <Button variant="quiet" onClick={() => downloadJson(e.name, e.data())}>
                Download
              </Button>
            </li>
          ))}
        </ul>
      </Section>
      <Section title="Guides">
        <div className="mb-6 flex flex-wrap gap-x-5 gap-y-2">
          {GUIDES.map((g) => (
            <button key={g.file} onClick={() => setFile(g.file)} aria-pressed={g.file === file} className={cn("border-b-2 pb-1 text-sm", g.file === file ? "border-primary font-semibold" : "border-transparent text-muted-foreground hover:text-foreground")}>
              {g.label}
            </button>
          ))}
          <a href={"/" + file} download className="ml-auto text-sm text-primary underline">
            Download Markdown
          </a>
        </div>
        {err ? <p className="text-sm text-destructive">Guide could not be loaded.</p> : !text ? <p className="text-sm text-muted-foreground">Loading guide…</p> : (
          <article className="prose-guide">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>
          </article>
        )}
      </Section>
    </div>
  );
}

