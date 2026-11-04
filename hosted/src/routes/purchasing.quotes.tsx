import { createFileRoute, Link } from "@tanstack/react-router";
import { useMemo, useState } from "react";
import { Assumptions, Button, EngineButton, EngineError, Money, PageHeader, Section, Status } from "@/components/desk";
import { ACTION_LABEL, caseById, cases, downloadJson, reason, reviewById, usd } from "@/lib/data";
import { useDraft } from "@/lib/draft";
import { useEngine } from "@/lib/engine";

export const Route = createFileRoute("/purchasing/quotes")({
  head: () => ({
    meta: [
      { title: "Quotes · DrugTreasury Practice Desk" },
      { name: "description", content: "Search supplier quotes by product or supplier, filter those needing review, and import new quotes." },
      { property: "og:title", content: "Quotes · DrugTreasury" },
      { property: "og:description", content: "Supplier quote search and CSV import." },
    ],
  }),
  component: Quotes,
});

const HEADER = "case_id,quote_id,supplier,ndc,quoted_date,valid_through,available_date,available_packages,landed_cost_per_package";
const TEMPLATE = `${HEADER}\nDT-1043,C,Illustrative supplier C,00003218713,2026-10-05,2026-10-12,2026-10-09,20,880`;

function Quotes() {
  const [query, setQuery] = useState("");
  const [onlyReview, setOnlyReview] = useState(false);
  const [csv, setCsv] = useDraft("quotes-csv", TEMPLATE);
  const { status, run } = useEngine();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [imported, setImported] = useState<{ count: number; sha: string; items: any[] } | null>(null);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return cases.flatMap((c) => {
      const r = reviewById(c.id);
      return c.report.quotes.map((rq: any) => {
        const raw = c.case.quotes.find((x: any) => x.quote_id === rq.quote_id);
        return { c, r, rq, raw, needs: !rq.eligible || r.action !== "compare_quote" };
      });
    }).filter((x) => (!onlyReview || x.needs) && (!q || [x.c.name, x.c.generic, x.c.hcpcs, x.rq.supplier, x.c.case.ndc].join(" ").toLowerCase().includes(q)));
  }, [query, onlyReview]);

  const importCsv = async () => {
    setBusy(true);
    setError(null);
    setImported(null);
    try {
      const res: any = await run("import-quotes", { csv, cases: cases.map((c) => c.case) });
      const touched = new Set(
        csv.split(/\r?\n/).slice(1).map((l) => l.split(",")[0]?.trim()).filter(Boolean),
      );
      const items = res.cases.filter((x: any) => touched.has(x.case_id)).map((x: any) => ({ case: x, baseline_quote_id: "A" }));
      const rev: any = await run("review", { items });
      setImported({ count: res.imported_quotes, sha: res.file_sha256, items: rev.items });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHeader title="Quotes" actions={<Button variant="secondary" onClick={() => downloadJson("quotes.json", cases.map((c) => ({ case_id: c.id, quotes: c.case.quotes })))}>Export quotes JSON</Button>}>
        Current planning quotes for the selected infusions. Prices are fictional.
      </PageHeader>

      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center">
        <input className="field sm:max-w-sm" type="search" placeholder="Search product, supplier, HCPCS or NDC" aria-label="Search quotes" value={query} onChange={(e) => setQuery(e.target.value)} />
        <label className="inline-flex items-center gap-2 text-sm">
          <input type="checkbox" checked={onlyReview} onChange={(e) => setOnlyReview(e.target.checked)} className="h-4 w-4 accent-primary" />
          Needs review only
        </label>
        <span className="text-sm text-muted-foreground sm:ml-auto">{rows.length} quotes</span>
      </div>

      <div className="mt-4 overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead>
            <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
              <th className="py-2 font-medium">Product</th>
              <th className="py-2 font-medium">Supplier</th>
              <th className="py-2 font-medium">Valid through</th>
              <th className="py-2 text-right font-medium">Landed / pkg</th>
              <th className="py-2 text-right font-medium">Ceiling</th>
              <th className="py-2 pl-4 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {rows.map(({ c, r, rq, raw, needs }) => (
              <tr key={c.id + rq.quote_id} className="border-b border-rule">
                <td className="py-2.5">
                  <Link to="/purchasing/review" search={{ case: c.id }} className="font-semibold text-primary hover:underline">
                    {c.name}
                  </Link>{" "}
                  <span className="text-xs text-muted-foreground">{c.hcpcs}</span>
                </td>
                <td className="py-2.5">
                  {rq.quote_id} · {rq.supplier}
                </td>
                <td className="num py-2.5">{raw.valid_through}</td>
                <td className="py-2.5 text-right">
                  <Money v={raw.landed_cost_per_package} />
                </td>
                <td className="py-2.5 text-right text-muted-foreground">
                  <Money v={r.max_landed_cost_per_package} />
                </td>
                <td className="py-2.5 pl-4">
                  {needs ? <Status tone="warn">{rq.eligible ? ACTION_LABEL[r.action] : rq.reasons.map(reason).join("; ")}</Status> : <Status tone="ok">Eligible</Status>}
                </td>
              </tr>
            ))}
            {!rows.length && (
              <tr>
                <td colSpan={6} className="py-6 text-center text-muted-foreground">
                  No quotes match.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      <Section title="Import new quotes">
        <p className="mb-3 max-w-2xl text-sm text-muted-foreground">
          Paste rows using the exact template columns. The engine validates every case before returning anything, then re-reviews the affected infusions.
        </p>
        <textarea className="field num min-h-32 font-mono text-xs" aria-label="Quote CSV" value={csv} onChange={(e) => setCsv(e.target.value)} spellCheck={false} />
        <div className="mt-3 flex flex-wrap gap-3">
          <EngineButton busy={busy} onClick={importCsv}>
            Validate and review
          </EngineButton>
          <Button variant="secondary" onClick={() => setCsv(TEMPLATE)}>
            Reset to template
          </Button>
          {status !== "ready" && <span className="self-center text-xs text-muted-foreground">Waiting for engine</span>}
        </div>
        <EngineError error={error} />
        {imported && (
          <div className="mt-5 border-t border-rule pt-4">
            <p className="text-sm">
              <strong>{imported.count}</strong> quote(s) validated · file SHA-256 <span className="font-mono text-xs">{imported.sha.slice(0, 16)}…</span>
            </p>
            <ul className="mt-2 divide-y divide-rule border-y border-rule text-sm">
              {imported.items.map((it) => (
                <li key={it.case_id} className="flex flex-wrap justify-between gap-2 py-2">
                  <span className="font-semibold">{caseById(it.case_id)?.name}</span>
                  <span>
                    {ACTION_LABEL[it.action] ?? it.action}
                    {it.candidate_quote_id && ` · quote ${it.candidate_quote_id}`} · ceiling {usd(it.max_landed_cost_per_package)} · modeled difference{" "}
                    <Money v={it.modeled_purchase_cash_difference} />
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-2 text-xs text-muted-foreground">Imported quotes are held in this session only; saved example quotes are unchanged.</p>
          </div>
        )}
        <Assumptions items={["Planning quotes only; no order is sent to any supplier.", "At most 200 quotes per import, 100 KB.", "Each quote must match an existing selected case ID and NDC."]} />
      </Section>
    </div>
  );
}

