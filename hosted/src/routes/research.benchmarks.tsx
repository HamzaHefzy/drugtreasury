import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Assumptions, Button, PageHeader, Section } from "@/components/desk";
import { bootstrap, cases, downloadJson } from "@/lib/data";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/research/benchmarks")({
  head: () => ({
    meta: [
      { title: "Public benchmarks · DrugTreasury Practice Desk" },
      { name: "description", content: "Real CMS Medicare Part B payment limits for the rheumatology watchlist, with forecasting research results." },
      { property: "og:title", content: "Public CMS benchmarks · DrugTreasury" },
      { property: "og:description", content: "CMS ASP payment-limit history and forecasting research." },
    ],
  }),
  component: Benchmarks,
});

const m = bootstrap.market;
const r = bootstrap.research;
const f = bootstrap.frequency;

function Benchmarks() {
  const [code, setCode] = useState(cases[0]!.id);
  const c = cases.find((x) => x.id === code)!;
  const hist = [...c.history].reverse();

  return (
    <div>
      <PageHeader title="Public CMS benchmarks" actions={<Button variant="secondary" onClick={() => downloadJson("cms-market.json", m)}>Export JSON</Button>}>
        Real Medicare Part B quarterly payment limits. These are public reimbursement benchmarks, not prices any supplier will quote you.
      </PageHeader>

      <Section title="Latest published changes" aside={<span className="text-xs text-muted-foreground">Jul → Oct 2026 · observed, not predicted</span>}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[520px] text-sm">
            <thead>
              <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
                <th className="py-2 font-medium">HCPCS</th>
                <th className="py-2 font-medium">Dosage</th>
                <th className="py-2 text-right font-medium">Previous limit</th>
                <th className="py-2 text-right font-medium">Published limit</th>
                <th className="py-2 text-right font-medium">Change</th>
              </tr>
            </thead>
            <tbody>
              {m.published_changes.map((p: any) => (
                <tr key={p.hcpcs} className="num border-b border-rule">
                  <td className="py-2 font-medium">{p.hcpcs}</td>
                  <td className="py-2">{p.dosage}</td>
                  <td className="py-2 text-right">${p.previous_limit}</td>
                  <td className="py-2 text-right">${p.published_limit}</td>
                  <td className={cn("py-2 text-right", p.change_percent.startsWith("-") && "text-destructive")}>{p.change_percent}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Payment-limit history by product">
        <div className="mb-3 flex flex-wrap gap-x-4 gap-y-2">
          {cases.map((x) => (
            <button key={x.id} onClick={() => setCode(x.id)} aria-pressed={x.id === code} className={cn("border-b-2 pb-1 text-sm", x.id === code ? "border-primary font-semibold" : "border-transparent text-muted-foreground hover:text-foreground")}>
              {x.name} · {x.hcpcs}
            </button>
          ))}
        </div>
        <div className="max-h-80 overflow-y-auto border-y border-rule">
          <table className="w-full text-sm">
            <thead className="sticky top-0 bg-background">
              <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
                <th className="py-2 font-medium">Quarter</th>
                <th className="py-2 font-medium">Description</th>
                <th className="py-2 text-right font-medium">Payment limit</th>
              </tr>
            </thead>
            <tbody>
              {hist.map((h: any) => (
                <tr key={h.quarter} className="num border-b border-rule">
                  <td className="py-1.5">{h.quarter}</td>
                  <td className="py-1.5 text-muted-foreground">
                    {h.description} ({h.dosage})
                  </td>
                  <td className="py-1.5 text-right">
                    <a href={h.source_url} className="hover:underline" target="_blank" rel="noreferrer">
                      ${h.payment_limit}
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Forecasting research">
        <div className="grid gap-8 text-sm md:grid-cols-2">
          <div>
            <p>
              Selected model <span className="font-mono text-xs">{r.selected_model}</span> from {r.candidate_count} candidates. Macro MAPE {Number(r.selected_model_evaluation.macro_mape_percent).toFixed(2)}% vs no-change{" "}
              {Number(r.baseline_evaluation.macro_mape_percent).toFixed(2)}% over {r.selected_model_evaluation.observations} quarter-codes.
            </p>
            <p className="mt-2 text-muted-foreground">
              Large-drop detection is weak: {r.selected_model_evaluation.drop_5pct_true_positives} of {r.selected_model_evaluation.drop_5pct_true_positives + r.selected_model_evaluation.drop_5pct_false_negatives} declines of 5%+ caught. No independent prospective validation.
            </p>
          </div>
          <div>
            <p>
              Prospective shadow trial: {m.frozen_predictions} frozen predictions, {m.awaiting_outcomes} awaiting outcomes, {m.scored_outcomes} scored.
            </p>
            <p className="mt-2 text-muted-foreground">
              Across {f.transitions} quarterly transitions, {f.declines_at_least_5_percent} fell 5%+ and {f.declines_at_least_10_percent} fell 10%+. Not measured: {f.not_measured.toLowerCase()}.
            </p>
          </div>
        </div>
        <Assumptions items={[...r.limitations, ...bootstrap.decline_guard.limitations]} />
      </Section>
    </div>
  );
}

