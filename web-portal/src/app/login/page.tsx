"use client";

import { useRouter } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { IconShield } from "@/components/Icons";
import { apiFetch, PlatformUser, setCsrfToken } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await apiFetch<{ user: PlatformUser; csrf_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setCsrfToken(res.csrf_token);
      await refresh();
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="login-hero">
        <div className="row" style={{ gap: 12 }}>
          <div className="brand-mark" style={{ width: 42, height: 42, fontSize: 16 }}>EW</div>
          <div>
            <div style={{ fontSize: 18, fontWeight: 700, color: "#fff" }}>Engineering Hub</div>
            <div style={{ fontSize: 12, color: "#38bdf8" }}>Enterprise Workspace Platform</div>
          </div>
        </div>

        <div style={{ maxWidth: 460 }}>
          <h1 style={{ fontSize: 34, lineHeight: 1.18, margin: "0 0 16px", color: "#f8fafc", letterSpacing: "-0.02em" }}>
            One unified workspace for engineering teams.
          </h1>
          <p style={{ fontSize: 15, color: "#cbd5e1", margin: 0, lineHeight: 1.6 }}>
            Manage private engineering tasks, frozen peer reviews, Bill of Materials estimates, project schedules, plant telemetry, and SOP knowledge search with built-in role-based governance.
          </p>
        </div>

        <div className="row" style={{ gap: 16, fontSize: 12.5, color: "#94a3b8" }}>
          <span className="row" style={{ gap: 6 }}><IconShield size={15} /> Row-level data isolation</span>
          <span>•</span>
          <span>Immutable review history</span>
          <span>•</span>
          <span>Audit compliant</span>
        </div>
      </div>

      <div className="login-pane">
        <div className="login-card">
          <div style={{ marginBottom: 22 }}>
            <h2 style={{ margin: 0, fontSize: 22, fontWeight: 700, letterSpacing: "-0.01em" }}>Sign in to your account</h2>
            <p style={{ margin: "4px 0 0", color: "var(--text-muted)", fontSize: 13.5 }}>
              Enter your corporate credentials to continue.
            </p>
          </div>

          {error && <div className="alert alert-error">{error}</div>}

          <form onSubmit={(e) => void onSubmit(e)}>
            <div className="field">
              <label htmlFor="username">Username</label>
              <input
                id="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="alice.eng"
                required
              />
            </div>
            <div className="field">
              <label htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
              style={{ width: "100%", marginTop: 8, padding: "10px 14px" }}
            >
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div style={{ marginTop: 22, paddingTop: 16, borderTop: "1px solid var(--border)", fontSize: 12.5, color: "var(--text-muted)" }}>
            <div style={{ fontWeight: 600, color: "var(--text-secondary)", marginBottom: 6 }}>Sandbox Accounts</div>
            <div className="row" style={{ gap: 6 }}>
              <button type="button" className="chip" onClick={() => setUsername("alice.eng")}>alice.eng</button>
              <button type="button" className="chip" onClick={() => setUsername("carol.owner")}>carol.owner</button>
              <button type="button" className="chip" onClick={() => setUsername("bob.admin")}>bob.admin</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
