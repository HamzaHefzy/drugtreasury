import { createFileRoute } from "@tanstack/react-router";
import { Loader2 } from "lucide-react";
import { useEffect, useMemo, useRef } from "react";
import { Assumptions, Button, EngineButton, EngineError, Field, Money, PageHeader, Provenance, Status } from "@/components/desk";
import { bootstrap, downloadJson, isNeg, reason, usd } from "@/lib/data";
import { useDraft } from "@/lib/draft";
import { useEngineAction } from "@/lib/engine";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/treatment-economics")({
  head: () => ({
    meta: [
      { title: "Treatment economics · DrugTreasury Practice Desk" },
      { name: "description", content: "Estimate one infusion's direct contribution, fully loaded profit and cash need in base and downside scenarios." },
      { property: "og:title", content: "Treatment economics · DrugTreasury" },
      { property: "og:description", content: "Per-infusion profit and purchase-price ceiling under a downside scenario." },
    ],
  }),
  component: TreatmentEconomics,
});

type Example = { name: string; id: string; request: any; report: any };
const examples: Example[] = bootstrap.procedure_examples.map((e: any) =>
  e.id === "DT-1042" ? { ...e, request: bootstrap.procedure_request, report: bootstrap.procedure_report } : e,
);

function toForm(r: any) {
  return {
    price_per_package: r.pricing.price_per_package,
    units_required: r.units_required,
    units_per_package: r.units_per_package,
    on_hand_units: r.on_hand_units,
    on_hand_cost_per_unit: r.on_hand_cost_per_unit,
    base_drug_cash: r.collections.base_drug_cash,
    downside_drug_cash: r.collections.downside_drug_cash,
    base_administration_cash: r.collections.base_administration_cash,
    downside_administration_cash: r.collections.downside_administration_cash,
    staff_minutes: r.costs.staff_minutes,
    loaded_hourly_cost: r.costs.loaded_hourly_cost,
    supplies: r.costs.supplies,
    other_variable_cost: r.costs.other_variable_cost,
    allocated_overhead: r.costs.allocated_overhead,
    annual_rate: r.funding.annual_rate,
    base_gap_days: r.funding.base_gap_days,
    downside_gap_days: r.funding.downside_gap_days,
    available_cash: r.funding.available_cash,
    minimum_reserve: r.funding.minimum_reserve,
    minimum_profit: r.minimum_profit,
  };
}
type Form = ReturnType<typeof toForm>;

function toRequest(base: any, f: Form) {
  return {
    ...base,
    units_required: f.units_required,
    on_hand_units: f.on_hand_units,
    on_hand_cost_per_unit: f.on_hand_cost_per_unit,
    minimum_profit: f.minimum_profit,
    pricing: { ...base.pricing, price_per_package: f.price_per_package },
    collections: { ...base.collections, base_drug_cash: f.base_drug_cash, downside_drug_cash: f.downside_drug_cash, base_administration_cash: f.base_administration_cash, downside_administration_cash: f.downside_administration_cash },
    costs: { ...base.costs, staff_minutes: f.staff_minutes, loaded_hourly_cost: f.loaded_hourly_cost, supplies: f.supplies, other_variable_cost: f.other_variable_cost, allocated_overhead: f.allocated_overhead },
    funding: { ...base.funding, annual_rate: f.annual_rate, base_gap_days: f.base_gap_days, downside_gap_days: f.downside_gap_days, available_cash: f.available_cash, minimum_reserve: f.minimum_reserve },
  };
}

const ROWS: { key: string; label: string; strong?: boolean; note?: string }[] = [
  { key: "net_collectible", label: "Net drug + administration cash" },
  { key: "purchase_cash", label: "Drug purchase (whole packages)" },
  { key: "on_hand_cost", label: "Existing stock used" },
  { key: "staff_cost", label: "Staff time" },
  { key: "supplies", label: "Supplies" },
  { key: "other_variable_cost", label: "Other variable costs" },
  { key: "financing_cost", label: "Financing" },
  { key: "direct_contribution", label: "Direct contribution", strong: true, note: "Before overhead" },
  { key: "allocated_overhead", label: "Allocated overhead" },
  { key: "fully_loaded_profit", label: "Fully loaded profit", strong: true },
  { key: "immediate_cash_requirement", label: "Cash needed before collection" },
  { key: "cash_shortfall", label: "Cash shortfall vs reserve", strong: true },
];

function TreatmentEconomics() {
  const [sel, setSel] = useDraft("procedure-selected", "DT-1042");
  const ex = examples.find((e) => e.id === sel) ?? examples[0]!;
  const initial = useMemo(() => toForm(ex.request), [ex]);
  const [form, setForm, reset] = useDraft<Form>("procedure-form:" + ex.id, initial);
  const a = useEngineAction<any>("procedure-estimate");
  const dirtySinceRun = useRef(false);

  const isDefault = JSON.stringify(form) === JSON.stringify(initial);
  const report = a.result ?? (isDefault ? ex.report : null);
  const live = !!a.result;

  // Recalculate through the engine whenever inputs change (debounced).
  useEffect(() => {
    if (!a.ready) return;
    dirtySinceRun.current = true;
    const t = setTimeout(() => {
      dirtySinceRun.current = false;
      a.execute(toRequest(ex.request, form));
    }, 450);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form, ex.id, a.ready]);

  useEffect(() => a.setResult(null), [ex.id]); // eslint-disable-line react-hooks/exhaustive-deps

  const set = (k: keyof Form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });
  const num = (k: keyof Form, label: string, hint?: string | undefined) => (
    <Field label={label} hint={hint}>
      <input className="field" inputMode="decimal" value={form[k]} onChange={set(k)} />
    </Field>
  );

  const d = report?.downside;
  const b = report?.base;

  return (
    <div>
      <PageHeader
        eyebrow="Treatment economics"
        title="One infusion, fully costed"
        actions={
          <>
            <Button variant="secondary" onClick={() => downloadJson(`procedure-${ex.id}.json`, { request: toRequest(ex.request, form), report })} disabled={!report}>
              Export JSON
            </Button>
            <Button variant="secondary" onClick={reset}>
              Restore example
            </Button>
          </>
        }
      >
        Drug contribution is not the same as treatment profit. This estimate adds staff time, supplies, overhead and financing, and checks the cash reserve. It does not approve a purchase or any clinical decision.
      </PageHeader>

      <div className="mt-6 flex flex-wrap items-center gap-3">
        <label htmlFor="product" className="text-sm font-medium">
          Product
        </label>
        <select id="product" className="field w-auto" value={ex.id} onChange={(e) => setSel(e.target.value)}>
          {examples.map((e) => (
            <option key={e.id} value={e.id}>
              {e.name} · {e.id}
            </option>
          ))}
        </select>
        <span className="text-xs text-muted-foreground">
          NDC {ex.request.ndc} · {ex.request.pricing.source_reference}
        </span>
      </div>

      <div className="mt-8 grid gap-10 lg:grid-cols-[1fr_minmax(0,420px)]">
        {/* Results first */}
        <div className="lg:order-1">
          <div className="flex items-center justify-between">
            {report ? <Provenance live={live} /> : <span className="eyebrow">Awaiting engine</span>}
            {a.busy && (
              <span className="inline-flex items-center gap-1.5 text-xs text-muted-foreground">
                <Loader2 className="h-3.5 w-3.5 animate-spin" /> Calculating
              </span>
            )}
          </div>
          {!report ? (
            <div className="mt-3 border-l-2 border-rule-strong pl-4 text-sm text-muted-foreground">
              {a.ready ? "Calculating with edited inputs…" : "Edited inputs will be calculated once the engine is ready."}
            </div>
          ) : (
            <div className={cn(a.busy && "opacity-60 transition-opacity")}>
              <div className="mt-3 grid gap-6 border-b border-rule pb-6 sm:grid-cols-2">
                <div>
                  <p className="text-sm text-muted-foreground">Downside fully loaded profit</p>
                  <p className={cn("display num text-5xl", isNeg(d.fully_loaded_profit) ? "text-destructive" : "text-primary")}>{usd(d.fully_loaded_profit)}</p>
                  <p className="mt-1 text-sm">
                    Expected (base): <Money v={b.fully_loaded_profit} className="font-semibold" />
                  </p>
                </div>
                <div>
                  <p className="text-sm text-muted-foreground">Purchase-price ceiling per package</p>
                  <p className="display num text-5xl">{usd(report.max_locked_price_per_package)}</p>
                  <p className="mt-1 text-sm text-muted-foreground">If the price is locked and all other inputs hold. Current: {usd(report.base.price_per_package)}</p>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-1">
                <Status tone={report.financial_checks_pass ? "ok" : "warn"}>
                  {report.financial_checks_pass ? "Financial assumptions pass" : "Financial review required"}
                </Status>
                {report.reasons.map((r: string) => (
                  <span key={r} className="text-sm text-caution">
                    {reason(r)}
                  </span>
                ))}
                <span className="text-sm text-muted-foreground">Not an operational approval</span>
              </div>

              <div className="mt-6 overflow-x-auto">
                <table className="w-full min-w-[440px] text-sm">
                  <thead>
                    <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
                      <th className="py-2 font-medium" />
                      <th className="py-2 text-right font-medium">Downside</th>
                      <th className="py-2 text-right font-medium">Base</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ROWS.map((r) => (
                      <tr key={r.key} className={cn("border-b", r.strong ? "border-rule-strong font-semibold" : "border-rule")}>
                        <td className="py-2">
                          {r.label}
                          {r.note && <span className="ml-2 text-xs font-normal text-muted-foreground">{r.note}</span>}
                        </td>
                        <td className="py-2 text-right">
                          <Money v={d[r.key]} />
                        </td>
                        <td className="py-2 text-right">
                          <Money v={b[r.key]} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-xs text-muted-foreground">
                Packages to buy: {report.packages_to_buy} · stock used: {report.on_hand_units_used} units · unused purchased units costed: {report.unused_purchased_units_costed}
              </p>
            </div>
          )}
          <EngineError error={a.error} />
          <Assumptions items={report?.limitations ?? ex.report.limitations} />
        </div>

        <form
          className="space-y-6 lg:order-2"
          onSubmit={(e) => {
            e.preventDefault();
            a.execute(toRequest(ex.request, form));
          }}
        >
          <fieldset className="space-y-3">
            <legend className="eyebrow mb-1">Drug</legend>
            <div className="grid grid-cols-2 gap-3">
              {num("price_per_package", "Landed package cost")}
              {num("units_required", "Required units", `${form.units_per_package} per package`)}
              {num("on_hand_units", "Existing stock units")}
              {num("on_hand_cost_per_unit", "Stock cost / unit")}
            </div>
          </fieldset>
          <fieldset className="space-y-3">
            <legend className="eyebrow mb-1">Net cash collected</legend>
            <div className="grid grid-cols-2 gap-3">
              {num("base_drug_cash", "Drug · base")}
              {num("downside_drug_cash", "Drug · downside")}
              {num("base_administration_cash", "Administration · base")}
              {num("downside_administration_cash", "Administration · downside")}
            </div>
          </fieldset>
          <fieldset className="space-y-3">
            <legend className="eyebrow mb-1">Operating costs</legend>
            <div className="grid grid-cols-2 gap-3">
              {num("staff_minutes", "Staff minutes")}
              {num("loaded_hourly_cost", "Loaded hourly rate")}
              {num("supplies", "Supplies")}
              {num("other_variable_cost", "Other costs")}
              {num("allocated_overhead", "Allocated overhead")}
              {num("minimum_profit", "Profit floor")}
            </div>
          </fieldset>
          <fieldset className="space-y-3">
            <legend className="eyebrow mb-1">Financing and cash reserve</legend>
            <div className="grid grid-cols-2 gap-3">
              {num("annual_rate", "Annual rate", "e.g. .08")}
              {num("available_cash", "Available cash")}
              {num("base_gap_days", "Days to collect · base")}
              {num("downside_gap_days", "Days to collect · downside")}
              {num("minimum_reserve", "Minimum reserve")}
            </div>
          </fieldset>
          <EngineButton busy={a.busy} type="submit">
            Recalculate
          </EngineButton>
        </form>
      </div>
    </div>
  );
}

