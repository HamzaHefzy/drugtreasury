import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { supabase } from "@/integrations/supabase/client";

/** The existing Python example portal (synthetic data) on the live Site. */
export const PYTHON_EXAMPLE_URL =
  "https://drugtreasury-marginguard.hz321.chatgpt.site/demo.html#dashboard";
export const MAX_SOURCE_BYTES = 1048576;

export type Clinic = { id: string; name: string; state_code: string | null; role: string };

type Ctx = {
  userId: string;
  email: string;
  clinics: Clinic[];
  loading: boolean;
  clinic: Clinic | null;
  selectClinic: (id: string) => void;
};
const WorkspaceCtx = createContext<Ctx | null>(null);
const KEY = "dt.selectedClinic";

export function WorkspaceProvider({
  userId,
  email,
  children,
}: {
  userId: string;
  email: string;
  children: ReactNode;
}) {
  const q = useQuery({
    queryKey: ["clinics", userId],
    queryFn: async () => {
      const { data, error } = await supabase
        .from("clinic_members")
        .select("role, clinics(id, name, state_code)")
        .eq("user_id", userId)
        .order("created_at");
      if (error) throw error;
      return (data ?? [])
        .filter((m) => m.clinics)
        .map((m) => ({
          ...(m.clinics as { id: string; name: string; state_code: string | null }),
          role: m.role,
        }));
    },
  });
  const [selected, setSelected] = useState<string | null>(null);
  useEffect(() => setSelected(localStorage.getItem(KEY)), []);
  const clinics = q.data ?? [];
  const clinic = clinics.find((c) => c.id === selected) ?? clinics[0] ?? null;
  const selectClinic = (id: string) => {
    localStorage.setItem(KEY, id);
    setSelected(id);
  };
  return (
    <WorkspaceCtx.Provider
      value={{ userId, email, clinics, loading: q.isLoading, clinic, selectClinic }}
    >
      {children}
    </WorkspaceCtx.Provider>
  );
}

export function useWorkspace() {
  const v = useContext(WorkspaceCtx);
  if (!v) throw new Error("useWorkspace outside WorkspaceProvider");
  return v;
}

export const KIND_LABEL: Record<string, string> = {
  cases: "Cases (CSV)",
  quotes: "Supplier quotes (CSV)",
  outcomes: "Collection outcomes (CSV)",
  invoice: "Invoice evidence (JSON)",
  underpayments: "Contract-payment evidence (JSON)",
  rebates: "Rebate evidence (JSON)",
};

/** Synthetic examples in the exact canonical Python intake schemas. */
export const TEMPLATES: Record<string, string> = {
  cases:
    "case_id,decision_date,service_date,ndc,billable_units,consumed_units,units_per_package,available_inventory_units,inventory_cost_per_unit,net_collectible_per_unit,downside_net_collectible_per_unit,minimum_contribution,capital_limit\nSYNTHETIC-OUTCOME-1,2026-10-05,2026-10-15,00000111122,10,10,10,0,0,100,75,0,1500\n",
  quotes:
    "case_id,quote_id,supplier,ndc,quoted_date,valid_through,available_date,available_packages,landed_cost_per_package\nSYNTHETIC-OUTCOME-1,A,SYNTHETIC-A,00000111122,2026-10-04,2026-10-10,2026-10-08,10,900\n",
  outcomes:
    "case_id,observed_quote_id,outcome_date,collections_complete,actual_consumed_cost,actual_collected_revenue,cms_payment_limit\nSYNTHETIC-OUTCOME-1,A,2026-11-01,True,900,980,120.123\n",
  invoice:
    '{\n  "selected_reference": "SYNTHETIC-QUOTE-001",\n  "purchase_eligibility": {\n    "eligible": true,\n    "source_reference": "SYNTHETIC-ELIGIBILITY-001",\n    "basis": "Named site authorized for selected supplier and contract on purchase date; no conflicting obligation in this synthetic example.",\n    "effective_from": "2026-10-01",\n    "effective_through": "2026-10-31",\n    "recorded_at": "2026-10-01T00:00:00Z"\n  },\n  "selected": {\n    "kind": "firm_quote",\n    "source_reference": "SYNTHETIC-QUOTE-001",\n    "ndc": "12345678901",\n    "package_size": "10",\n    "currency": "USD",\n    "supplier": "Synthetic Supplier",\n    "contract": "SYNTHETIC-CONTRACT-A",\n    "site": "SYNTHETIC-SITE-A",\n    "packages": 10,\n    "tier_min_packages": 10,\n    "tier_max_packages": 19,\n    "effective_from": "2026-10-01",\n    "effective_through": "2026-10-31",\n    "unit_price": "100.00",\n    "freight": "20.00",\n    "fees": "5.00",\n    "unconditional_discount": "10.00",\n    "contingent_rebate": "50.00",\n    "package_unit": "single-dose vials x 100 mg",\n    "issued_on": "2026-10-01"\n  },\n  "invoice": {\n    "source_reference": "SYNTHETIC-INVOICE-001",\n    "ndc": "12345678901",\n    "package_size": "10",\n    "currency": "USD",\n    "supplier": "Synthetic Supplier",\n    "contract": "SYNTHETIC-CONTRACT-A",\n    "site": "SYNTHETIC-SITE-A",\n    "packages": 10,\n    "purchase_date": "2026-10-15",\n    "invoice_date": "2026-10-16",\n    "unit_price": "105.00",\n    "freight": "25.00",\n    "fees": "5.00",\n    "unconditional_discount": "10.00",\n    "contingent_rebate": "50.00",\n    "package_unit": "single-dose vials x 100 mg"\n  },\n  "credits": [\n    {\n      "source_reference": "SYNTHETIC-CREDIT-001",\n      "invoice_reference": "SYNTHETIC-INVOICE-001",\n      "date": "2026-10-20",\n      "currency": "USD",\n      "status": "issued",\n      "amount": "20.00"\n    }\n  ],\n  "evidence_type": "synthetic"\n}\n',
  underpayments:
    '{\n  "as_of": "2026-11-04",\n  "evidence_type": "synthetic",\n  "lines": [\n    {\n      "claim_id": "SYNTHETIC-CLAIM-SHORTFALL",\n      "line_id": "1",\n      "service_date": "2026-10-01",\n      "payer_id": "SYNTHETIC-PAYER",\n      "site_id": "SYNTHETIC-SITE",\n      "service_code": "J0000",\n      "billing_unit": "one documented billing unit",\n      "units": "10",\n      "currency": "USD",\n      "contract": {\n        "source": "SYNTHETIC contract SHORTFALL",\n        "source_sha256": "7b03943feece2506f84e81851086d569ea4da0ddb788e2e42f677d984c462e8a",\n        "known_on": "2026-09-01",\n        "effective_from": "2026-01-01",\n        "effective_through": "2026-12-31",\n        "expected_allowed": "1000.00",\n        "payer_id": "SYNTHETIC-PAYER",\n        "site_id": "SYNTHETIC-SITE",\n        "service_code": "J0000",\n        "billing_unit": "one documented billing unit",\n        "units": "10",\n        "currency": "USD",\n        "plan_id": "SYNTHETIC-PLAN",\n        "network_id": "SYNTHETIC-NETWORK",\n        "modifiers": [],\n        "terms_complete": true,\n        "rate_basis": "fixed_total_no_adjustments"\n      },\n      "adjudication": {\n        "source": "SYNTHETIC ERA line SHORTFALL",\n        "source_sha256": "a06a92c898107508e005e60b64d63c3bc6932f199b72caea24c208acc5600021",\n        "version": "1",\n        "adjudicated_on": "2026-10-15",\n        "known_on": "2026-10-16",\n        "status": "final",\n        "coordination_complete": true,\n        "payer_role": "primary",\n        "recoupment": false,\n        "reversal": false,\n        "allowed_amount": "900.00",\n        "payer_paid": "720.00",\n        "patient_responsibility": "180.00",\n        "service_date": "2026-10-01",\n        "payer_id": "SYNTHETIC-PAYER",\n        "site_id": "SYNTHETIC-SITE",\n        "service_code": "J0000",\n        "billing_unit": "one documented billing unit",\n        "units": "10",\n        "currency": "USD",\n        "cas": [\n          {\n            "group": "PR",\n            "reason": "2",\n            "amount": "180.00",\n            "scope": "within_allowed"\n          },\n          {\n            "group": "CO",\n            "reason": "45",\n            "amount": "100.00",\n            "scope": "outside_allowed"\n          }\n        ],\n        "denied": false,\n        "plan_id": "SYNTHETIC-PLAN",\n        "network_id": "SYNTHETIC-NETWORK",\n        "modifiers": [],\n        "claim_id": "SYNTHETIC-CLAIM-SHORTFALL",\n        "line_id": "1",\n        "source_line_reference": "SYNTHETIC-CLAIM-SHORTFALL#service-line-1"\n      },\n      "subsequent_adjustments": [\n        {\n          "source": "SYNTHETIC final allowance correction SHORTFALL",\n          "source_sha256": "eefa5f2bb4e73395241673aac5896687965d4e3f62bf14feacb1b4512ba8e06b",\n          "adjustment_id": "SYNTHETIC-ADJUSTMENT-1",\n          "claim_id": "SYNTHETIC-CLAIM-SHORTFALL",\n          "line_id": "1",\n          "adjudication_version": "1",\n          "status": "final",\n          "currency": "USD",\n          "effective_on": "2026-10-20",\n          "known_on": "2026-10-21",\n          "allowed_increase": "25.00"\n        }\n      ],\n      "filing_deadline": {\n        "source": "SYNTHETIC filing clause SHORTFALL",\n        "source_sha256": "ec18c055a5a047dbfb6457e46ecfb9f1cf043c1fbb8c93059e654e86152b8cda",\n        "date": "2026-11-15",\n        "known_on": "2026-09-01"\n      },\n      "plan_id": "SYNTHETIC-PLAN",\n      "network_id": "SYNTHETIC-NETWORK",\n      "modifiers": []\n    }\n  ]\n}\n',
  rebates:
    '{\n  "as_of_date": "2026-11-04",\n  "evidence_type": "synthetic",\n  "warning_days": 14,\n  "programs": [\n    {\n      "site": "SYNTHETIC-SITE-A",\n      "supplier": "SYNTHETIC-SUPPLIER",\n      "contract_id": "SYNTHETIC-CONTRACT-A",\n      "ndc": "00069023801",\n      "units_per_package": "10",\n      "package_unit": "vial",\n      "currency": "USD",\n      "rebate_id": "SYNTHETIC-REBATE-A",\n      "period_start": "2026-07-01",\n      "period_end": "2026-09-30",\n      "contract_source": "SYNTHETIC-CONTRACT-A#terms",\n      "eligibility_source": "SYNTHETIC-ELIGIBILITY-A",\n      "eligibility_confirmed": true,\n      "eligibility_from": "2026-07-01",\n      "eligibility_through": "2026-09-30",\n      "terms_complete": true,\n      "aggregate_commitment": "none",\n      "minimum_paid_packages": "10",\n      "tiers": [\n        {\n          "min_packages": "10",\n          "max_packages": "100",\n          "method": "per_package",\n          "rate": "5.00"\n        }\n      ],\n      "deadline": "2026-11-10",\n      "deadline_source": "SYNTHETIC-CONTRACT-A#filing",\n      "expected_credit_by": "2026-11-01",\n      "purchases": [\n        {\n          "site": "SYNTHETIC-SITE-A",\n          "supplier": "SYNTHETIC-SUPPLIER",\n          "contract_id": "SYNTHETIC-CONTRACT-A",\n          "ndc": "00069023801",\n          "units_per_package": "10",\n          "package_unit": "vial",\n          "currency": "USD",\n          "purchase_id": "SYNTHETIC-LINE-A",\n          "source_reference": "SYNTHETIC-INVOICE-A#line1",\n          "purchased_on": "2026-08-15",\n          "paid_on": "2026-09-01",\n          "paid_packages": "20",\n          "eligible_spend": "1000.00",\n          "payment_source": "SYNTHETIC-PAYMENT-A",\n          "eligibility_source": "SYNTHETIC-ELIGIBILITY-A",\n          "eligible": true,\n          "net_of_returns": true\n        }\n      ],\n      "claim": null,\n      "credits": [],\n      "receipts": []\n    }\n  ]\n}\n',
};
