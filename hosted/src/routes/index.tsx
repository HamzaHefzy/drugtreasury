import { createFileRoute, Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";
import { Money, Section } from "@/components/desk";
import { bootstrap, caseById, comparable, needsAttention, review, reviewItems, usd } from "@/lib/data";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Today · DrugTreasury Practice Desk" },
      { name: "description", content: "Today's infusion purchasing exceptions, package ceilings and modeled purchase differences." },
      { property: "og:title", content: "Today · DrugTreasury Practice Desk" },
      { property: "og:description", content: "Infusion purchasing exceptions and modeled purchase differences for the week." },
    ],
  }),
  component: Today,
});

function bestQuote(item: any) {
  const c = caseById(item.case_id)!;
  const id = item.report.best_obtainable_quote_id;
  return c.case.quotes.find((q: any) => q.quote_id === id);
}

function Today() {
  return (
    <div>
      <div className="grid gap-8 border-b border-rule pb-8 md:grid-cols-[1.4fr_1fr] md:items-end">
        <div>
          <p className="eyebrow mb-2">Purchasing desk · decision date {bootstrap.cases[0].case.decision_date}</p>
          <h1 className="display text-3xl md:text-[2.6rem]">
            {reviewItems.length} infusions selected. {needsAttention.length} prices need attention before ordering.
          </h1>
        </div>
        <dl className="grid grid-cols-2 gap-x-6 border-l-0 md:border-l md:border-rule md:pl-8">
          <div>
            <dt className="text-sm text-muted-foreground">Modeled purchase difference</dt>
            <dd className="display num mt-1 text-3xl text-primary">{usd(review.modeled_purchase_cash_difference)}</dd>
            <dd className="text-xs text-muted-foreground">Whole packages, {review.quote_comparisons} comparable alternatives</dd>
          </div>
          <div>
            <dt className="text-sm text-muted-foreground">Verified realized savings</dt>
            <dd className="display num mt-1 text-3xl">{usd(review.verified_realized_savings)}</dd>
            <dd className="text-xs text-muted-foreground">Needs executed orders and matched invoices</dd>
          </div>
        </dl>
      </div>

      <Section title="Prices needing attention" aside={<span className="text-sm text-muted-foreground">No quote clears the downside floor</span>}>
        <ul className="divide-y divide-rule border-b border-rule">
          {needsAttention.map((item) => {
            const c = caseById(item.case_id)!;
            const q = bestQuote(item);
            return (
              <li key={item.case_id} className="grid gap-2 py-4 md:grid-cols-[1.3fr_1fr_1fr_auto] md:items-center md:gap-6">
                <div>
                  <p className="font-semibold">
                    {c.name} <span className="font-normal text-muted-foreground">· {c.generic}</span>
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {c.id} · {c.slot} · {c.suite}
                  </p>
                </div>
                <div className="text-sm">
                  <span className="block text-xs text-muted-foreground">Supportable package ceiling</span>
                  <Money v={item.max_landed_cost_per_package} className="font-semibold" />
                </div>
                <div className="text-sm">
                  <span className="block text-xs text-muted-foreground">Best quote ({q?.supplier})</span>
                  <Money v={q?.landed_cost_per_package} /> <span className="text-xs text-caution">above ceiling</span>
                </div>
                <Link to="/purchasing/review" search={{ case: item.case_id }} className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
                  Open review <ArrowRight className="h-4 w-4" />
                </Link>
              </li>
            );
          })}
        </ul>
      </Section>

      <Section title="Comparable alternatives" aside={<span className="text-sm text-muted-foreground">Same NDC, baseline quote A</span>}>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] text-sm">
            <thead>
              <tr className="border-b border-rule-strong text-left text-xs text-muted-foreground">
                <th className="py-2 font-medium">Infusion</th>
                <th className="py-2 text-right font-medium">Baseline cash</th>
                <th className="py-2 text-right font-medium">Alternative cash</th>
                <th className="py-2 text-right font-medium">Modeled difference</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {comparable.map((item) => {
                const c = caseById(item.case_id)!;
                return (
                  <tr key={item.case_id} className="border-b border-rule">
                    <td className="py-3">
                      <span className="font-semibold">{c.name}</span> <span className="text-muted-foreground">· {c.slot}</span>
                    </td>
                    <td className="py-3 text-right">
                      <Money v={item.baseline_purchase_cash} />
                    </td>
                    <td className="py-3 text-right">
                      <Money v={item.candidate_purchase_cash} />
                    </td>
                    <td className="py-3 text-right font-semibold text-primary">
                      <Money v={item.modeled_purchase_cash_difference} />
                    </td>
                    <td className="py-3 pl-4 text-right">
                      <Link to="/purchasing/review" search={{ case: item.case_id }} className="font-medium text-primary hover:underline">
                        Open review
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
            <tfoot>
              <tr>
                <td className="py-3 font-semibold">Total across {review.quote_comparisons}</td>
                <td />
                <td />
                <td className="py-3 text-right font-semibold">
                  <Money v={review.modeled_purchase_cash_difference} />
                </td>
                <td />
              </tr>
            </tfoot>
          </table>
        </div>
        <p className="mt-3 max-w-3xl text-xs text-muted-foreground">{reviewItems[0].value_basis}</p>
      </Section>

      <div className="mt-12 grid gap-6 border-t border-rule pt-6 text-sm md:grid-cols-3">
        <Link to="/purchasing/cash" className="group">
          <p className="font-semibold group-hover:underline">Check the batch against cash</p>
          <p className="text-muted-foreground">Dated payment terms, reserve and capital limit.</p>
        </Link>
        <Link to="/treatment-economics" className="group">
          <p className="font-semibold group-hover:underline">Estimate a full treatment</p>
          <p className="text-muted-foreground">Staff time, supplies, overhead and downside profit.</p>
        </Link>
        <Link to="/research/benchmarks" className="group">
          <p className="font-semibold group-hover:underline">Public CMS benchmarks</p>
          <p className="text-muted-foreground">Quarterly payment limits and forecasting research.</p>
        </Link>
      </div>
    </div>
  );
}

