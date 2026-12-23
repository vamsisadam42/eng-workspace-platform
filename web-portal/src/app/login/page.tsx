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
          <svg width="34" height="34" viewBox="0 0 28 28" fill="none" aria-hidden="true">
            <rect x="2" y="2" width="24" height="24" rx="6" fill="rgba(255,255,255,0.14)" stroke="#ffffff" strokeWidth="1.4" />
            <circle cx="14" cy="14" r="5" stroke="#fbbf24" strokeWidth="1.8" />
            <circle cx="14" cy="14" r="1.8" fill="#ffffff" />
          </svg>
          <div>
            <div style={{ fontSize: 17, fontWeight: 800, color: "#fff", letterSpacing: "0.04em" }}>EWP HUB</div>
            <div style={{ fontSize: 11.5, color: "#bfdbfe" }}>Enterprise Engineering Portal</div>
          </div>
        </div>

        <div style={{ maxWidth: 460 }}>
          <h1 style={{ fontSize: 34, lineHeight: 1.18, margin: "0 0 14px", color: "#fff", letterSpacing: "-0.02em", fontWeight: 700 }}>
            One unified workspace for engineering teams.
          </h1>
          <p style={{ fontSize: 15, color: "#dbeafe", margin: 0, lineHeight: 1.6 }}>
            Manage proposals, CRM pipeline, project schedules, FAT testing, GMP &amp; GAMP 5 validation, timesheet analytics, and hybrid AI search with role-based governance.
          </p>
        </div>

        <div className="row" style={{ gap: 14, fontSize: 12.5, color: "#bfdbfe" }}>
          <span className="row" style={{ gap: 6 }}><IconShield size={14} /> Private by default</span>
          <span>•</span>
          <span>Role-scoped access</span>
          <span>•</span>
          <span>Audit ready</span>
        </div>
      </div>

      <div className="login-pane">
        <div className="login-card">
          <div style={{ marginBottom: 22 }}>
            <h2 style={{ margin: 0, fontSize: 22, fontWeight: 700, letterSpacing: "-0.015em", color: "#0f172a" }}>Sign in to your account</h2>
            <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: 13.5 }}>
              Enter your corporate credentials to continue.
            </p>
          </div>

          {error && <div className="alert alert-error">{error}</div>}

          <form onSubmit={(e) => void onSubmit(e)}>
            <div className="field">
              <label htmlFor="username" style={{ color: "#334155" }}>Username</label>
              <input
                id="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="alice.eng"
                style={{ background: "#fff", color: "#0f172a", borderColor: "#cbd5e1" }}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="password" style={{ color: "#334155" }}>Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ background: "#fff", color: "#0f172a", borderColor: "#cbd5e1" }}
                required
              />
            </div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
              style={{ width: "100%", marginTop: 8, padding: "10px 14px", background: "#0a3161", borderColor: "#0a3161" }}
            >
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <div style={{ marginTop: 22, paddingTop: 16, borderTop: "1px solid #e2e8f0", fontSize: 12.5, color: "#64748b" }}>
            <div style={{ fontWeight: 600, color: "#334155", marginBottom: 8 }}>Sandbox Accounts</div>
            <div className="row" style={{ gap: 6 }}>
              <button type="button" className="chip" style={{ background: "#f8fafc", color: "#334155", borderColor: "#cbd5e1" }} onClick={() => setUsername("alice.eng")}>alice.eng</button>
              <button type="button" className="chip" style={{ background: "#f8fafc", color: "#334155", borderColor: "#cbd5e1" }} onClick={() => setUsername("carol.owner")}>carol.owner</button>
              <button type="button" className="chip" style={{ background: "#f8fafc", color: "#334155", borderColor: "#cbd5e1" }} onClick={() => setUsername("bob.admin")}>bob.admin</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
