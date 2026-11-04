import { webcrypto, createHash } from "node:crypto";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  reviewRequest,
  runAndSaveReview,
  type FinancialRecord,
  type FinancialSnapshot,
} from "@/lib/financial-reviews";
const db = vi.hoisted(() => ({
  from: vi.fn(),
  select: vi.fn(),
  eq: vi.fn(),
  order: vi.fn(),
  range: vi.fn(),
}));
vi.mock("@/integrations/supabase/client", () => ({ supabase: { from: db.from } }));
import {
  loadFinancialRecords,
  ReviewSnapshot,
} from "@/routes/_authenticated/app.financial-reviews";
const records: FinancialRecord[] = [
  { kind: "cases", payload: { case_id: "CASE-1" }, import_id: "source-A" },
  { kind: "quotes", payload: { case_id: "CASE-1", quote_id: "QUOTE-1" }, import_id: "source-B" },
];
const manifest = new TextEncoder().encode(
  JSON.stringify({ source_sha256: { "algorithm.py": "a".repeat(64) } }) + "\n",
);
const result: FinancialSnapshot = {
  engine_version: "clinic-review-shared-1",
  source_imports: ["source-A", "source-B"],
  externally_verified: false,
  verified_market_value: false,
  decisions: [],
  pending: [],
  audits: [],
  outcome_validation: null,
};
beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("crypto", webcrypto);
  const chain = { select: db.select, eq: db.eq, order: db.order, range: db.range };
  db.from.mockReturnValue(chain);
  db.select.mockReturnValue(chain);
  db.eq.mockReturnValue(chain);
  db.order.mockReturnValue(chain);
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
describe("Financial review persistence", () => {
  it("hashes exact worker input and manifest and saves exact source IDs", async () => {
    const run = vi.fn().mockResolvedValue(result);
    const save = vi.fn().mockResolvedValue("review-A");
    expect(
      await runAndSaveReview({
        clinicId: "clinic-A",
        records,
        run,
        loadManifest: async () => manifest,
        save,
      }),
    ).toBe("review-A");
    const request = reviewRequest(records);
    expect(run).toHaveBeenCalledWith(request);
    expect(save).toHaveBeenCalledWith({
      p_clinic: "clinic-A",
      p_snapshot: result,
      p_engine_version: result.engine_version,
      p_source_import_ids: ["source-A", "source-B"],
      p_input_sha256: createHash("sha256").update(JSON.stringify(request)).digest("hex"),
      p_engine_manifest_sha256: createHash("sha256").update(manifest).digest("hex"),
    });
  });
  it("refuses empty, over-limit and oversized inputs before calculation", async () => {
    const run = vi.fn();
    const save = vi.fn();
    for (const input of [
      [],
      Array.from({ length: 5001 }, () => records[0]!),
      [{ ...records[0]!, payload: { data: "a".repeat(1048576) } }],
    ])
      await expect(
        runAndSaveReview({
          clinicId: "clinic-A",
          records: input,
          run,
          loadManifest: async () => manifest,
          save,
        }),
      ).rejects.toThrow();
    expect(run).not.toHaveBeenCalled();
    expect(save).not.toHaveBeenCalled();
  });
  it("rejects incomplete provenance and verification claims", async () => {
    const save = vi.fn();
    for (const invalid of [
      { ...result, source_imports: ["source-A"] },
      { ...result, source_imports: ["source-A", "source-A", "source-B"] },
      { ...result, externally_verified: true },
    ])
      await expect(
        runAndSaveReview({
          clinicId: "clinic-A",
          records,
          run: vi.fn().mockResolvedValue(invalid),
          loadManifest: async () => manifest,
          save,
        }),
      ).rejects.toThrow("No review was saved");
    expect(save).not.toHaveBeenCalled();
  });
  it("refuses an error document instead of an engine manifest", async () => {
    const run = vi.fn();
    const save = vi.fn();
    await expect(
      runAndSaveReview({
        clinicId: "clinic-A",
        records,
        run,
        loadManifest: async () => new TextEncoder().encode("{}"),
        save,
      }),
    ).rejects.toThrow("manifest");
    expect(run).not.toHaveBeenCalled();
    expect(save).not.toHaveBeenCalled();
  });
});
describe("Complete clinic records", () => {
  it("paginates and filters by the selected clinic", async () => {
    const first = Array.from({ length: 1000 }, (_, i) => ({
      kind: "cases",
      payload: { case_id: `CASE-${i}` },
      import_id: "source-A",
      record_key: `CASE-${i}`,
    }));
    db.range
      .mockResolvedValueOnce({ data: first, count: 1001, error: null })
      .mockResolvedValueOnce({
        data: [
          {
            kind: "cases",
            payload: { case_id: "LAST" },
            import_id: "source-B",
            record_key: "LAST",
          },
        ],
        count: 1001,
        error: null,
      });
    const loaded = await loadFinancialRecords("clinic-A");
    expect(loaded.length).toBe(1001);
    expect(loaded.at(-1)?.payload).toEqual({ case_id: "LAST" });
    expect(db.eq).toHaveBeenCalledWith("clinic_id", "clinic-A");
    expect(db.range).toHaveBeenLastCalledWith(1000, 1999);
    expect(loaded[0]).not.toHaveProperty("record_key");
  });
  it("rejects a changing count rather than analyze a partial scan", async () => {
    db.range
      .mockResolvedValueOnce({
        data: [{ kind: "cases", payload: {}, import_id: "source-A", record_key: "CASE-1" }],
        count: 1001,
        error: null,
      })
      .mockResolvedValueOnce({ data: [], count: 1002, error: null });
    await expect(loadFinancialRecords("clinic-A")).rejects.toThrow("changed while loading");
  });
});
it("renders actual saved amounts and pending evidence without inventing totals", () => {
  render(
    <ReviewSnapshot
      snapshot={{
        decisions: [
          {
            case_id: "CASE-REAL",
            decision: "eligible_quote",
            recommended_quote_id: "Q-REAL",
            quotes: [
              {
                quote_id: "Q-REAL",
                eligible: true,
                purchase_cash: "123.45",
                downside_contribution: "-6.78",
                reasons: [],
              },
            ],
          },
        ],
        pending: [{ case_id: "CASE-PENDING", reason: "quotes_required" }],
        audits: [
          {
            kind: "invoice",
            import_id: "source-INVOICE",
            result: { remaining_potential_overcharge: "9.87" },
          },
        ],
        outcome_validation: null,
      }}
    />,
  );
  expect(screen.getByText("Case CASE-REAL")).toBeTruthy();
  expect(screen.getByText("123.45")).toBeTruthy();
  expect(screen.getByText("-6.78")).toBeTruthy();
  expect(screen.getByText("Case CASE-PENDING: quotes required")).toBeTruthy();
  expect(screen.getByText("Source import: source-INVOICE")).toBeTruthy();
  expect(screen.getByText(/"remaining_potential_overcharge": "9.87"/)).toBeTruthy();
  expect(screen.queryByText(/recovered/i)).toBeNull();
});
