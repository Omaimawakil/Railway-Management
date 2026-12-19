import { useCallback, useEffect, useState } from "react";
import { api } from "../api/client";

// Loads GET `path` and reloads whenever path or params change. Old answers that arrive late are ignored.
export function useApi(path, params) {
  const [state, setState] = useState({ data: null, error: "", loading: true });
  const [tick, setTick] = useState(0);
  const key = JSON.stringify([path, params]);

  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, loading: true, error: "" }));
    api(path, { params })
      .then((data) => { if (!cancelled) setState({ data, error: "", loading: false }); })
      .catch((e) => { if (!cancelled) setState((s) => ({ data: s.data, error: e.message, loading: false })); });
    return () => { cancelled = true; };
    // `key` stands for path + params
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { ...state, reload };
}
