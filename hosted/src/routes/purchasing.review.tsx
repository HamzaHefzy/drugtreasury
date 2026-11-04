import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { Assumptions, Button, EngineButton, EngineError, Money, PageHeader, Provenance, Status } from "@/components/desk";
import { ACTION_LABEL, caseById, cases, downloadJson, reason, reviewById, usd } from "@/lib/data";
import { useEngineAction } from "@/lib/engine";
import { cn } from "@/lib/utils";

export const Route = createFileRoute("/purchasing/review")({
  validateSearch: (s: Record<string, unknown>): { case?: string } => (typeof s["case"] === "string" ? { case: s["case"] } : {}),
  head: () => ({
    meta: [
      { title: "Purchase review · DrugTreasury Practice Desk" },
      { name: "description", content: "Review each infusion's quotes, package ceiling and modeled purchase difference." },
      { property: "og:title", content: "Purchase review · DrugTreasury" },
      { property: "og:description", content: "Per-infusion quote review with supportable package ceilings." },
    ],
  }),
  component: Review,
});

function Review() {
  const { case: selected } = Route.useSearch();
  const id = caseById(selected ?? "") ? selected! : cases[0]!.id;
  const c = caseById(id)!;
  const saved = reviewById(id);
  const action = useEngineAction<any>("review");
  const [prices, setPrices] = useState<Record<string, string>>({});

  useEffect(() => {
    action.setResult(null);
    setPrices(Object.fromEntries(c.case.quotes.map((q: any) => [q.quote_id, q.landed_cost_per_package])));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id]);

  const live = action.result?.items?.[0];
  const item = live ?? saved;
  const report = item.report;
  const changed = c.case.quotes.some((q: any) => prices[q.quote_id] !== undefined && prices[q.quote_id] !== q.landed_cost_per_package);

  const run = () => {
    const edited = { ...c.case, quotes: c.case.quotes.map((q: any) => ({ ...q, landed_cost_per_package: prices[q.quote_id] ?? q.landed_cost_per_package })) };
    action.execute({ items: [{ case: edited, baseline_quote_id: "A" }] });
  };

  return (
    <div className="grid gap-8 lg:grid-cols-[260px_1fr]">
      <aside>
        <p className="eyebrow mb-2">Review queue</p>
        <ul className="divide-y divide-rule border-y border-rule">
          {cases.map((x) => {
            const r = reviewById(x.id);
            const attention = r.action !== "compare_quote";
            return (
              <li key={x.id}>
                <Link
                  to="/purchasing/review"
                  search={{ case: x.id }}
                  className={cn("block border-l-2 px-3 py-2.5 hover:bg-ledger", x.id === id ? "border-primary bg-ledger" : "border-transparent")}
                  aria-current={x.id === id ? "page" : undefined}
                >
                  <span className="flex items-baseline justify-between gap-2">
                    <span className="font-semibold">{x.name}</span>
                    <span className="text-xs text-muted-foreground">{x.slot.split(" · ")[0]}</span>
                  </span>
                  <span className={cn("text-xs", attention ? "text-caution" : "text-muted-foreground")}>
                    {attention ? "Price needs attention" : `${usd(r.modeled_purchase_cash_difference)} modeled difference`}
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      </aside>

      <div>
        <PageHeader
          eyebrow={`${c.id} · ${c.hcpcs} · NDC ${c.case.ndc}`}
          title={`${c.name} (${c.generic})`}
          actions={<Button variant="secondary" onClick={() => downloadJson(`review-${id}.json`, item)}>Export review JSON</Button>}
        >
          {c.slot} · {c.suite} · {c.case.billable_units} billable units, {c.case.units_per_package} per package
        </PageHeader>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-2">
          <Provenance live={!!live} />
          <Status tone={item.action === "compare_quote" ? "ok" : "warn"}>{ACTION_LABEL[item.action] ?? item.action}</Status>
        </div>

        <dl className="mt-4 grid gap-6 border-b border-rule pb-6 sm:grid-cols-3">
          <div>
            <dt className="text-sm text-muted-foreground">Supportable package ceiling</dt>
            <dd className="display num text-3xl">{usd(item.max_landed_cost_per_package)}</dd>
            <dd className="text-xs text-muted-foreground">Landed, incl. financing; downside floor $0</dd>
          </div>
          <div>
            <dt className="text-sm text-muted-foreground">Modeled purchase difference</dt>
            <dd className="display num text-3xl text-primary">{usd(item.modeled_purchase_cash_difference)}</dd>
            <dd className="text-xs text-muted-foreground">
              {item.candidate_quote_id ? `Quote A → ${item.candidate_quote_id}` : "No eligible alternative"}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-muted-foreground">Verified realized savings</dt>
            <dd className="display num text-3xl">{usd(item.verified_realized_savings)}</dd>
            <dd className="text-xs text-muted-foreground">Recorded under Payments after invoicing</dd>
          </div>
        </dl>

        <h2 className="display mt-8 text-xl">Quotes</h2>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full min-w-[640px] text-sm">
            <thead>
              <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
                <th className="py-2 font-medium">Quote</th>
                <th className="py-2 font-medium">Landed / package</th>
                <th className="py-2 text-right font-medium">Purchase cash</th>
                <th className="py-2 text-right font-medium">Downside contribution</th>
                <th className="py-2 pl-4 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {report.quotes.map((q: any) => (
                <tr key={q.quote_id} className="border-b border-rule align-top">
                  <td className="py-3">
                    <span className="font-semibold">{q.quote_id}</span> · {q.supplier}
                  </td>
                  <td className="py-2">
                    <input
                      aria-label={`Landed cost per package, quote ${q.quote_id}`}
                      className="field w-28"
                      inputMode="decimal"
                      value={prices[q.quote_id] ?? ""}
                      onChange={(e) => setPrices((p) => ({ ...p, [q.quote_id]: e.target.value }))}
                    />
                  </td>
                  <td className="py-3 text-right">
                    <Money v={q.purchase_cash} />
                  </td>
                  <td className="py-3 text-right">
                    <Money v={q.downside_economic_contribution} />
                  </td>
                  <td className="py-3 pl-4">
                    {q.eligible ? <Status tone="ok">Eligible</Status> : <Status tone="warn">{q.reasons.map(reason).join("; ")}</Status>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <EngineButton busy={action.busy} onClick={run}>
            {changed ? "Re-run review with edited prices" : "Re-run review"}
          </EngineButton>
          {changed && <span className="text-xs text-caution">Prices edited — figures above reflect the last run.</span>}
        </div>
        <EngineError error={action.error} />
        <p className="mt-6 text-sm text-muted-foreground">
          No purchase is placed from this screen. To record an executed order, use{" "}
          <Link to="/payments" className="text-primary underline">
            Payments → invoice evidence
          </Link>
          .
        </p>
        <Assumptions items={[report.purchase_price_limit.scope, item.value_basis, item.verification_requirement]}>
          <p className="mt-2">
            Net collectible per unit {report.assumptions.net_collectible_per_unit} (downside {report.assumptions.downside_net_collectible_per_unit}); capital days{" "}
            {report.assumptions.base_capital_days}/{report.assumptions.downside_capital_days}; annual cost of capital {report.assumptions.annual_cost_of_capital}.
          </p>
        </Assumptions>
      </div>
    </div>
  );
}


