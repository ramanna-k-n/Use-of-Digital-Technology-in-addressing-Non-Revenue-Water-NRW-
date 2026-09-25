"use client";

/**
 * Auth state lives in React context, persisted to localStorage so a page
 * refresh doesn't log the user out. Security tradeoff worth being explicit
 * about: localStorage is readable by any JS on the page, so it's vulnerable
 * to XSS token theft in a way an httpOnly cookie wouldn't be. That's an
 * acceptable tradeoff for a mini-project demo; call it out as a named
 * limitation rather than a deliberate security decision if this is
 * discussed in your report.
 */
import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { api, UserOut } from "./api";

interface AuthContextValue {
  token: string | null;
  user: UserOut | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<UserOut | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const stored = localStorage.getItem("smartnrw_token");
    if (stored) {
      setToken(stored);
      api
        .me(stored)
        .then(setUser)
        .catch(() => {
          // Stored token is invalid/expired — clear it rather than leaving
          // the app in a half-authenticated state.
          localStorage.removeItem("smartnrw_token");
          setToken(null);
        })
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  async function login(email: string, password: string) {
    const result = await api.login(email, password);
    localStorage.setItem("smartnrw_token", result.access_token);
    setToken(result.access_token);
    setUser(result.user);
  }

  async function logout() {
    // Revoke the JWT server-side first (Redis-backed revocation list).
    // Clearing localStorage without this call only forgets the token
    // locally — the token itself stays valid until it expires, so
    // anyone who captured it earlier could keep using it.
    if (token) {
      try {
        await api.logout(token);
      } catch {
        // Revocation failing (e.g. network down) shouldn't trap the user
        // in a logged-in UI — still clear local state below.
      }
    }
    localStorage.removeItem("smartnrw_token");
    setToken(null);
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ token, user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
