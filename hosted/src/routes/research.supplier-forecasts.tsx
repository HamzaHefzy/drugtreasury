import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { Assumptions, Button, EngineButton, EngineError, Line, PageHeader, Provenance, Section, Status } from "@/components/desk";
import { bootstrap, downloadJson, usd } from "@/lib/data";
import { useEngineAction } from "@/lib/engine";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/research/supplier-forecasts")({
  head: () => ({
    meta: [
      { title: "Supplier forecasts · DrugTreasury Practice Desk" },
      { name: "description", content: "Shadow forecasts of a supplier's next landed package quote, compared honestly against the last quote." },
      { property: "og:title", content: "Supplier forecasts · DrugTreasury" },
      { property: "og:description", content: "Shadow supplier quote forecasts with baseline comparison and abstention." },
    ],
  }),
  component: SupplierForecasts,
});

const base = bootstrap.supplier_request;
const CANDIDATES = [
  { id: "week", label: "Next-week order", note: "Full 36-day history, 7-day horizon", request: base },
  { id: "three-weeks", label: "Three-week order", note: "Full history, 21-day horizon", request: { ...base, target_date: "2026-11-24" } },
  { id: "short", label: "Thin history", note: "Only the first 5 quotes on file", request: { ...base, observations: base.observations.slice(0, 5) } },
] as const;

function SupplierForecasts() {
  const [sel, setSel] = useState<string>(CANDIDATES[0].id);
  const cand = CANDIDATES.find((c) => c.id === sel)!;
  const a = useEngineAction<any>("supplier-forecast");
  const [results, setResults] = useState<Record<string, any>>({});
  const live = results[sel];
  const rep = live ?? (sel === "week" ? bootstrap.supplier_report : null);
  const ctx = base.context;

  const run = async () => {
    const r = await a.execute(cand.request);
    if (r) setResults((x) => ({ ...x, [sel]: r }));
  };

  return (
    <div>
      <PageHeader title="Supplier forecasts" actions={rep && <Button variant="secondary" onClick={() => downloadJson(`supplier-forecast-${sel}.json`, rep)}>Export JSON</Button>}>
        A shadow estimate of the next landed quote for one exact supplier, contract, product and tier. The quote history is fictional, and a forecast is never a firm quote.
      </PageHeader>

      <dl className="mt-6 grid gap-x-8 gap-y-2 border-b border-rule pb-5 text-sm sm:grid-cols-3">
        <div><dt className="text-xs text-muted-foreground">Supplier · contract</dt><dd className="font-mono text-xs">{ctx.supplier_id} · {ctx.contract_id}</dd></div>
        <div><dt className="text-xs text-muted-foreground">NDC · package</dt><dd className="num">{ctx.ndc} · {ctx.units_per_package} units / {ctx.package_uom}</dd></div>
        <div><dt className="text-xs text-muted-foreground">Quantity tier</dt><dd className="num">{ctx.min_packages}–{ctx.max_packages} packages · ordering {base.packages}</dd></div>
      </dl>

      <fieldset className="mt-6">
        <legend className="mb-2 text-sm font-medium">Forecast candidate</legend>
        <div className="grid gap-2 sm:grid-cols-3">
          {CANDIDATES.map((c) => (
            <label key={c.id} className={cn("flex cursor-pointer gap-3 rounded-md border p-3 text-sm", sel === c.id ? "border-primary bg-card" : "border-rule hover:border-rule-strong")}>
              <input type="radio" name="cand" className="mt-1 accent-primary" checked={sel === c.id} onChange={() => setSel(c.id)} />
              <span>
                <span className="block font-semibold">{c.label}</span>
                <span className="block text-xs text-muted-foreground">{c.note}</span>
                <span className="num block text-xs text-muted-foreground">Purchase date {c.request.target_date} · {c.request.observations.length} quotes</span>
              </span>
            </label>
          ))}
        </div>
        <div className="mt-3 flex items-center gap-3">
          <EngineButton busy={a.busy} onClick={run}>Run forecast</EngineButton>
          <span className="text-xs text-muted-foreground">Decision at {base.decision_at}</span>
        </div>
        <EngineError error={a.error} />
      </fieldset>

      <Section title={cand.label} aside={rep && <Provenance live={!!live} />}>
        {!rep ? (
          <p className="border-l-2 border-rule-strong pl-4 text-sm text-muted-foreground">Run the forecast to see the engine's output for this candidate.</p>
        ) : rep.prediction === null ? (
          <div className="border-l-2 border-caution pl-4">
            <Status tone="warn">Forecast withheld · {rep.status.replaceAll("_", " ")}</Status>
            <p className="mt-1 text-sm">{rep.reason}</p>
          </div>
        ) : (
          <div className="grid gap-8 md:grid-cols-2">
            <div>
              <p className="text-sm text-muted-foreground">Shadow estimate for {rep.target_date}</p>
              <p className="display num text-5xl">{usd(rep.prediction)}</p>
              <p className="num mt-1 text-sm">
                Range {usd(rep.range_low)} – {usd(rep.range_high)}
              </p>
              <p className="text-xs text-muted-foreground">{rep.range_label}</p>
              <p className="mt-4 text-sm">{rep.reason}</p>
            </div>
            <div>
              <h3 className="eyebrow mb-1">Backtest against last quote</h3>
              <Line label="Trend model mean absolute error">{usd(rep.backtest.model_mae)}</Line>
              <Line label="Last-quote mean absolute error">{usd(rep.backtest.last_quote_mae)}</Line>
              <Line label="Model beats last quote" strong>
                <span className={rep.backtest.model_beats_baseline ? "text-positive" : "text-caution"}>{rep.backtest.model_beats_baseline ? "Yes" : "No — no market edge established"}</span>
              </Line>
              <Line label="Backtest points">{rep.calibration_errors}</Line>
              <Line label="Last known quote">{usd(rep.last_known_price)}</Line>
            </div>
          </div>
        )}
        <Assumptions items={["Synthetic quote history only; real and synthetic history are never combined.", "At least 8 distinct quoting days in the exact cohort are required, and the latest quote must be under 30 days old.", "Target purchase date must be 1–30 days after the decision.", "Shadow only: no operational approval. Obtain a current firm quote before ordering.", "CMS benchmarks are not supplier quote prices and are not used here."]} />
      </Section>
    </div>
  );
}

