import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";

/**
 * Single shared Pyodide worker (public/engine-worker.js). All financial
 * arithmetic runs in the Python engine; this module only passes messages.
 */
export type EngineStatus = "loading" | "ready" | "failed";
export type EngineOp =
  | "evaluate"
  | "review"
  | "portfolio"
  | "stock"
  | "outcome"
  | "payment"
  | "batch-plan"
  | "supplier-forecast"
  | "procedure-estimate"
  | "import-quotes";

type Pending = { resolve: (v: unknown) => void; reject: (e: Error) => void };

interface EngineCtx {
  status: EngineStatus;
  error: string | null;
  run: <T = any>(op: EngineOp, input: unknown) => Promise<T>;
}

const Ctx = createContext<EngineCtx>({
  status: "loading",
  error: null,
  run: () => Promise.reject(new Error("Engine not started")),
});

export function EngineProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<EngineStatus>("loading");
  const [error, setError] = useState<string | null>(null);
  const worker = useRef<Worker | null>(null);
  const pending = useRef(new Map<number, Pending>());
  const seq = useRef(0);

  useEffect(() => {
    const w = new Worker("/engine-worker.js");
    worker.current = w;
    w.onmessage = ({ data }) => {
      if (data?.ready) return setStatus("ready");
      if (data?.fatal) {
        setStatus("failed");
        setError(data.error);
        return;
      }
      const p = pending.current.get(data?.id);
      if (!p) return;
      pending.current.delete(data.id);
      if (data.error) p.reject(new Error(data.error));
      else p.resolve(data.result);
    };
    w.onerror = () => {
      setStatus("failed");
      setError("Calculation engine could not load. Refresh to try again.");
    };
    return () => {
      w.terminate();
      worker.current = null;
    };
  }, []);

  const run = useCallback(<T,>(op: EngineOp, input: unknown) => {
    return new Promise<T>((resolve, reject) => {
      if (!worker.current) return reject(new Error("Engine not started"));
      const id = ++seq.current;
      pending.current.set(id, { resolve: resolve as (v: unknown) => void, reject });
      worker.current.postMessage({ id, op, input: JSON.parse(JSON.stringify(input)) });
    });
  }, []);

  return <Ctx.Provider value={{ status, error, run }}>{children}</Ctx.Provider>;
}

export const useEngine = () => useContext(Ctx);

/** Run one engine operation with progress/error state. */
export function useEngineAction<T = any>(op: EngineOp) {
  const { status, run } = useEngine();
  const [result, setResult] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const execute = useCallback(
    async (input: unknown) => {
      setBusy(true);
      setError(null);
      try {
        const r = await run<T>(op, input);
        setResult(r);
        return r;
      } catch (e) {
        setError((e as Error).message);
        return null;
      } finally {
        setBusy(false);
      }
    },
    [op, run],
  );
  return { ready: status === "ready", status, busy, error, result, execute, setResult };
}

