import { useQuery } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { supabase } from "@/integrations/supabase/client";

/** The existing Python example portal (synthetic data) on the live Site. */
export const PYTHON_EXAMPLE_URL = "https://drugtreasury-marginguard.hz321.chatgpt.site/demo.html#dashboard";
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

export function WorkspaceProvider({ userId, email, children }: { userId: string; email: string; children: ReactNode }) {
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
        .map((m) => ({ ...(m.clinics as { id: string; name: string; state_code: string | null }), role: m.role }));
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
    <WorkspaceCtx.Provider value={{ userId, email, clinics, loading: q.isLoading, clinic, selectClinic }}>{children}</WorkspaceCtx.Provider>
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
  invoice: "Invoices (JSON)",
  underpayment: "Underpayments (JSON)",
  rebate: "Rebates (JSON)",
};

/** Canonical formats. The database is the validator; these are shown to help users prepare files. */
export const TEMPLATES: Record<string, string> = {
  cases:
    "case_id,ndc,hcpcs,package_units,units_per_administration,payer_allowed_per_unit,service_date\nCASE-001,00000000000,J0000,10,10,0.0000,2026-01-15",
  quotes:
    "quote_id,case_id,ndc,supplier,package_units,package_price,quote_date,valid_until\nQ-001,CASE-001,00000000000,Supplier name,10,0.00,2026-01-02,2026-01-31",
  invoice: JSON.stringify(
    [{ invoice_id: "INV-001", supplier: "Supplier name", invoice_date: "2026-01-20", lines: [{ quote_id: "Q-001", ndc: "00000000000", quantity: "1", unit_price: "0.00" }] }],
    null,
    2,
  ),
  underpayment: JSON.stringify(
    [{ remittance_id: "RA-001", case_id: "CASE-001", payer: "Payer name", service_date: "2026-01-15", hcpcs: "J0000", units: "10", contract_allowed: "0.00", paid_amount: "0.00", contract_reference: "Contract 2026 s.4" }],
    null,
    2,
  ),
  rebate: JSON.stringify(
    [{ rebate_id: "RB-001", program: "Programme name", ndc: "00000000000", period_start: "2026-01-01", period_end: "2026-03-31", qualifying_units: "10", credited_amount: "0.00", contract_reference: "Rebate agreement 2026" }],
    null,
    2,
  ),
};

