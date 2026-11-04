import { fireEvent, render, screen, waitFor, cleanup } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { prepareFinancialImport, diagnostics, importRows } from "@/lib/financial-imports";
import { KIND_LABEL, TEMPLATES } from "@/lib/workspace";

const mocks = vi.hoisted(() => ({
  run: vi.fn(),
  rpc: vi.fn(),
  navigate: vi.fn(),
  invalidate: vi.fn(),
  engineStatus: "ready",
  queryData: [] as unknown,
}));
vi.mock("@/lib/workspace", async (original) => ({
  ...(await original<typeof import("@/lib/workspace")>()),
  useWorkspace: () => ({ clinic: { id: "clinic-A", name: "Test clinic" } }),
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
vi.mock("@/integrations/supabase/client", () => ({ supabase: { rpc: mocks.rpc } }));
import { Route } from "@/routes/_authenticated/app.imports";
import { Route as ReviewRoute } from "@/routes/_authenticated/app.review.$importId";

function mount() {
  const Component = Route.options.component as React.ComponentType;
  return render(<Component />);
}
function chooseFile() {
  const file = new File(["original CSV"], "cases.csv", { type: "text/csv" });
  Object.defineProperty(file, "text", { value: async () => "original CSV" });
  fireEvent.change(screen.getByLabelText("File", { exact: false }), { target: { files: [file] } });
  fireEvent.submit(screen.getByRole("button", { name: "Check and stage file" }).closest("form")!);
}
beforeEach(() => {
  vi.clearAllMocks();
  mocks.engineStatus = "ready";
  mocks.queryData = [];
  mocks.invalidate.mockResolvedValue(undefined);
});
afterEach(cleanup);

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
      data: { import_id: "import-A", status: "staged", duplicate: false, diagnostics: [] },
      error: null,
    });
    mount();
    chooseFile();
    await waitFor(() => expect(mocks.navigate).toHaveBeenCalled());
    expect(mocks.run).toHaveBeenCalledWith("clinic-import-preview", {
      kind: "cases",
      content: "original CSV",
    });
    expect(mocks.rpc).toHaveBeenCalledWith("stage_financial_import", {
      p_clinic: "clinic-A",
      p_kind: "cases",
      p_filename: "cases.csv",
      p_content: '[{"case_id":"C-1"}]',
    });
  });
  it("does not stage blocked files and reports row diagnostics", async () => {
    mocks.run.mockResolvedValue({
      status: "blocked",
      diagnostics: [{ row: 2, message: "Use canonical headers" }],
      row_count: 0,
      canonical_content: null,
    });
    mount();
    chooseFile();
    await screen.findByText("Row 2: Use canonical headers");
    expect(mocks.rpc).not.toHaveBeenCalled();
  });
  it("disables import while the worker is unavailable", () => {
    mocks.engineStatus = "failed";
    mount();
    expect(
      (screen.getByRole("button", { name: "Check and stage file" }) as HTMLButtonElement).disabled,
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
    vi.spyOn(ReviewRoute, "useParams").mockReturnValue({ importId: "import-A" });
    mocks.queryData = {
      id: "import-A",
      clinic_id: "clinic-A",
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
    expect(mocks.rpc).toHaveBeenCalledWith("commit_financial_import", { p_import: "import-A" });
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
