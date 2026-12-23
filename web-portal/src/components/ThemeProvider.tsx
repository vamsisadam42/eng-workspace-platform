"use client";

import React, { createContext, useContext, useEffect, useState } from "react";

export type ThemeMode = "auto" | "light" | "dark";

interface ThemeCtx {
  mode: ThemeMode;
  resolved: "light" | "dark";
  cycle: () => void;
  setMode: (m: ThemeMode) => void;
}

const ThemeContext = createContext<ThemeCtx>({
  mode: "auto",
  resolved: "dark",
  cycle: () => {},
  setMode: () => {},
});

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [mode, setModeState] = useState<ThemeMode>("light");
  const [resolved, setResolved] = useState<"light" | "dark">("light");

  useEffect(() => {
    try {
      const saved = window.localStorage.getItem("ewp_theme_mode") as ThemeMode | null;
      if (saved === "auto" || saved === "light" || saved === "dark") {
        setModeState(saved);
      }
    } catch {
      // Ignore storage error
    }
  }, []);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      const target: "light" | "dark" = mode === "auto" ? (media.matches ? "dark" : "light") : mode;
      setResolved(target);
      document.documentElement.setAttribute("data-theme", target);
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [mode]);

  const setMode = (m: ThemeMode) => {
    setModeState(m);
    try {
      window.localStorage.setItem("ewp_theme_mode", m);
    } catch {
      // Ignore storage error
    }
  };

  const cycle = () => {
    const next: ThemeMode = mode === "dark" ? "light" : mode === "light" ? "auto" : "dark";
    setMode(next);
  };

  return (
    <ThemeContext.Provider value={{ mode, resolved, cycle, setMode }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
