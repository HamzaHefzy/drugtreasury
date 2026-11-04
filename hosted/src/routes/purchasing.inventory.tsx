import { createFileRoute } from "@tanstack/react-router";
import { Assumptions, Button, EngineButton, EngineError, Field, Line, Money, PageHeader, Provenance, Status } from "@/components/desk";
import { ACTION_LABEL, caseById, cases, downloadJson } from "@/lib/data";
import { useDraft } from "@/lib/draft";
import { useEngineAction } from "@/lib/engine";

export const Route = createFileRoute("/purchasing/inventory")({
  head: () => ({
    meta: [
      { title: "Inventory · DrugTreasury Practice Desk" },
      { name: "description", content: "Apply a counted stock position to an infusion's purchase review." },
      { property: "og:title", content: "Inventory · DrugTreasury" },
      { property: "og:description", content: "Usable stock counts applied to purchase reviews." },
    ],
  }),
  component: Inventory,
});

const DEFAULT = { caseId: "DT-1042", counted_on: "2026-10-05", usable_unreserved_units: "20", cost_per_billing_unit: "4.50", source_reference: "FICTIONAL shelf count, suite A fridge" };

function Inventory() {
  const [d, setD, reset] = useDraft("inventory", DEFAULT);
  const c = caseById(d.caseId) ?? cases[0]!;
  const a = useEngineAction<any>("stock");
  const set = (k: keyof typeof DEFAULT) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setD({ ...d, [k]: e.target.value });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    a.execute({
      case: c.case,
      baseline_quote_id: "A",
      position: { ndc: c.case.ndc, counted_on: d.counted_on, usable_unreserved_units: d.usable_unreserved_units, cost_per_billing_unit: d.cost_per_billing_unit, source_reference: d.source_reference },
    });
  };
  const r = a.result;

  return (
    <div>
      <PageHeader title="Inventory">Apply a counted, usable and unreserved stock position to one infusion. The engine re-reviews the purchase with that stock consumed first.</PageHeader>
      <div className="mt-8 grid gap-10 lg:grid-cols-[minmax(0,380px)_1fr]">
        <form onSubmit={submit} className="space-y-4">
          <Field label="Infusion">
            <select className="field" value={d.caseId} onChange={set("caseId")}>
              {cases.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name} · {x.id} · NDC {x.case.ndc}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Counted on" hint={`Must be on or before decision date ${c.case.decision_date}`}>
            <input type="date" className="field" value={d.counted_on} onChange={set("counted_on")} />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Usable units" hint="Billing units">
              <input className="field" inputMode="decimal" value={d.usable_unreserved_units} onChange={set("usable_unreserved_units")} />
            </Field>
            <Field label="Cost per unit" hint="Invoice-backed">
              <input className="field" inputMode="decimal" value={d.cost_per_billing_unit} onChange={set("cost_per_billing_unit")} />
            </Field>
          </div>
          <Field label="Count source">
            <input className="field" value={d.source_reference} onChange={set("source_reference")} />
          </Field>
          <div className="flex flex-wrap gap-3">
            <EngineButton busy={a.busy} type="submit">
              Apply stock to review
            </EngineButton>
            <Button type="button" variant="quiet" onClick={reset}>
              Reset draft
            </Button>
          </div>
          <EngineError error={a.error} />
        </form>

        <div>
          {!r ? (
            <div className="border-l-2 border-rule-strong pl-4 text-sm text-muted-foreground">
              <p>Saved review for {c.name} assumes {c.case.available_inventory_units} units on hand.</p>
              <p className="mt-1">Run the stock position to see the engine's re-review.</p>
            </div>
          ) : (
            <div>
              <div className="flex items-center justify-between">
                <Provenance live />
                <Status tone={r.review.action === "compare_quote" ? "ok" : "warn"}>{ACTION_LABEL[r.review.action] ?? r.review.action}</Status>
              </div>
              <h2 className="display mt-2 text-2xl">{caseById(r.review.case_id)?.name} with counted stock</h2>
              <div className="mt-4">
                <Line label="Stock value">
                  <Money v={r.stock_value} />
                </Line>
                <Line label="Baseline purchase cash (quote A)">
                  <Money v={r.review.baseline_purchase_cash} />
                </Line>
                <Line label={`Alternative purchase cash${r.review.candidate_quote_id ? ` (quote ${r.review.candidate_quote_id})` : ""}`}>
                  <Money v={r.review.candidate_purchase_cash} />
                </Line>
                <Line label="Modeled purchase difference" strong>
                  <Money v={r.review.modeled_purchase_cash_difference} />
                </Line>
                <Line label="Supportable package ceiling">
                  <Money v={r.review.max_landed_cost_per_package} />
                </Line>
              </div>
              <p className="mt-3 text-xs text-muted-foreground">{r.boundary}</p>
              <Button variant="secondary" className="mt-4" onClick={() => downloadJson(`stock-${r.review.case_id}.json`, r)}>
                Export result JSON
              </Button>
            </div>
          )}
          <Assumptions items={["Count usable, unreserved units only, in the verified billing unit.", "This is a planning position; it does not book receipts or reserve stock."]} />
        </div>
      </div>
    </div>
  );
}

