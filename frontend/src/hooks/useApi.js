import { useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api/client";
import { AuthContext } from "../auth/AuthContext";

// Loads GET `path` and reloads whenever path, params, or auth state change. Old answers that arrive late are ignored.
export function useApi(path, params) {
  const auth = useContext(AuthContext);
  const authVersion = auth ? auth.authVersion : 0;
  const [state, setState] = useState({ data: null, error: "", loading: true });
  const [tick, setTick] = useState({ id: 0, silent: false });
  const key = JSON.stringify([path, params]);

  useEffect(() => {
    let cancelled = false;
    if (!tick.silent) setState((s) => ({ ...s, loading: true, error: "" }));
    api(path, { params })
      .then((data) => { if (!cancelled) setState({ data, error: "", loading: false }); })
      .catch((e) => { if (!cancelled) setState((s) => tick.silent && s.data !== null ? s : ({ data: s.data, error: e.message, loading: false })); });
    return () => { cancelled = true; };
    // `key` stands for path + params
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, tick, authVersion]);

  const reload = useCallback(() => setTick((t) => ({ id: t.id + 1, silent: false })), []);
  const refreshSilently = useCallback(() => setTick((t) => ({ id: t.id + 1, silent: true })), []);
  return { ...state, reload, refreshSilently };
}
