"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, PlatformUser, setCsrfToken } from "@/lib/api";

interface AuthContextValue {
  user: PlatformUser | null;
  loading: boolean;
  refresh: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  loading: true,
  refresh: async () => {},
  logout: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<PlatformUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const data = await apiFetch<{ user: PlatformUser; csrf_token: string }>("/api/v1/auth/me");
      setCsrfToken(data.csrf_token);
      setUser(data.user);
    } catch {
      setCsrfToken("");
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // Ignore error when clearing client state
    } finally {
      setCsrfToken("");
      setUser(null);
      window.location.href = "/login";
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <AuthContext.Provider value={{ user, loading, refresh, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
