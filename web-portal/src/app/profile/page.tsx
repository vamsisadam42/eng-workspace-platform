"use client";

import Link from "next/link";
import React from "react";
import { useAuth } from "@/components/AuthProvider";
import { useTheme } from "@/components/ThemeProvider";

export default function ProfilePage() {
  const { user, loading, logout } = useAuth();
  const { mode, setMode } = useTheme();

  if (loading) return <div className="card">Loading profile…</div>;
  if (!user) {
    return (
      <div className="card">
        <p>Please sign in to inspect your account profile.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Profile &amp; Access</h1>
          <p>Session security posture, assigned platform role, and workspace appearance preferences.</p>
        </div>
        <button className="btn btn-danger" onClick={() => void logout()}>Sign Out Everywhere</button>
      </div>

      <div className="grid grid-2">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Identity</span><span className="badge badge-info">{user.platform_role}</span></div>
          <div className="table-wrap">
            <table>
              <tbody>
                <tr><th style={{ width: 160 }}>Display Name</th><td>{user.display_name}</td></tr>
                <tr><th>Username</th><td className="mono">{user.username}</td></tr>
                <tr><th>User ID</th><td className="mono">{user.user_id}</td></tr>
                <tr><th>Role</th><td><span className="badge badge-info">{user.platform_role}</span></td></tr>
                <tr><th>Session Security</th><td><span className="badge badge-ok">HttpOnly · SameSite=Lax · SHA-256</span></td></tr>
              </tbody>
            </table>
          </div>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Appearance</span></div>
          <p style={{ fontSize: 13, color: "var(--text-muted)", marginTop: 0 }}>
            Choose your preferred workspace theme. Persisted locally in your browser.
          </p>
          <div className="row" style={{ gap: 8 }}>
            <button className={`chip ${mode === "dark" ? "active" : ""}`} onClick={() => setMode("dark")}>🌙 Dark</button>
            <button className={`chip ${mode === "light" ? "active" : ""}`} onClick={() => setMode("light")}>☀️ Light</button>
            <button className={`chip ${mode === "auto" ? "active" : ""}`} onClick={() => setMode("auto")}>💻 Auto</button>
          </div>
        </div>
      </div>
    </div>
  );
}
