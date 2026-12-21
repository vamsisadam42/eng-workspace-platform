"use client";

import { useRouter } from "next/navigation";
import React, { useState } from "react";
import { useAuth } from "@/components/AuthProvider";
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
      <div className="login-card">
        <div style={{ marginBottom: 20 }}>
          <div className="badge badge-info" style={{ marginBottom: 8 }}>Synthetic Workspace · 127.0.0.1:19080</div>
          <h1 style={{ margin: 0, fontSize: 22 }}>Sign in</h1>
          <p style={{ margin: "4px 0 0", color: "var(--text-muted)", fontSize: 13.5 }}>
            scrypt password verification · SHA-256 server-side session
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
            style={{ width: "100%", justifyContent: "center", marginTop: 6 }}
          >
            {submitting ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="alert alert-info" style={{ marginTop: 18, marginBottom: 0, fontSize: 12.5 }}>
          <strong>Synthetic accounts:</strong>
          <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
            <li><span className="mono">alice.eng</span> — employee</li>
            <li><span className="mono">carol.owner</span> — app_owner</li>
            <li><span className="mono">bob.admin</span> — platform_admin</li>
          </ul>
          <div style={{ marginTop: 6, color: "var(--text-muted)" }}>
            Password is stored strictly in <span className="mono">.env</span> as <span className="mono">EWP_DEMO_USER_PASSWORD</span>.
          </div>
        </div>
      </div>
    </div>
  );
}
