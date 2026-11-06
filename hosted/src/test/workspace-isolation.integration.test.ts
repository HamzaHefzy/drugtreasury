/**
 * Live backend test: two real accounts, real RLS, real RPCs.
 * Needs SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and SUPABASE_SERVICE_ROLE_KEY in the shell
 * (the service key is used only here to create and delete throwaway test accounts).
 */
import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const URL_ = process.env["SUPABASE_URL"];
const PUB = process.env["SUPABASE_PUBLISHABLE_KEY"];
const SERVICE = process.env["SUPABASE_SERVICE_ROLE_KEY"];
const live = !!(URL_ && PUB && SERVICE);

const opts = { auth: { persistSession: false, autoRefreshToken: false } };
const run = Date.now().toString(36);
const CASES_HEADER = "case_id,ndc,hcpcs,package_units,units_per_administration,payer_allowed_per_unit,service_date";
const casesCsv = `${CASES_HEADER}\nC-1,63459010401,Q5115,10,10,95.1200,2026-10-01\nC-2,63459010401,Q5115,10,10,95.1200,2026-10-02\n# ${run}`.replace(/\n# .*$/, `\n`);

let admin: SupabaseClient;
let a: SupabaseClient;
let b: SupabaseClient;
const userIds: string[] = [];
const clinicIds: string[] = [];
const sourcePaths: string[] = [];

async function account(tag: string) {
  const email = `dt-test-${tag}-${run}@example.test`;
  const password = `Pw-${run}-${tag}-x9!`;
  const { data, error } = await admin.auth.admin.createUser({ email, password, email_confirm: true });
  if (error) throw error;
  userIds.push(data.user.id);
  const c = createClient(URL_!, PUB!, { auth: { ...opts.auth, storageKey: `dt-test-${tag}` } });
  const s = await c.auth.signInWithPassword({ email, password });
  if (s.error) throw s.error;
  return c;
}
async function stage(c: SupabaseClient, clinic: string, kind: string, content: string, filename = "f") {
  const { data, error } = await c.rpc("stage_import", { p_clinic: clinic, p_kind: kind, p_filename: filename, p_content: content });
  if (error) throw error;
  const staged = data as { import_id: string; status: string; duplicate: boolean; errors: string[] };
  if (staged.status === "staged" && !staged.duplicate) {
    const path = `${clinic}/${staged.import_id}/source.${["cases", "quotes"].includes(kind) ? "csv" : "json"}`;
    const uploaded = await c.storage.from("sources").upload(path, content, { contentType: ["cases", "quotes"].includes(kind) ? "text/csv" : "application/json" });
    if (uploaded.error) throw uploaded.error;
    sourcePaths.push(path);
  }
  return staged;
}

describe.skipIf(!live)("clinic workspace on the live backend", () => {
  let clinicA = "";
  let importA = "";

  beforeAll(async () => {
    admin = createClient(URL_!, SERVICE!, { auth: { ...opts.auth, storageKey: "dt-test-admin" } });
    a = await account("a");
    b = await account("b");
    const r = await a.rpc("create_clinic", { p_name: `Isolation Test A ${run}`, p_state_code: "TX" });
    if (r.error) throw r.error;
    clinicA = r.data as string;
    clinicIds.push(clinicA);
  }, 30000);

  afterAll(async () => {
    if (!admin) return;
    if (sourcePaths.length) await admin.storage.from("sources").remove(sourcePaths);
    for (const id of clinicIds) {
      await admin.from("financial_documents").delete().eq("clinic_id", id);
      await admin.from("quotes").delete().eq("clinic_id", id);
      await admin.from("cases").delete().eq("clinic_id", id);
      await admin.from("clinics").delete().eq("id", id);
    }
    for (const id of userIds) await admin.auth.admin.deleteUser(id);
  }, 30000);

  it("attaches the creator as owner", async () => {
    const { data } = await a.from("clinic_members").select("role").eq("clinic_id", clinicA);
    expect(data).toEqual([{ role: "owner" }]);
  });

  it("stages, commits and persists canonical cases", async () => {
    const s = await stage(a, clinicA, "cases", casesCsv, "cases.csv");
    expect(s.status).toBe("staged");
    importA = s.import_id;
    const c = await a.rpc("commit_import", { p_import: importA });
    expect(c.data).toMatchObject({ status: "committed", rows: 2 });
    // Fresh session for the same account still reads the saved rows.
    const { count } = await a.from("cases").select("*", { count: "exact", head: true }).eq("clinic_id", clinicA);
    expect(count).toBe(2);
  });

  it("returns the existing import for the same source bytes", async () => {
    const s = await stage(a, clinicA, "cases", casesCsv, "again.csv");
    expect(s).toMatchObject({ duplicate: true, import_id: importA });
  });

  it("rejects unknown headers such as patient fields", async () => {
    const s = await stage(a, clinicA, "cases", `${CASES_HEADER},patient_name\nC-9,63459010401,Q5115,10,10,1.00,2026-10-01,Jane\n`);
    expect(s.status).toBe("rejected");
    expect(s.errors).toContain("Unknown column patient_name");
  });

  it("rejects a 10-digit NDC, zero units, a non-decimal amount and an impossible date", async () => {
    const s = await stage(a, clinicA, "cases", `${CASES_HEADER}\nC-9,6345901040,Q5115,0,10,abc,2026-13-01\n`);
    expect(s.status).toBe("rejected");
    expect(s.errors.length).toBeGreaterThanOrEqual(4);
  });

  it("rejects JSON amounts that are numbers instead of decimal strings", async () => {
    const doc = [{ rebate_id: "R1", program: "Example program", ndc: "63459010401", period_start: "2026-01-01", period_end: "2026-03-31", qualifying_units: 10, credited_amount: "5.00", contract_reference: "K-1" }];
    const s = await stage(a, clinicA, "rebate", JSON.stringify(doc));
    expect(s.status).toBe("rejected");
  });

  it("refuses files over 1 MiB", async () => {
    const r = await a.rpc("stage_import", { p_clinic: clinicA, p_kind: "cases", p_filename: "big.csv", p_content: "x".repeat(1048577) });
    expect(r.error?.message).toMatch(/1 MiB/);
  });

  it("rolls back the whole commit when one row duplicates a saved case", async () => {
    const s = await stage(a, clinicA, "cases", `${CASES_HEADER}\nC-3,63459010401,Q5115,10,10,95.12,2026-10-03\nC-1,63459010401,Q5115,10,10,95.12,2026-10-01\n`);
    expect(s.status).toBe("staged");
    const c = await a.rpc("commit_import", { p_import: s.import_id });
    expect(c.data).toMatchObject({ status: "rejected" });
    const { count } = await a.from("cases").select("*", { count: "exact", head: true }).eq("clinic_id", clinicA).eq("case_id", "C-3");
    expect(count).toBe(0);
    const audit = await a.from("audit_events").select("action").eq("clinic_id", clinicA).eq("action", "import_commit_rolled_back");
    expect(audit.data?.length).toBeGreaterThanOrEqual(1);
  });

  it("rejects a quote whose NDC differs from its case", async () => {
    const s = await stage(a, clinicA, "quotes", "quote_id,case_id,ndc,supplier,package_units,package_price,quote_date,valid_until\nQ-1,C-1,63459010499,Example Supplier,10,900.00,2026-10-01,2026-10-31\n");
    const c = await a.rpc("commit_import", { p_import: s.import_id });
    expect(c.data).toMatchObject({ status: "rejected" });
  });

  it("hides clinic A from account B and blocks every write path", async () => {
    for (const t of ["clinics", "clinic_members", "imports", "staged_rows", "cases", "audit_events"]) {
      const { data } = await b.from(t).select("*").eq(t === "clinics" ? "id" : "clinic_id", clinicA);
      expect(data, t).toEqual([]);
    }
    const st = await b.rpc("stage_import", { p_clinic: clinicA, p_kind: "cases", p_filename: "x", p_content: casesCsv });
    expect(st.error?.message).toMatch(/not a member/);
    const cm = await b.rpc("commit_import", { p_import: importA });
    expect(cm.error).toBeTruthy();
    const ins = await b.from("clinic_members").insert({ clinic_id: clinicA, user_id: userIds[1], role: "owner" });
    expect(ins.error).toBeTruthy();
    const dc = await b.from("cases").insert({ clinic_id: clinicA, case_id: "X", import_id: importA, ndc: "63459010401", hcpcs: "Q5115", package_units: 1, units_per_administration: 1, payer_allowed_per_unit: 1, service_date: "2026-01-01" });
    expect(dc.error).toBeTruthy();
    const file = await b.storage.from("sources").upload(`${clinicA}/${importA}`, "x", { contentType: "text/plain" });
    expect(file.error).toBeTruthy();
  }, 20000);

  it("lets account B reuse the same case IDs and bytes in its own clinic", async () => {
    const r = await b.rpc("create_clinic", { p_name: `Isolation Test B ${run}`, p_state_code: null });
    clinicIds.push(r.data as string);
    const s = await stage(b, r.data as string, "cases", casesCsv);
    expect(s).toMatchObject({ status: "staged", duplicate: false });
  });
});

