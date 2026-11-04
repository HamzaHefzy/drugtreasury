import { createFileRoute } from "@tanstack/react-router";
import { Assumptions, Button, EngineButton, EngineError, Field, Line, Money, PageHeader, Provenance, Section, Status } from "@/components/desk";
import { caseById, cases, downloadJson } from "@/lib/data";
import { useDraft } from "@/lib/draft";
import { useEngineAction } from "@/lib/engine";

export const Route = createFileRoute("/purchasing/cash")({
  head: () => ({
    meta: [
      { title: "Cash · DrugTreasury Practice Desk" },
      { name: "description", content: "Plan a purchase batch against opening cash, reserve, capital limit and dated supplier terms." },
      { property: "og:title", content: "Cash · DrugTreasury" },
      { property: "og:description", content: "Dated purchase batch planning against cash and reserve." },
    ],
  }),
  component: Cash,
});

const DEFAULT = {
  selected: ["DT-1042", "DT-1044", "DT-1045"],
  capital_limit: "15000",
  opening_cash: "20000",
  minimum_reserve: "2000",
  supplier_due_date: "2026-11-04",
  terms_source_reference: "FICTIONAL supplier terms, net 30",
  collection_source_reference: "FICTIONAL payer collection timing",
};

function Cash() {
  const [d, setD, reset] = useDraft("cash", DEFAULT);
  const a = useEngineAction<any>("batch-plan");
  const set = (k: keyof typeof DEFAULT) => (e: React.ChangeEvent<HTMLInputElement>) => setD({ ...d, [k]: e.target.value });
  const toggle = (id: string) => setD({ ...d, selected: d.selected.includes(id) ? d.selected.filter((x) => x !== id) : [...d.selected, id] });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const { selected, ...rest } = d;
    a.execute({ ...rest, cases: cases.filter((c) => selected.includes(c.id)).map((c) => c.case) });
  };
  const res = a.result?.result;
  const cal = res?.funding?.cash_calendar;

  return (
    <div>
      <PageHeader title="Cash">Check whether a batch of purchases fits capital, opening cash and the minimum reserve, with dated supplier payments and collections.</PageHeader>
      <form onSubmit={submit} className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,360px)_1fr]">
        <div className="space-y-4">
          <fieldset>
            <legend className="mb-2 text-sm font-medium">Infusions in batch</legend>
            <ul className="divide-y divide-rule border-y border-rule">
              {cases.map((c) => (
                <li key={c.id}>
                  <label className="flex items-center gap-3 py-2 text-sm">
                    <input type="checkbox" className="h-4 w-4 accent-primary" checked={d.selected.includes(c.id)} onChange={() => toggle(c.id)} />
                    <span className="font-medium">{c.name}</span>
                    <span className="ml-auto text-xs text-muted-foreground">{c.slot}</span>
                  </label>
                </li>
              ))}
            </ul>
          </fieldset>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Capital limit">
              <input className="field" inputMode="decimal" value={d.capital_limit} onChange={set("capital_limit")} />
            </Field>
            <Field label="Opening cash">
              <input className="field" inputMode="decimal" value={d.opening_cash} onChange={set("opening_cash")} />
            </Field>
            <Field label="Minimum reserve">
              <input className="field" inputMode="decimal" value={d.minimum_reserve} onChange={set("minimum_reserve")} />
            </Field>
            <Field label="Supplier due date">
              <input type="date" className="field" value={d.supplier_due_date} onChange={set("supplier_due_date")} />
            </Field>
          </div>
          <Field label="Payment terms source">
            <input className="field" value={d.terms_source_reference} onChange={set("terms_source_reference")} />
          </Field>
          <Field label="Collection timing source">
            <input className="field" value={d.collection_source_reference} onChange={set("collection_source_reference")} />
          </Field>
          <div className="flex flex-wrap gap-3">
            <EngineButton busy={a.busy} type="submit" disabled={!d.selected.length}>
              Plan batch
            </EngineButton>
            <Button type="button" variant="quiet" onClick={reset}>
              Reset draft
            </Button>
          </div>
          <EngineError error={a.error} />
        </div>

        <div>
          {!res ? (
            <p className="border-l-2 border-rule-strong pl-4 text-sm text-muted-foreground">
              Select infusions and plan the batch. Including Orencia or Benlysta at current quotes will return manual review, since no quote clears their downside floor.
            </p>
          ) : (
            <div>
              <div className="flex items-center justify-between">
                <Provenance live />
                <Status tone={res.optimal ? "ok" : "warn"}>{res.optimal ? "Plan covers every infusion" : "Manual review"}</Status>
              </div>
              {!res.plan ? (
                <p className="mt-3 border-l-2 border-caution pl-3 text-sm">{res.action}</p>
              ) : (
                <>
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full min-w-[520px] text-sm">
                      <thead>
                        <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
                          <th className="py-2 font-medium">Infusion</th>
                          <th className="py-2 font-medium">Quote · pkgs</th>
                          <th className="py-2 text-right font-medium">Purchase cash</th>
                          <th className="py-2 text-right font-medium">Downside contribution</th>
                        </tr>
                      </thead>
                      <tbody>
                        {res.plan.map((p: any) => (
                          <tr key={p.case_id} className="border-b border-rule">
                            <td className="py-2">{caseById(p.case_id)?.name ?? p.case_id}</td>
                            <td className="py-2 text-xs">{p.allocations.map((x: any) => `${x.resource_id.split(":").pop()} · ${x.packages}`).join(", ")}</td>
                            <td className="py-2 text-right">
                              <Money v={p.purchase_cash} />
                            </td>
                            <td className="py-2 text-right">
                              <Money v={p.downside_economic_contribution} />
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {cal && (
                    <div className="mt-6 grid gap-6 sm:grid-cols-2">
                      {(["downside", "base"] as const).map((s) => (
                        <div key={s}>
                          <h3 className="eyebrow mb-1">{s === "downside" ? "Downside collections" : "Base collections"}</h3>
                          <Line label="Lowest cash before funding" strong>
                            <Money v={cal[s].lowest_cash_before_funding} />
                          </Line>
                          <Line label="Supplier payments in horizon">
                            <Money v={cal[s].supplier_payments_in_horizon} />
                          </Line>
                          <Line label="Expected collections">
                            <Money v={cal[s].expected_collections_in_horizon} />
                          </Line>
                          <Line label="Funding needed to keep reserve">
                            <Money v={cal[s].additional_funding_to_preserve_reserve} />
                          </Line>
                          <Line label="Ending cash">
                            <Money v={cal[s].ending_cash} />
                          </Line>
                          <Line label="Days below reserve">{cal[s].closing_days_below_reserve}</Line>
                        </div>
                      ))}
                    </div>
                  )}
                </>
              )}
              <Button variant="secondary" className="mt-5" type="button" onClick={() => downloadJson("cash-plan.json", a.result)}>
                Export plan JSON
              </Button>
            </div>
          )}
          <Assumptions items={[...(cal?.assumptions ?? []), res?.scope, res?.financing_scope, a.result?.data_basis].filter(Boolean)}>
            {!res && <p>Run a plan to see the engine's cash-calendar assumptions.</p>}
          </Assumptions>
        </div>
      </form>
      <Section title="What this does not do" className="text-sm text-muted-foreground">
        <p>It does not place orders, reserve supplier capacity or change any treatment date. Shared-NDC cohorts need source-level supply and are rejected.</p>
      </Section>
    </div>
  );
}

