import { File as NodeFile } from "node:buffer";
import { MANUAL_FIELDS, manualCsv } from "@/lib/manual-entry";
import { fireEvent, render, screen, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { prepareFinancialImport, diagnostics, importRows } from "@/lib/financial-imports";
import { KIND_LABEL, TEMPLATES } from "@/lib/workspace";

const mocks = vi.hoisted(() => ({
  upload: vi.fn(),
  download: vi.fn(),
  run: vi.fn(),
  rpc: vi.fn(),
  navigate: vi.fn(),
  invalidate: vi.fn(),
  engineStatus: "ready",
  queryData: [] as unknown,
}));
vi.mock("@/lib/workspace", async (original) => ({
  ...(await original<typeof import("@/lib/workspace")>()),
  useWorkspace: () => ({
    clinic: { id: "11111111-1111-4111-8111-111111111111", name: "Test clinic" },
  }),
}));
vi.mock("@/lib/engine", () => ({
  useEngine: () => ({ status: mocks.engineStatus, run: mocks.run }),
}));
vi.mock("@tanstack/react-query", async (original) => ({
  ...(await original<typeof import("@tanstack/react-query")>()),
  useQuery: () => ({ data: mocks.queryData, error: null }),
  useQueryClient: () => ({ invalidateQueries: mocks.invalidate }),
}));
vi.mock("@tanstack/react-router", async (original) => ({
  ...(await original<typeof import("@tanstack/react-router")>()),
  useNavigate: () => mocks.navigate,
  Link: ({ children, to }: { children: React.ReactNode; to: string }) => (
    <a href={to}>{children}</a>
  ),
}));
vi.mock("@/integrations/supabase/client", () => ({
  supabase: {
    rpc: mocks.rpc,
    storage: { from: () => ({ upload: mocks.upload, download: mocks.download }) },
  },
}));
import { Route } from "@/routes/_authenticated/app.imports";
import { Route as ReviewRoute } from "@/routes/_authenticated/app.review.$importId";

function readBlob(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsText(blob);
  });
}
function mount() {
  const Component = Route.options.component as React.ComponentType;
  return render(<Component />);
}
async function chooseFile() {
  const canonicalValidator = mocks.run.getMockImplementation();
  mocks.run.mockImplementation(async (op, input) => {
    if (op === "clinic-map-preview" && input.inspect) {
      const fields = TEMPLATES["cases"]!.split("\n")[0]!.split(",");
      return { status: "inspected", source_allowed: true, headers: fields, fields,
        suggestions: fields.map(field => ({ source: field, canonical: field, requires_confirmation: true })),
        suggested_kind: "cases", diagnostics: [] };
    }
    if (op === "clinic-map-preview") {
      const result = await canonicalValidator!("clinic-import-preview", { kind: "cases", content: "normalized CSV" });
      return { ...result, normalized_csv: result.status === "validated" ? "normalized CSV" : null };
    }
    return canonicalValidator!(op, input);
  });
  const file = new NodeFile([TEMPLATES["cases"]!], "private-local-name.csv", { type: "text/csv" });
  fireEvent.change(screen.getByLabelText("Choose a CSV or JSON file"), { target: { files: [file] } });
  expect(mocks.run).not.toHaveBeenCalled();
  expect(mocks.rpc).not.toHaveBeenCalled();
  expect(mocks.upload).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Inspect column names locally" }));
  await screen.findByLabelText("Confirm source type");
  expect(screen.getByLabelText("Confirm source type")).toHaveValue("");
  fireEvent.change(screen.getByLabelText("Confirm source type"), { target: { value: "cases" } });
  fireEvent.click(screen.getByRole("button", { name: "Inspect column names locally" }));
  await screen.findByLabelText("Column 1: case_id");
  fireEvent.click(screen.getByLabelText(/I confirm this source type/));
  fireEvent.click(screen.getByRole("button", { name: "Check file locally" }));
  await waitFor(() => expect(screen.queryByText("Checking locally…")).not.toBeInTheDocument());
  const send = screen.queryByRole("button", { name: "Send file for staged review" });
  if (send) {
    expect(send).toBeDisabled();
    expect(mocks.rpc).not.toHaveBeenCalled();
    expect(mocks.upload).not.toHaveBeenCalled();
    fireEvent.click(screen.getByLabelText(/I approve sending/));
    fireEvent.click(send);
  }
}
beforeEach(() => {
  vi.clearAllMocks();
  mocks.engineStatus = "ready";
  mocks.queryData = [];
  mocks.invalidate.mockResolvedValue(undefined);
  mocks.upload.mockResolvedValue({ data: {}, error: null });
  mocks.download.mockResolvedValue({ data: new Blob(["original"]), error: null });
  vi.stubGlobal("crypto", { subtle: { digest: async () => new Uint8Array(32).buffer } });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Canonical hosted imports", () => {
  it("uses six canonical kinds and Python CSV schemas", () => {
    expect(Object.keys(KIND_LABEL)).toEqual([
      "cases",
      "quotes",
      "outcomes",
      "invoice",
      "underpayments",
      "rebates",
    ]);
    expect(TEMPLATES["cases"]?.split("\n")[0]).toContain(
      "decision_date,service_date,ndc,billable_units,consumed_units",
    );
    expect(TEMPLATES["outcomes"]?.split("\n")[0]).toContain("collections_complete");
    expect(JSON.parse(TEMPLATES["underpayments"]!)).toHaveProperty("lines");
  });
  it("stages only canonical Python output with the new RPC", async () => {
    mocks.run.mockResolvedValue({
      status: "validated",
      diagnostics: [],
      row_count: 1,
      canonical_content: '[{"case_id":"C-1"}]',
    });
    mocks.rpc.mockResolvedValue({
      data: {
        import_id: "22222222-2222-4222-8222-222222222222",
        status: "staged",
        duplicate: false,
        diagnostics: [],
      },
      error: null,
    });
    mount();
    await chooseFile();
    await waitFor(() => expect(mocks.navigate).toHaveBeenCalled());
    expect(mocks.run).toHaveBeenCalledWith("clinic-import-preview", {
      kind: "cases",
      content: "normalized CSV",
    });
    expect(mocks.rpc).toHaveBeenCalledWith("stage_financial_import", {
      p_clinic: "11111111-1111-4111-8111-111111111111",
      p_kind: "cases",
      p_filename: "cases.csv",
      p_content: '[{"case_id":"C-1"}]',
    });
    expect(mocks.run).toHaveBeenCalledWith("clinic-map-preview", expect.objectContaining({
      kind: "cases", csv: TEMPLATES["cases"], mapping: expect.objectContaining({ delimiter: ",", date_formats: expect.any(Object) }),
    }));
    expect(mocks.upload).toHaveBeenCalledTimes(1);
    const [path, original, options] = mocks.upload.mock.calls[0]!;
    expect(path).toBe("11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/source.csv");
    expect(await readBlob(original)).toBe(TEMPLATES["cases"]);
    expect(options.upsert).toBe(false);
    expect(mocks.rpc.mock.calls[0]![1].p_filename).not.toContain("private-local-name");
  });
  it("retains a staged batch and exposes retry instructions after original upload failure", async () => {
    mocks.run.mockResolvedValue({
      status: "validated",
      diagnostics: [],
      row_count: 1,
      canonical_content: "[]",
    });
    mocks.rpc.mockResolvedValue({
      data: {
        import_id: "22222222-2222-4222-8222-222222222222",
        status: "staged",
        duplicate: false,
        diagnostics: [],
      },
      error: null,
    });
    mocks.upload.mockResolvedValue({ error: { statusCode: "403", message: "denied" } });
    mount();
    await chooseFile();
    await screen.findByText(/is staged, but the original file was not preserved/);
    expect(mocks.navigate).not.toHaveBeenCalled();
    expect(mocks.rpc).toHaveBeenCalledTimes(1);
  });
  it("does not upload or claim a new original for committed canonical duplicates", async () => {
    mocks.run.mockResolvedValue({
      status: "validated",
      diagnostics: [],
      row_count: 1,
      canonical_content: "[]",
    });
    mocks.rpc.mockResolvedValue({
      data: {
        import_id: "22222222-2222-4222-8222-222222222222",
        status: "committed",
        duplicate: true,
        diagnostics: [],
      },
      error: null,
    });
    mount();
    await chooseFile();
    await screen.findByText(/This canonical batch already exists/);
    expect(mocks.upload).not.toHaveBeenCalled();
    expect(mocks.navigate).not.toHaveBeenCalled();
  });
  it("does not stage blocked files and reports row diagnostics", async () => {
    mocks.run.mockResolvedValue({
      status: "blocked",
      diagnostics: [{ row: 2, message: "Use canonical headers" }],
      row_count: 0,
      canonical_content: null,
    });
    mount();
    await chooseFile();
    await screen.findByText("Source row 2: Use canonical headers");
    expect(mocks.rpc).not.toHaveBeenCalled();
  });
  it("disables import while the worker is unavailable", () => {
    mocks.engineStatus = "failed";
    mount();
    expect(
      (screen.getByLabelText("Choose a CSV or JSON file") as HTMLInputElement).disabled,
    ).toBe(true);
  });
  it("fails closed on worker errors and absent canonical content", async () => {
    await expect(
      prepareFinancialImport(
        vi.fn().mockRejectedValue(new Error("Worker unavailable")),
        "cases",
        "CSV",
      ),
    ).rejects.toThrow("Worker unavailable");
    await expect(
      prepareFinancialImport(
        async () => ({
          status: "validated",
          diagnostics: [],
          row_count: 1,
          canonical_content: null,
        }),
        "cases",
        "CSV",
      ),
    ).rejects.toThrow("Nothing was staged");
  });
  it("retains nested evidence and filters malformed diagnostics", () => {
    const payload = { invoice: { unit_price: "100.00" }, credits: [{ amount: "5.00" }] };
    expect(importRows(payload)).toEqual([payload]);
    expect(importRows([{ collections_complete: false }])).toEqual([
      { collections_complete: false },
    ]);
    expect(diagnostics([{ row: 3, message: "Blocked" }, "malformed"])).toEqual([
      { row: 3, message: "Blocked" },
    ]);
  });
});

describe("Canonical staged review", () => {
  function mountReview() {
    vi.spyOn(ReviewRoute, "useParams").mockReturnValue({
      importId: "22222222-2222-4222-8222-222222222222",
    });
    mocks.queryData = {
      id: "22222222-2222-4222-8222-222222222222",
      clinic_id: "11111111-1111-4111-8111-111111111111",
      kind: "invoice",
      filename: "invoice.json",
      status: "staged",
      row_count: 1,
      created_at: "2026-11-04T00:00:00Z",
      source_sha256: "a".repeat(64),
      normalized_sha256: "b".repeat(64),
      diagnostics: [],
      normalized_payload: { invoice: { unit_price: "100.00" }, credits: [{ amount: "5.00" }] },
    };
    const Component = ReviewRoute.options.component as React.ComponentType;
    render(<Component />);
  }
  it("commits through the canonical RPC and retains nested evidence", async () => {
    mocks.rpc.mockResolvedValue({ data: { status: "committed", rows: 1 }, error: null });
    mountReview();
    expect(screen.getByText(/"unit_price": "100.00"/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Discard" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Commit all rows" }));
    await screen.findByText("Committed 1 records to the clinic.");
    expect(mocks.rpc).toHaveBeenCalledWith("commit_financial_import", {
      p_import: "22222222-2222-4222-8222-222222222222",
    });
  });
  it("does not commit when the original is missing and leaves canonical evidence visible", async () => {
    mocks.download.mockResolvedValue({
      data: null,
      error: { statusCode: "404", message: "Object not found" },
    });
    mountReview();
    fireEvent.click(screen.getByRole("button", { name: "Commit all rows" }));
    await screen.findByText(/No original file is available/);
    expect(mocks.rpc).not.toHaveBeenCalled();
    expect(screen.getByText(/"unit_price": "100.00"/)).toBeTruthy();
  });
  it("shows atomic rejection diagnostics rather than claiming success", async () => {
    mocks.rpc.mockResolvedValue({
      data: {
        status: "rejected",
        rows: 0,
        diagnostics: [{ row: 0, message: "Duplicate canonical key. Nothing was committed." }],
      },
      error: null,
    });
    mountReview();
    fireEvent.click(screen.getByRole("button", { name: "Commit all rows" }));
    await screen.findByText("Duplicate canonical key. Nothing was committed.");
    expect(screen.queryByText(/Committed 0/)).toBeNull();
  });
});

describe("Hosted manual financial entry", () => {
  function fillManualQuote() {
    vi.stubGlobal("File", NodeFile);
    mount();
    const form = screen.getByRole("form", { name: "Manual financial entry" });
    fireEvent.change(screen.getByLabelText("Record to enter"), { target: { value: "quotes" } });
    const values = {
      case_id: "CASE-1",
      quote_id: "QUOTE-1",
      supplier: 'Supply "A", Inc.',
      ndc: "00000111122",
      quoted_date: "2026-10-01",
      valid_through: "2026-10-31",
      available_date: "2026-10-02",
      available_packages: "10",
      landed_cost_per_package: "900.00",
    };
    for (const [key, value] of Object.entries(values))
      fireEvent.change(form.querySelector(`[name="${key}"]`)!, { target: { value } });
    return { form, values };
  }
  it("keeps fields blank and requires an explicit record type and completion choice", () => {
    mount();
    const form = screen.getByRole("form", { name: "Manual financial entry" });
    expect((screen.getByLabelText("Record to enter") as HTMLSelectElement).value).toBe("");
    fireEvent.change(screen.getByLabelText("Record to enter"), { target: { value: "outcomes" } });
    for (const input of form.querySelectorAll<HTMLInputElement>("input"))
      expect(input.value).toBe("");
    expect((form.querySelector('[name="collections_complete"]') as HTMLSelectElement).value).toBe(
      "",
    );
    expect(form.parentElement?.closest("form")).toBeNull();
  });
  it("uses the same worker/staging/original-retention path with exact strings and CSV escaping", async () => {
    mocks.run.mockResolvedValue({
      status: "validated",
      diagnostics: [],
      row_count: 1,
      canonical_content: '[{"quote_id":"QUOTE-1"}]',
    });
    mocks.rpc.mockResolvedValue({
      data: {
        import_id: "22222222-2222-4222-8222-222222222222",
        status: "staged",
        duplicate: false,
        diagnostics: [],
      },
      error: null,
    });
    const { form, values } = fillManualQuote();
    expect(
      (screen.getByLabelText("Choose a CSV or JSON file") as HTMLInputElement).files?.length,
    ).toBe(0);
    expect((form as HTMLFormElement).checkValidity()).toBe(true);
    fireEvent.submit(form);
    await waitFor(() => expect(mocks.navigate).toHaveBeenCalled());
    const expected = manualCsv("quotes", values);
    expect(expected).toContain('"Supply ""A"", Inc."');
    expect(expected).toContain('"00000111122"');
    expect(mocks.run).toHaveBeenCalledWith("clinic-import-preview", {
      kind: "quotes",
      content: expected,
    });
    expect(mocks.rpc).toHaveBeenCalledWith(
      "stage_financial_import",
      expect.objectContaining({
        p_kind: "quotes",
        p_filename: "quotes.csv",
        p_content: '[{"quote_id":"QUOTE-1"}]',
      }),
    );
    expect(mocks.upload).toHaveBeenCalledTimes(1);
    const [path, original, options] = mocks.upload.mock.calls[0]!;
    expect(path).toBe(
      "11111111-1111-4111-8111-111111111111/22222222-2222-4222-8222-222222222222/source.csv",
    );
    expect(await readBlob(original)).toBe(expected);
    expect(options.upsert).toBe(false);
  });
  it("keeps blocked manual values editable and never stages or stores them", async () => {
    mocks.run.mockResolvedValue({
      status: "blocked",
      diagnostics: [{ row: 2, message: "Unsupported financial units" }],
      row_count: 0,
      canonical_content: null,
    });
    const { form } = fillManualQuote();
    fireEvent.submit(form);
    await screen.findByText("Row 2: Unsupported financial units");
    expect(mocks.rpc).not.toHaveBeenCalled();
    expect(mocks.upload).not.toHaveBeenCalled();
    expect((form.querySelector('[name="ndc"]') as HTMLInputElement).value).toBe("00000111122");
    expect(
      (screen.getByRole("button", { name: "Validate and stage record" }) as HTMLButtonElement)
        .disabled,
    ).toBe(false);
  });
  it("serializes canonical field order and outcome choices without numeric conversion or assumed values", () => {
    for (const kind of ["cases", "quotes", "outcomes"] as const) {
      const fields = MANUAL_FIELDS[kind].map((field) => field[1]);
      expect(fields.join(",")).toBe(TEMPLATES[kind]!.split("\n")[0]);
    }
    expect(() => manualCsv("cases", {})).toThrow("Complete every required");
    const values = Object.fromEntries(
      MANUAL_FIELDS.outcomes.map((field) => [
        field[1],
        field[1] === "collections_complete" ? "false" : "001.00",
      ]),
    );
    expect(manualCsv("outcomes", values)).toContain('"false","001.00"');
  });
});
