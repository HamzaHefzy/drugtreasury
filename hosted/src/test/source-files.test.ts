import { webcrypto } from "node:crypto";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { downloadSource, MissingSourceError, preserveSource, sourcePath } from "@/lib/source-files";
import type { StageResult } from "@/lib/financial-imports";
const mocks = vi.hoisted(() => ({ upload: vi.fn(), download: vi.fn(), bucket: vi.fn() }));
vi.mock("@/integrations/supabase/client", () => ({
  supabase: { storage: { from: mocks.bucket } },
}));
const clinic = "11111111-1111-4111-8111-111111111111";
const id = "22222222-2222-4222-8222-222222222222";
const stage = { import_id: id, status: "staged", duplicate: false } as StageResult;
function file() {
  const source = new File(["abc"], "source-alias.csv");
  Object.defineProperty(source, "arrayBuffer", {
    value: async () => new Uint8Array([97, 98, 99]).buffer,
  });
  return source;
}
beforeEach(() => {
  vi.clearAllMocks();
  vi.stubGlobal("crypto", webcrypto);
  mocks.bucket.mockReturnValue({ upload: mocks.upload, download: mocks.download });
  mocks.upload.mockResolvedValue({ error: null });
});
afterEach(() => vi.unstubAllGlobals());
describe("Private original source retention", () => {
  it("uses exact clinic/import namespace without filename traversal", () => {
    expect(sourcePath(clinic, id, "cases")).toBe(`${clinic}/${id}/source.csv`);
    expect(sourcePath(clinic, id, "invoice")).toBe(`${clinic}/${id}/source.json`);
    expect(() => sourcePath("../other", id, "cases")).toThrow();
    expect(() => sourcePath(clinic, "../../x", "cases")).toThrow();
    expect(() => sourcePath(clinic, id, "unknown")).toThrow();
  });
  it("hashes original bytes and uses private upload metadata with upsert disabled", async () => {
    const original = file();
    await preserveSource(clinic, stage, "cases", original);
    expect(mocks.bucket).toHaveBeenCalledWith("sources");
    expect(mocks.upload).toHaveBeenCalledWith(`${clinic}/${id}/source.csv`, expect.any(Blob), {
      upsert: false,
      contentType: "text/csv",
      metadata: {
        original_sha256: "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
      },
    });
    const body = mocks.upload.mock.calls[0]![1];
    expect(body).not.toBeInstanceOf(File);
    expect(body.size).toBe(3);
    expect(body.type).toBe("text/csv");
  });
  it("never overwrites existing sources or uploads committed/rejected imports", async () => {
    mocks.upload.mockResolvedValue({ error: { statusCode: "409", message: "exists" } });
    mocks.download.mockResolvedValue({ data: { arrayBuffer: async () => new Uint8Array([97, 98, 99]).buffer }, error: null });
    expect(
      (await preserveSource(clinic, { ...stage, duplicate: true }, "cases", file())).status,
    ).toBe("already_exists");
    for (const status of ["committed", "rejected", "discarded"]) {
      expect((await preserveSource(clinic, { ...stage, status }, "cases", file())).status).toBe(
        "not_uploaded",
      );
    }
    expect(mocks.upload).toHaveBeenCalledTimes(1);
  });
  it("fails closed when a conflict has different bytes or cannot be downloaded", async () => {
    mocks.upload.mockResolvedValue({ error: { statusCode: "409", message: "exists" } });
    mocks.download.mockResolvedValue({ data: { arrayBuffer: async () => new Uint8Array([120]).buffer }, error: null });
    await expect(preserveSource(clinic, stage, "cases", file())).rejects.toThrow(/different source/);
    mocks.download.mockResolvedValue({ data: null, error: { statusCode: "403" } });
    await expect(preserveSource(clinic, stage, "cases", file())).rejects.toThrow(/could not be verified/);
    expect(mocks.upload.mock.calls.every(call => call[2].upsert === false)).toBe(true);
  });
  it("propagates access failure as a retry without claiming preservation", async () => {
    mocks.upload.mockResolvedValue({ error: { statusCode: "403", message: "denied" } });
    await expect(preserveSource(clinic, stage, "cases", file())).rejects.toThrow(/not preserved/);
  });
  it("downloads with authenticated SDK and distinguishes missing from denied", async () => {
    const blob = new Blob(["original"]);
    mocks.download.mockResolvedValue({ data: blob, error: null });
    expect(await downloadSource(clinic, id, "cases")).toBe(blob);
    expect(mocks.download).toHaveBeenCalledWith(`${clinic}/${id}/source.csv`);
    mocks.download.mockResolvedValue({
      data: null,
      error: { statusCode: "404", message: "Object not found" },
    });
    await expect(downloadSource(clinic, id, "cases")).rejects.toBeInstanceOf(MissingSourceError);
    mocks.download.mockResolvedValue({
      data: null,
      error: { statusCode: "403", message: "denied" },
    });
    await expect(downloadSource(clinic, id, "cases")).rejects.not.toBeInstanceOf(
      MissingSourceError,
    );
  });
});
