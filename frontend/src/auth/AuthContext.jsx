import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import {
  api,
  getToken,
  setForbiddenHandler,
  setGuestRefreshHandler,
  setToken,
  setUnauthorizedHandler,
} from "../api/client";

const TOKEN_KEY = "thinksync.token";
export const DEFAULT_VIEWER = { username: "guest", role: "viewer", is_guest: true };
export const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true);
  const [notice, setNotice] = useState("");
  const [signInOpen, setSignInOpen] = useState(false);
  const [authVersion, setAuthVersion] = useState(0);

  const fetchGuestToken = useCallback(async () => {
    const data = await api("/auth/guest", { method: "POST", auth: false, handleAuthError: false });
    if (data && data.access_token) {
      setToken(data.access_token);
      return data.access_token;
    }
    return null;
  }, []);

  const ensureGuestSession = useCallback(async () => {
    try {
      const guestToken = await fetchGuestToken();
      if (guestToken) {
        const me = await api("/auth/me", { handleAuthError: false });
        setUser(me ? { ...me, is_guest: true } : DEFAULT_VIEWER);
        return;
      }
    } catch {
      // Fall back to local viewer identity if guest endpoint is unavailable.
    }
    setUser(DEFAULT_VIEWER);
  }, [fetchGuestToken]);

  const clearSessionToViewer = useCallback(() => {
    setToken(null);
    localStorage.removeItem(TOKEN_KEY);
    setUser(DEFAULT_VIEWER);
  }, []);

  // On load: use stored token if present; otherwise fetch a guest token (without storing in localStorage).
  useEffect(() => {
    let cancelled = false;
    async function init() {
      const saved = localStorage.getItem(TOKEN_KEY);
      if (saved) {
        setToken(saved);
        try {
          const me = await api("/auth/me", { handleAuthError: false });
          if (!cancelled) {
            setUser(me || DEFAULT_VIEWER);
            return;
          }
        } catch {
          setToken(null);
          localStorage.removeItem(TOKEN_KEY);
        }
      }
      if (!cancelled) await ensureGuestSession();
    }
    init().finally(() => {
      if (!cancelled) setBooting(false);
    });
    return () => { cancelled = true; };
  }, [ensureGuestSession]);

  // Handle 401/403 and one-time guest token refresh on 401.
  useEffect(() => {
    setGuestRefreshHandler(async () => {
      if (localStorage.getItem(TOKEN_KEY)) return null;
      try {
        return await fetchGuestToken();
      } catch {
        return null;
      }
    });
    setUnauthorizedHandler((hadToken) => {
      if (hadToken && localStorage.getItem(TOKEN_KEY)) {
        clearSessionToViewer();
        ensureGuestSession().finally(() => setAuthVersion((v) => v + 1));
      }
      setNotice("You need to sign in with an account that can make this change");
      setSignInOpen(true);
    });
    setForbiddenHandler(() => {
      setNotice("You need to sign in with an account that can make this change");
    });
    return () => {
      setGuestRefreshHandler(null);
      setUnauthorizedHandler(null);
      setForbiddenHandler(null);
    };
  }, [clearSessionToViewer, ensureGuestSession, fetchGuestToken]);

  const openSignInModal = useCallback(() => {
    setSignInOpen(true);
  }, []);

  const closeSignInModal = useCallback(() => {
    setSignInOpen(false);
  }, []);

  const clearNotice = useCallback(() => {
    setNotice("");
  }, []);

  const login = useCallback(async (username, password) => {
    const prevToken = getToken();
    const data = await api("/auth/login", { method: "POST", form: { username, password }, auth: false });
    setToken(data.access_token);
    try {
      const me = await api("/auth/me", { handleAuthError: false });
      localStorage.setItem(TOKEN_KEY, data.access_token);
      setNotice("");
      setUser(me);
      setSignInOpen(false);
      setAuthVersion((v) => v + 1);
      return me;
    } catch (error) {
      setToken(prevToken);
      throw error;
    }
  }, []);

  const logout = useCallback(async () => {
    clearSessionToViewer();
    setNotice("");
    await ensureGuestSession();
    setAuthVersion((v) => v + 1);
  }, [clearSessionToViewer, ensureGuestSession]);

  const hasToken = Boolean(typeof window !== "undefined" && localStorage.getItem(TOKEN_KEY));
  const isGuest = Boolean(
    !user ||
    user.is_guest ||
    user.username === "guest" ||
    user.username === "guest_viewer" ||
    (!hasToken && (user.role || "").toLowerCase() === "viewer"),
  );

  const value = useMemo(
    () => ({
      user,
      isGuest,
      booting,
      notice,
      signInOpen,
      authVersion,
      openSignInModal,
      closeSignInModal,
      clearNotice,
      login,
      logout,
    }),
    [user, isGuest, booting, notice, signInOpen, authVersion, openSignInModal, closeSignInModal, clearNotice, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
