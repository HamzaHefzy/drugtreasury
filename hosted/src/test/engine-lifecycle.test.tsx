import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { EngineProvider, useEngine } from "@/lib/engine";

class FakeWorker {
  static current: FakeWorker;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onerror: (() => void) | null = null;
  postMessage = vi.fn();
  terminate = vi.fn();
  constructor() {
    FakeWorker.current = this;
  }
}
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Shared Python worker failure handling", () => {
  it("rejects before ready and rejects an in-flight validation on a fatal load error", async () => {
    vi.stubGlobal("Worker", FakeWorker);
    const { result } = renderHook(() => useEngine(), { wrapper: EngineProvider });
    await expect(result.current.run("clinic-import-preview", {})).rejects.toThrow("not ready");
    act(() => FakeWorker.current.onmessage?.({ data: { ready: true } }));
    expect(result.current.status).toBe("ready");
    const request = result.current.run("clinic-import-preview", { kind: "cases", content: "CSV" });
    const rejected = expect(request).rejects.toThrow("Runtime failed");
    act(() => FakeWorker.current.onmessage?.({ data: { fatal: true, error: "Runtime failed" } }));
    await rejected;
    expect(result.current.status).toBe("failed");
  });
  it("rejects in-flight operations when the provider is removed", async () => {
    vi.stubGlobal("Worker", FakeWorker);
    const { result, unmount } = renderHook(() => useEngine(), { wrapper: EngineProvider });
    act(() => FakeWorker.current.onmessage?.({ data: { ready: true } }));
    const rejected = expect(result.current.run("clinic-import-preview", {})).rejects.toThrow(
      "stopped",
    );
    unmount();
    await rejected;
    expect(FakeWorker.current.terminate).toHaveBeenCalled();
  });
});
