import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useWorkspace, KIND_LABEL } from "@/lib/workspace";
import { useEngine } from "@/lib/engine";
import {
  runAndSaveReview,
  object,
  list,
  text,
  type FinancialRecord,
  type FinancialSnapshot,
} from "@/lib/financial-reviews";
import type { Json } from "@/integrations/supabase/types";
import { Alert, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/financial-reviews")({
  head: () => ({
    meta: [
      { title: "Financial reviews — DrugTreasury workspace" },
      { name: "robots", content: "noindex" },
    ],
  }),
  component: FinancialReviews,
});

/** Reject a changing/partial scan rather than silently analyze a subset of clinic records. */
export async function loadFinancialRecords(clinicId: string): Promise<FinancialRecord[]> {
  const rows: FinancialRecord[] = [];
  let expected: number | null = null;
  const keys = new Set<string>();
  for (let start = 0; ; start += 1000) {
    const { data, count, error } = await supabase
      .from("financial_records")
      .select("kind,payload,import_id,record_key", { count: "exact" })
      .eq("clinic_id", clinicId)
      .order("kind")
      .order("record_key")
      .range(start, start + 999);
    if (error) throw error;
    if (count === null || (expected !== null && count !== expected))
      throw new Error("Clinic records changed while loading. Run the review again.");
    if (count > 5000)
      throw new Error("This clinic has more than 5000 records. No partial review was run.");
    expected = count;
    for (const row of data ?? []) {
      const key = JSON.stringify([row.kind, row.record_key]);
      if (keys.has(key))
        throw new Error("Clinic records changed while loading. Run the review again.");
      keys.add(key);
      rows.push({ kind: row.kind, payload: row.payload, import_id: row.import_id });
    }
    if (rows.length === expected) return rows;
    if (!data?.length || rows.length > expected || rows.length > 5000)
      throw new Error(
        "The complete clinic source set could not be loaded. No partial review was run.",
      );
  }
}

function FinancialReviews() {
  const { clinic } = useWorkspace();
  const engine = useEngine();
  const qc = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  useEffect(() => {
    setSelected(null);
    setMessage(null);
  }, [clinic?.id]);
  const history = useQuery({
    enabled: !!clinic,
    queryKey: ["financial-reviews", clinic?.id],
    queryFn: async () => {
      const { data, error } = await supabase
        .from("financial_reviews")
        .select("id,created_at,engine_version,externally_verified")
        .eq("clinic_id", clinic!.id)
        .order("created_at", { ascending: false })
        .limit(100);
      if (error) throw error;
      return data;
    },
  });
  const activeId = selected ?? history.data?.[0]?.id;
  const saved = useQuery({
    enabled: !!clinic && !!activeId,
    queryKey: ["financial-review", clinic?.id, activeId],
    queryFn: async () => {
      const { data, error } = await supabase
        .from("financial_reviews")
        .select("*")
        .eq("clinic_id", clinic!.id)
        .eq("id", activeId!)
        .maybeSingle();
      if (error) throw error;
      return data;
    },
  });

  async function runReview() {
    if (!clinic || engine.status !== "ready") return;
    setBusy(true);
    setMessage(null);
    const clinicId = clinic.id;
    try {
      const records = await loadFinancialRecords(clinicId);
      const id = await runAndSaveReview({
        clinicId,
        records,
        run: (input) => engine.run<FinancialSnapshot>("clinic-financial-review", input),
        loadManifest: async () => {
          const response = await fetch("/engine-manifest.json", { cache: "no-store" });
          if (!response.ok) throw new Error("The engine manifest could not be loaded.");
          return new Uint8Array(await response.arrayBuffer());
        },
        save: async (args) => {
          const { data, error } = await supabase.rpc("save_financial_review", args);
          if (error) throw error;
          if (!data) throw new Error("No saved review identifier was returned.");
          return data;
        },
      });
      setSelected(id);
      setMessage("The financial review was saved. Its source evidence remains unverified.");
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["financial-reviews", clinicId] }),
        qc.invalidateQueries({ queryKey: ["financial-review", clinicId] }),
        qc.invalidateQueries({ queryKey: ["overview", clinicId] }),
      ]);
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "The review could not be saved. Check the source records and retry.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (!clinic) return <p>Create or select a clinic before running a review.</p>;
  const review = saved.data;
  return (
    <div>
      <WsHeading eyebrow={clinic.name} title="Financial reviews">
        Review this clinic's committed financial records and retain the results with
        source references. Results are modeled findings from entered evidence, not verified savings,
        recovery or a direction to order.
      </WsHeading>
      <div className="mb-8 space-y-3">
        <WsButton disabled={busy || engine.status !== "ready"} onClick={runReview}>
          {busy ? "Running and saving…" : "Run and save financial review"}
        </WsButton>
        {engine.status !== "ready" && (
          <Alert tone="info">
            {engine.status === "failed"
              ? "Calculations could not start. Refresh to retry."
              : "Loading the Python financial engine…"}
          </Alert>
        )}
        {message && <Alert tone="info">{message}</Alert>}
        <p className="text-sm text-muted-foreground">
          Import and commit cases, then quotes, then outcomes. Invoice, contract-payment and rebate
          evidence use their own committed source documents. No patient names or clinical notes
          belong here.
        </p>
      </div>
      {review && <p className="mb-6 text-sm"><Link to="/app/actions" search={{ review: review.id }} className="text-primary underline">Create a follow-up action from this saved review</Link><span className="block mt-1 text-muted-foreground">Record a finding key, assign a clinic member and retain the resolution evidence. Closing an action does not verify recovery.</span></p>}
      {history.error && <Alert>Could not load reviews: {(history.error as Error).message}</Alert>}
      <div className="grid gap-8 lg:grid-cols-[250px_1fr]">
        <aside>
          <h2 className="eyebrow mb-3">Saved reviews · latest 100</h2>
          {history.isLoading && <p>Loading reviews…</p>}
          {history.data?.length === 0 && (
            <p className="text-sm text-muted-foreground">No saved financial reviews yet.</p>
          )}
          <ol className="space-y-3">
            {history.data?.map((item) => (
              <li key={item.id}>
                <button
                  className={`text-left text-sm underline ${item.id === activeId ? "font-semibold text-primary" : "text-muted-foreground"}`}
                  onClick={() => setSelected(item.id)}
                >
                  {fmtDate(item.created_at)}
                  <span className="block text-xs">{item.engine_version} · unverified</span>
                </button>
              </li>
            ))}
          </ol>
        </aside>
        <section aria-label="Saved financial review">
          {saved.isLoading && activeId && <p>Loading the saved snapshot…</p>}
          {saved.error && (
            <Alert>Could not load this review: {(saved.error as Error).message}</Alert>
          )}
          {review && (
            <>
              <h2 className="display text-xl">Review from {fmtDate(review.created_at)}</h2>
              <p className="my-3 text-sm text-muted-foreground">
                Saved Python results · entered sources are not independently verified. A new review
                is required after additional evidence is committed. Hosted task assignment is not
                connected.
              </p>
              <ReviewSnapshot snapshot={review.snapshot} />
              <details className="mt-8 border-t border-rule pt-4">
                <summary className="cursor-pointer text-sm font-medium">
                  Source evidence and reproducibility
                </summary>
                <dl className="mt-3 space-y-2 break-all text-xs">
                  <div>Engine version: {review.engine_version}</div>
                  <div>Input SHA-256: {review.input_sha256}</div>
                  <div>Engine manifest SHA-256: {review.engine_manifest_sha256}</div>
                  <div>Review ID: {review.id}</div>
                </dl>
                <ul className="mt-3 space-y-2 text-sm">
                  {review.source_import_ids.map((id) => (
                    <li key={id}>
                      <Link
                        to="/app/review/$importId"
                        params={{ importId: id }}
                        className="text-primary underline"
                      >
                        Source import {id}
                      </Link>
                    </li>
                  ))}
                </ul>
                <pre className="mt-4 max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">
                  {JSON.stringify(review.snapshot, null, 2)}
                </pre>
              </details>
            </>
          )}
        </section>
      </div>
    </div>
  );
}

export function ReviewSnapshot({ snapshot }: { snapshot: Json }) {
  const report = object(snapshot);
  const decisions = list(report["decisions"]);
  const pending = list(report["pending"]);
  const audits = list(report["audits"]);
  return (
    <div className="space-y-8">
      <section>
        <h3 className="eyebrow mb-3">Purchase findings</h3>
        {!decisions.length && (
          <p className="text-sm text-muted-foreground">
            No purchase decisions are available in this saved review.
          </p>
        )}
        {decisions.map((value, index) => {
          const decision = object(value);
          return (
            <article key={index} className="mb-4 rounded-md border border-rule p-4">
              <h4 className="font-medium">Case {text(decision["case_id"])}</h4>
              <p className="my-2 text-sm">
                {text(decision["decision"]).replaceAll("_", " ")} · Suggested quote:{" "}
                {text(decision["recommended_quote_id"])}
              </p>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr>
                      <th className="pr-3">Quote</th>
                      <th className="pr-3">Eligibility</th>
                      <th className="pr-3">Purchase cash (USD)</th>
                      <th>Downside drug contribution (USD)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {list(decision["quotes"]).map((row, quoteIndex) => {
                      const quote = object(row);
                      return (
                        <tr key={quoteIndex} className="border-t border-rule">
                          <td className="py-2 pr-3">{text(quote["quote_id"])}</td>
                          <td className="pr-3">
                            {quote["eligible"] === true ? "Eligible" : "Blocked"}
                            {list(quote["reasons"]).length > 0 && (
                              <span className="block text-xs">
                                {list(quote["reasons"]).map(text).join(", ").replaceAll("_", " ")}
                              </span>
                            )}
                          </td>
                          <td className="pr-3 num">{text(quote["purchase_cash"])}</td>
                          <td className="num">{text(quote["downside_contribution"])}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </article>
          );
        })}
      </section>
      <section>
        <h3 className="eyebrow mb-3">Pending evidence</h3>
        {!pending.length ? (
          <p className="text-sm text-muted-foreground">No pending items reported by this review.</p>
        ) : (
          <ul className="space-y-2 text-sm">
            {pending.map((item, index) => {
              const row = object(item);
              return (
                <li key={index}>
                  Case {text(row["case_id"])}: {text(row["reason"]).replaceAll("_", " ")}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      <section>
        <h3 className="eyebrow mb-3">Financial evidence checks</h3>
        {!audits.length && (
          <p className="text-sm text-muted-foreground">
            No invoice, contract-payment or rebate reports in this snapshot.
          </p>
        )}
        {audits.map((item, index) => {
          const audit = object(item);
          return (
            <details
              key={index}
              className="mb-3 rounded-md border border-rule p-4"
              open={audits.length === 1}
            >
              <summary className="cursor-pointer text-sm font-medium">
                {KIND_LABEL[text(audit["kind"])] ?? text(audit["kind"])} · entered evidence
              </summary>
              <p className="mt-2 break-all text-xs">Source import: {text(audit["import_id"])}</p>
              <AuditAmounts value={audit["result"]} />
              <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">
                {JSON.stringify(audit["result"], null, 2)}
              </pre>
            </details>
          );
        })}
      </section>
      {report["outcome_validation"] != null && (
        <section>
          <h3 className="eyebrow mb-3">Completed outcome comparison</h3>
          <p className="mb-3 text-sm text-muted-foreground">
            Caller-entered completed outcomes; not independently verified cash recovery.
          </p>
          <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">
            {JSON.stringify(report["outcome_validation"], null, 2)}
          </pre>
        </section>
      )}
    </div>
  );
}

function AuditAmounts({ value }: { value: Json | undefined }) {
  const result = object(value);
  const totals = object(result["totals"]);
  const labels: [string, string][] = [
    ["expected_all_in_cost", "Expected invoice cost"],
    ["invoiced_all_in_cost", "Entered invoice cost"],
    ["remaining_potential_overcharge", "Remaining potential invoice discrepancy"],
    ["potential_underpayment", "Potential contract-payment shortfall"],
    ["documented_allowed_increase", "Documented allowed increase"],
    ["potential_earned_amount", "Potential earned rebate"],
    ["documented_claimed_amount", "Documented rebate claimed"],
    ["documented_issued_amount", "Documented rebate issued"],
    ["entered_received_amount", "Entered rebate received · bank unconfirmed"],
  ];
  return (
    <dl className="my-3 divide-y divide-rule text-sm">
      {labels.map(([key, label]) => {
        const amount = result[key] ?? totals[key];
        return typeof amount === "string" ? (
          <div key={key} className="flex justify-between gap-4 py-2">
            <dt>{label}</dt>
            <dd className="num">{amount}</dd>
          </div>
        ) : null;
      })}
    </dl>
  );
}
