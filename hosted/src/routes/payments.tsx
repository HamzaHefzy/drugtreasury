import { createFileRoute } from "@tanstack/react-router";
import { Assumptions, Button, EngineButton, EngineError, Field, Line, Money, PageHeader, Provenance, Section, Status } from "@/components/desk";
import { bootstrap, caseById, cases, downloadJson, reviewById } from "@/lib/data";
import { useDraft } from "@/lib/draft";
import { useEngineAction } from "@/lib/engine";

export const Route = createFileRoute("/payments")({
  head: () => ({
    meta: [
      { title: "Payments · DrugTreasury Practice Desk" },
      { name: "description", content: "Balance a remittance line and record invoice evidence against a purchase review." },
      { property: "og:title", content: "Payments · DrugTreasury" },
      { property: "og:description", content: "Remittance balancing and invoice evidence worksheets." },
    ],
  }),
  component: Payments,
});

const rem = bootstrap.remittance_evidence;
const PAY = { charge: rem.charge, payer_reported_cash: rem.paid, patient_reported_cash: "0", remaining_receivable: "200", contractual_adjustment: "500", drug_cost: bootstrap.reconciliation.cost };
const INV = {
  caseId: "DT-1042",
  baseline_recorded_at: "2026-10-05T09:00:00Z",
  review_recorded_at: "2026-10-05T10:00:00Z",
  ordered_on: "2026-10-06",
  invoiced_on: "2026-10-08",
  invoice_reference: "FICTIONAL-INV-0001",
  packages: "10",
  all_in_invoice_total: "450",
  confirmed_credits: "0",
  lost_baseline_rebates: "0",
  extra_staff_minutes: "15",
  loaded_hourly_cost: "40",
  rebates_and_fees_final: false,
};

function Payments() {
  const [p, setP, resetP] = useDraft("payment", PAY);
  const [inv, setInv, resetInv] = useDraft("invoice", INV);
  const pay = useEngineAction<any>("payment");
  const out = useEngineAction<any>("outcome");
  const c = caseById(inv.caseId) ?? cases[0]!;

  const pf = (k: keyof typeof PAY, label: string, hint?: string | undefined) => (
    <Field label={label} hint={hint}>
      <input className="field" inputMode="decimal" value={p[k]} onChange={(e) => setP({ ...p, [k]: e.target.value })} />
    </Field>
  );
  const iff = (k: keyof typeof INV, label: string, type = "text") => (
    <Field label={label}>
      <input className="field" type={type} value={inv[k] as string} onChange={(e) => setInv({ ...inv, [k]: e.target.value })} />
    </Field>
  );

  return (
    <div>
      <PageHeader title="Payments">Balance what a payer reported against the charge, and record invoice evidence for an executed order. Nothing here posts to a ledger or bank.</PageHeader>

      <Section title="Remittance balance">
        <div className="grid gap-8 lg:grid-cols-[minmax(0,380px)_1fr]">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              pay.execute(p);
            }}
          >
            <p className="text-xs text-muted-foreground">
              Prefilled from example line {rem.line_id} ({rem.hcpcs}, service {rem.service_date}): adjustments {rem.adjustments.map((x: any) => `${x.group}-${x.reason} $${x.amount}`).join(", ")}.
            </p>
            <div className="grid grid-cols-2 gap-3">
              {pf("charge", "Charge")}
              {pf("payer_reported_cash", "Payer cash")}
              {pf("patient_reported_cash", "Patient cash")}
              {pf("remaining_receivable", "Remaining receivable")}
              {pf("contractual_adjustment", "Contractual adjustment")}
              {pf("drug_cost", "Drug cost")}
            </div>
            <div className="flex gap-3">
              <EngineButton busy={pay.busy} type="submit">
                Balance line
              </EngineButton>
              <Button type="button" variant="quiet" onClick={resetP}>
                Reset
              </Button>
            </div>
            <EngineError error={pay.error} />
          </form>
          <div>
            {pay.result ? (
              <>
                <div className="flex items-center justify-between">
                  <Provenance live />
                  <Status tone={pay.result.balanced ? "ok" : "warn"}>{pay.result.balanced ? "Balanced" : "Manual review"}</Status>
                </div>
                <div className="mt-2">
                  <Line label="Charge">
                    <Money v={pay.result.charge} />
                  </Line>
                  <Line label="Reported cash (payer + patient)">
                    <Money v={pay.result.reported_cash} />
                  </Line>
                  <Line label="Remaining receivable">
                    <Money v={pay.result.remaining_receivable} />
                  </Line>
                  <Line label="Contractual adjustment">
                    <Money v={pay.result.contractual_adjustment} />
                  </Line>
                  <Line label="Imbalance" strong>
                    <Money v={pay.result.imbalance} />
                  </Line>
                  <Line label="Reported cash less drug cost">
                    <Money v={pay.result.reported_cash_less_drug_cost} />
                  </Line>
                  <Line label="Bank confirmed">{pay.result.bank_confirmed ? "Yes" : "No"}</Line>
                </div>
                <p className="mt-3 text-xs text-muted-foreground">{pay.result.boundary}</p>
                <Button variant="secondary" className="mt-3" onClick={() => downloadJson("remittance-balance.json", { input: p, result: pay.result })}>
                  Export JSON
                </Button>
              </>
            ) : (
              <p className="border-l-2 border-rule-strong pl-4 text-sm text-muted-foreground">Balance the line to see the engine's worksheet.</p>
            )}
          </div>
        </div>
      </Section>

      <Section title="Invoice evidence">
        <div className="grid gap-8 lg:grid-cols-[minmax(0,420px)_1fr]">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              const { caseId, ...o } = inv;
              out.execute({ case: c.case, baseline_quote_id: "A", outcome: { ...o, ndc: c.case.ndc, baseline_was_intended: true } });
            }}
          >
            <Field label="Infusion reviewed">
              <select className="field" value={inv.caseId} onChange={(e) => setInv({ ...inv, caseId: e.target.value })}>
                {cases.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name} · {x.id}
                  </option>
                ))}
              </select>
            </Field>
            <p className="text-xs text-muted-foreground">
              Baseline quote A purchase cash: {reviewById(c.id).baseline_purchase_cash}. The intended baseline must be recorded before the review.
            </p>
            <div className="grid grid-cols-2 gap-3">
              {iff("baseline_recorded_at", "Baseline recorded (UTC)")}
              {iff("review_recorded_at", "Review recorded (UTC)")}
              {iff("ordered_on", "Ordered on", "date")}
              {iff("invoiced_on", "Invoiced on", "date")}
              {iff("invoice_reference", "Invoice reference")}
              {iff("packages", "Packages invoiced")}
              {iff("all_in_invoice_total", "All-in invoice total")}
              {iff("confirmed_credits", "Confirmed credits")}
              {iff("lost_baseline_rebates", "Lost baseline rebates")}
              {iff("extra_staff_minutes", "Extra staff minutes")}
              {iff("loaded_hourly_cost", "Loaded hourly rate")}
            </div>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 accent-primary" checked={inv.rebates_and_fees_final} onChange={(e) => setInv({ ...inv, rebates_and_fees_final: e.target.checked })} />
              Rebates and fees are final
            </label>
            <div className="flex gap-3">
              <EngineButton busy={out.busy} type="submit">
                Record evidence
              </EngineButton>
              <Button type="button" variant="quiet" onClick={resetInv}>
                Reset
              </Button>
            </div>
            <EngineError error={out.error} />
          </form>
          <div>
            {out.result ? (
              <>
                <div className="flex items-center justify-between">
                  <Provenance live />
                  <Status tone={out.result.state === "recorded_final" ? "ok" : "warn"}>{out.result.state === "recorded_final" ? "Recorded, final" : "Provisional"}</Status>
                </div>
                <div className="mt-2">
                  <Line label="Comparable baseline cash">
                    <Money v={out.result.comparable_baseline_cash} />
                  </Line>
                  <Line label="Actual net cost">
                    <Money v={out.result.actual_net_cost} />
                  </Line>
                  <Line label="Purchase cost difference">
                    <Money v={out.result.purchase_cost_difference} />
                  </Line>
                  <Line label="Incremental staff cost">
                    <Money v={out.result.incremental_staff_cost} />
                  </Line>
                  <Line label="Net recorded benefit" strong>
                    <Money v={out.result.net_recorded_benefit} />
                  </Line>
                  <Line label="Verified by system">{out.result.verified_by_system ? "Yes" : "No — needs human verification"}</Line>
                </div>
                <p className="mt-3 text-xs text-muted-foreground">{out.result.boundary}</p>
                <Button variant="secondary" className="mt-3" onClick={() => downloadJson(`invoice-evidence-${out.result.case_id}.json`, out.result)}>
                  Export JSON
                </Button>
              </>
            ) : (
              <p className="border-l-2 border-rule-strong pl-4 text-sm text-muted-foreground">
                Example inputs are fictional. A recorded benefit is entered-evidence arithmetic, not verified savings; Today continues to show $0.00 verified.
              </p>
            )}
          </div>
        </div>
        <Assumptions items={["Invoice quantity must match the reviewed package count.", "Ordered date must fall between decision and service dates.", "Receivables and contractual adjustments are never counted as savings."]} />
      </Section>
    </div>
  );
}

