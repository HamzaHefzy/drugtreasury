import { useEffect, useRef, useState } from "react";

/** Browser-local draft persistence. Reads after hydration to avoid mismatch. */
export function useDraft<T>(key: string, initial: T) {
  const [state, setState] = useState<{ key: string; value: T }>({ key, value: initial });
  const loadedKey = useRef<string | null>(null);
  const initialRef = useRef(initial);
  initialRef.current = initial;

  useEffect(() => {
    let next = initialRef.current;
    try {
      const raw = localStorage.getItem("dt-draft:" + key);
      if (raw) next = JSON.parse(raw);
    } catch {
      /* ignore */
    }
    loadedKey.current = key;
    setState({ key, value: next });
  }, [key]);

  useEffect(() => {
    if (loadedKey.current !== key || state.key !== key) return;
    try {
      localStorage.setItem("dt-draft:" + key, JSON.stringify(state.value));
    } catch {
      /* ignore */
    }
  }, [key, state]);

  const value = state.key === key ? state.value : initial;
  const setValue = (v: T) => setState({ key, value: v });
  const reset = () => {
    try {
      localStorage.removeItem("dt-draft:" + key);
    } catch {
      /* ignore */
    }
    setState({ key, value: initialRef.current });
  };
  return [value, setValue, reset] as const;
}

