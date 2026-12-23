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
            <rect x="2" y="2" width="24" height="24" rx="6" fill="rgba(245,158,11,0.14)" stroke="#f59e0b" strokeWidth="1.4" />
            <circle cx="14" cy="14" r="5" stroke="#14b8a6" strokeWidth="1.8" />
            <circle cx="14" cy="14" r="1.8" fill="#f59e0b" />
            <path d="M14 5v3M14 20v3M5 14h3M20 14h3" stroke="#f59e0b" strokeWidth="1.4" strokeLinecap="round" />
          </svg>
          <div>
            <div className="hud-wordmark" style={{ fontSize: 16 }}>EWP <span>//</span> HUB</div>
            <div style={{ fontSize: 11, color: "#8491a3", letterSpacing: "0.08em", textTransform: "uppercase" }}>Engineering Control Center</div>
          </div>
        </div>

        <div style={{ maxWidth: 480 }}>
          <div style={{ fontFamily: "ui-monospace, Menlo, monospace", fontSize: 11, color: "#f59e0b", letterSpacing: "0.14em", textTransform: "uppercase", marginBottom: 14 }}>
            Industrial Workspace · v5.0
          </div>
          <h1 style={{ fontSize: 38, lineHeight: 1.12, margin: "0 0 18px", color: "#f3f4f6", letterSpacing: "-0.03em", fontWeight: 800 }}>
            Precision workspace for modern engineering teams.
          </h1>
          <p style={{ fontSize: 15, color: "#9aa6b8", margin: 0, lineHeight: 1.6 }}>
            Proposals, CRM pipeline, field FAT execution, GMP &amp; GAMP 5 validation, timesheet analytics, virtual labs, and hybrid AI search — unified in one calm, keyboard-first console.
          </p>
        </div>

        <div className="row" style={{ gap: 18, fontSize: 12, color: "#8491a3", fontFamily: "ui-monospace, Menlo, monospace" }}>
          <span className="row" style={{ gap: 6, color: "#2dd4bf" }}><IconShield size={14} /> PRIVATE BY DEFAULT</span>
          <span>•</span>
          <span>ROLE-SCOPED ACCESS</span>
          <span>•</span>
          <span>AUDIT READY</span>
        </div>
      </div>

      <div className="login-pane">
        <div className="login-card">
          <div style={{ marginBottom: 24 }}>
            <div style={{ fontFamily: "ui-monospace, Menlo, monospace", fontSize: 10.5, color: "#f59e0b", letterSpacing: "0.12em", textTransform: "uppercase", marginBottom: 6 }}>
              Operator Sign In
            </div>
            <h2 style={{ margin: 0, fontSize: 22, fontWeight: 800, letterSpacing: "-0.02em", color: "#f3f4f6" }}>Access your workspace</h2>
            <p style={{ margin: "4px 0 0", color: "#8491a3", fontSize: 13 }}>
              Enter your credentials to launch the control center.
            </p>
          </div>

          {error && <div className="alert alert-error">{error}</div>}

          <form onSubmit={(e) => void onSubmit(e)}>
            <div className="field">
              <label htmlFor="username" style={{ color: "#cbd5e1" }}>Username</label>
              <input
                id="username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="alice.eng"
                style={{ background: "#0b0d11", color: "#f3f4f6", borderColor: "rgba(255,255,255,0.16)" }}
                required
              />
            </div>
            <div className="field">
              <label htmlFor="password" style={{ color: "#cbd5e1" }}>Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{ background: "#0b0d11", color: "#f3f4f6", borderColor: "rgba(255,255,255,0.16)" }}
                required
              />
            </div>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={submitting}
              style={{ width: "100%", marginTop: 10, padding: "11px 14px", fontSize: 13.5 }}
            >
              {submitting ? "Authenticating…" : "Enter Control Center →"}
            </button>
          </form>

          <div style={{ marginTop: 22, paddingTop: 16, borderTop: "1px solid rgba(255,255,255,0.1)", fontSize: 12, color: "#8491a3" }}>
            <div style={{ fontFamily: "ui-monospace, Menlo, monospace", fontSize: 10, letterSpacing: "0.08em", textTransform: "uppercase", marginBottom: 8 }}>
              Sandbox Quick Fill
            </div>
            <div className="row" style={{ gap: 6 }}>
              <button type="button" className="chip" style={{ background: "#0b0d11", color: "#cbd5e1", borderColor: "rgba(255,255,255,0.14)" }} onClick={() => setUsername("alice.eng")}>alice.eng</button>
              <button type="button" className="chip" style={{ background: "#0b0d11", color: "#cbd5e1", borderColor: "rgba(255,255,255,0.14)" }} onClick={() => setUsername("carol.owner")}>carol.owner</button>
              <button type="button" className="chip" style={{ background: "#0b0d11", color: "#cbd5e1", borderColor: "rgba(255,255,255,0.14)" }} onClick={() => setUsername("bob.admin")}>bob.admin</button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
