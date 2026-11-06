import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { supabase } from "@/integrations/supabase/client";
import { PYTHON_EXAMPLE_URL, useWorkspace } from "@/lib/workspace";
import { ClinicNextStep } from "@/components/clinic-next-step";
import { Alert, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/")({
  head: () => ({
    meta: [
      { title: "Overview — DrugTreasury workspace" },
      { name: "description", content: "Your clinic's saved financial records and import history." },
      { property: "og:title", content: "Overview — DrugTreasury workspace" },
      { property: "og:description", content: "Clinic overview in the DrugTreasury workspace." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: Overview,
});

async function count(
  table: "financial_records" | "financial_imports",
  clinicId: string,
  filter?: [string, string],
) {
  let q = supabase
    .from(table)
    .select("*", { count: "exact", head: true })
    .eq("clinic_id", clinicId);
  if (filter) q = q.eq(filter[0], filter[1]);
  const { count: n, error } = await q;
  if (error) throw error;
  return n ?? 0;
}

function Overview() {
  const { clinic, clinics, loading } = useWorkspace();
  const stats = useQuery({
    enabled: !!clinic,
    queryKey: ["overview", clinic?.id],
    queryFn: async () => {
      const id = clinic!.id;
      const [
        cases,
        quotes,
        outcomes,
        invoices,
        underpayments,
        rebates,
        staged,
        committed,
        rejected,
        audit,
      ] = await Promise.all([
        count("financial_records", id, ["kind", "cases"]),
        count("financial_records", id, ["kind", "quotes"]),
        count("financial_records", id, ["kind", "outcomes"]),
        count("financial_records", id, ["kind", "invoice"]),
        count("financial_records", id, ["kind", "underpayments"]),
        count("financial_records", id, ["kind", "rebates"]),
        count("financial_imports", id, ["status", "staged"]),
        count("financial_imports", id, ["status", "committed"]),
        count("financial_imports", id, ["status", "rejected"]),
        supabase
          .from("audit_events")
          .select("id, action, created_at")
          .eq("clinic_id", id)
          .order("created_at", { ascending: false })
          .limit(8),
      ]);
      if (audit.error) throw audit.error;
      return {
        cases,
        quotes,
        outcomes,
        invoices,
        underpayments,
        rebates,
        staged,
        committed,
        rejected,
        audit: audit.data,
      };
    },
  });

  if (loading) return <p className="text-muted-foreground">Loading your clinics…</p>;
  if (!clinics.length)
    return (
      <div className="max-w-xl">
        <WsHeading eyebrow="Welcome" title="Set up your first clinic">
          You are signed in but not a member of any clinic yet. Create one to start saving records;
          you will be its owner.
        </WsHeading>
        <Link
          to="/app/onboarding"
          className="inline-flex rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground"
        >
          Create a clinic
        </Link>
      </div>
    );

  const s = stats.data;
  const records = [
    ["Cases", s?.cases],
    ["Supplier quotes", s?.quotes],
    ["Collection outcomes", s?.outcomes],
    ["Invoices", s?.invoices],
    ["Underpayment records", s?.underpayments],
    ["Rebate records", s?.rebates],
  ] as const;
  return (
    <div>
      <WsHeading
        eyebrow={`${clinic!.role === "owner" ? "Owner" : "Member"} · ${clinic!.state_code ?? "No state set"}`}
        title={clinic!.name}
      />
      {stats.error && <Alert>Could not load your clinic overview. {(stats.error as Error).message}<div className="mt-3"><WsButton variant="quiet" onClick={() => stats.refetch()}>Try again</WsButton></div></Alert>}
      {stats.isPending && <p role="status" className="mb-6 text-sm text-muted-foreground">Loading clinic records and recent activity…</p>}
      {s && <ClinicNextStep staged={s.staged} committed={s.committed} />}
      <div className="grid gap-10 lg:grid-cols-[1fr_340px]">
        <section aria-labelledby="saved-h">
          <h2 id="saved-h" className="eyebrow mb-3">
            Saved records
          </h2>
          <dl className="divide-y divide-rule border-y border-rule">
            {records.map(([label, n]) => (
              <div key={label} className="flex items-baseline justify-between py-3">
                <dt>{label}</dt>
                <dd className="num text-lg font-medium">{n ?? (stats.error ? "Unavailable" : "…")}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-sm text-muted-foreground">
            Imports: {s?.committed ?? "…"} committed · {s?.staged ?? "…"} awaiting review ·{" "}
            {s?.rejected ?? "…"} rejected.{" "}
            <Link to="/app/imports" className="text-primary underline">
              Import history
            </Link>
          </p>

          <div className="mt-10 border-l-2 border-caution pl-5">
            <h2 className="text-lg font-semibold">Review committed evidence</h2>
            <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
              Canonical records are validated inputs. This overview reports record counts only; open
              financial reviews for saved Python decisions, evidence checks and pending items.
              This overview shows record counts; financial results appear in the reviews. Fictional example pages do not supply these counts.
            </p>
            <p className="mt-3 text-sm">
              <Link to="/app/financial-reviews" className="text-primary underline">
                Open financial reviews
              </Link>
            </p>
            <p className="mt-3 text-sm">
              <a href={PYTHON_EXAMPLE_URL} className="text-primary underline">
                See the live Python engine on fictional example data
              </a>
            </p>
          </div>
        </section>
        <aside aria-labelledby="activity-h">
          <h2 id="activity-h" className="eyebrow mb-3">
            Recent activity
          </h2>
          {s?.audit.length ? (
            <ol className="space-y-2 text-sm">
              {s.audit.map((a) => (
                <li key={a.id} className="border-b border-rule pb-2">
                  <span className="block">{a.action.replaceAll("_", " ")}</span>
                  <span className="text-xs text-muted-foreground">{fmtDate(a.created_at)}</span>
                </li>
              ))}
            </ol>
          ) : (
            <p className="text-sm text-muted-foreground">{s ? "No activity yet." : "…"}</p>
          )}
        </aside>
      </div>
    </div>
  );
}
