import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, setToken, setUnauthorizedHandler } from "../api/client";

const TOKEN_KEY = "thinksync.token";
const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(true); // checking a saved login when the app opens
  const [notice, setNotice] = useState("");

  const clearSession = useCallback(() => {
    setToken(null);
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
  }, []);

  // Restore a saved login.
  useEffect(() => {
    const saved = localStorage.getItem(TOKEN_KEY);
    if (!saved) {
      setBooting(false);
      return;
    }
    setToken(saved);
    api("/auth/me")
      .then(setUser)
      .catch(clearSession)
      .finally(() => setBooting(false));
  }, [clearSession]);

  // Any 401 while signed in means the login expired.
  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearSession();
      setNotice("Your session expired. Sign in again.");
    });
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  const login = useCallback(async (username, password) => {
    const data = await api("/auth/login", { method: "POST", form: { username, password }, auth: false });
    setToken(data.access_token);
    try {
      const me = await api("/auth/me");
      localStorage.setItem(TOKEN_KEY, data.access_token);
      setNotice("");
      setUser(me);
      return me;
    } catch (error) {
      setToken(null);
      throw error;
    }
  }, []);

  const logout = useCallback(() => {
    clearSession();
    setNotice("");
  }, [clearSession]);

  const value = useMemo(
    () => ({ user, booting, notice, login, logout }),
    [user, booting, notice, login, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
