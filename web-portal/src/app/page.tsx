"use client";

import Link from "next/link";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch, CatalogApp } from "@/lib/api";

export default function HomePage() {
  const { user, loading } = useAuth();
  const [apps, setApps] = useState<CatalogApp[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    apiFetch<{ apps: CatalogApp[] }>("/api/v1/catalog")
      .then((res) => {
        setApps(res.apps);
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  }, [user]);

  if (loading) {
    return <div className="card">Loading workspace...</div>;
  }

  if (!user) {
    return (
      <div className="card">
        <div className="page-header">
          <h1>Engineering Workspace Platform</h1>
          <p>Isolated internal portal with PostgreSQL 16 FORCE RLS and synthetic engineering data.</p>
        </div>
        <div className="alert alert-info">
          Please sign in to access your role-filtered application catalog, private tasks, drafts &amp; reviews, and isolated tool services.
        </div>
        <Link href="/login" className="btn btn-primary">
          Go to Login
        </Link>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h1>Home &amp; Application Catalog</h1>
        <p>
          Signed in as <strong>{user.display_name}</strong> ({user.platform_role}). Showing applications authorized for your role.
        </p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid grid-3" style={{ marginBottom: 20 }}>
        <div className="card">
          <div className="badge badge-info">Private</div>
          <h3 style={{ margin: "8px 0 4px" }}>My Tasks</h3>
          <p style={{ fontSize: 13, color: "var(--text-muted)", margin: "0 0 12px" }}>
            Owner-only personal engineering tasks enforced by FORCE RLS. Hidden from admins and peers.
          </p>
          <Link href="/tasks" className="btn btn-primary btn-sm">Open Tasks</Link>
        </div>
        <div className="card">
          <div className="badge badge-warn">Immutable</div>
          <h3 style={{ margin: "8px 0 4px" }}>Drafts &amp; Reviews</h3>
          <p style={{ fontSize: 13, color: "var(--text-muted)", margin: "0 0 12px" }}>
            Freeze SHA-256 review snapshots for a designated reviewer, with immediate owner revocation.
          </p>
          <Link href="/reviews" className="btn btn-primary btn-sm">Open Reviews</Link>
        </div>
        <div className="card">
          <div className="badge badge-ok">Least Privilege</div>
          <h3 style={{ margin: "8px 0 4px" }}>Audit Log</h3>
          <p style={{ fontSize: 13, color: "var(--text-muted)", margin: "0 0 12px" }}>
            Sanitized append-only security events readable strictly by platform_admin.
          </p>
          <Link href="/audit" className="btn btn-sm">View Audit Log</Link>
        </div>
      </div>

      <h2 style={{ fontSize: 17, margin: "0 0 12px" }}>Authorized Tool Microservices ({apps.length})</h2>
      <div className="grid grid-3">
        {apps.map((app) => (
          <div key={app.app_slug} className="card" style={{ display: "flex", flexDirection: "column" }}>
            <div className="row" style={{ justifyContent: "space-between", marginBottom: 6 }}>
              <span className={`badge ${app.status === "stub" ? "badge-warn" : "badge-ok"}`}>{app.status}</span>
              <span className="mono" style={{ color: "var(--text-muted)" }}>v{app.version}</span>
            </div>
            <h3 style={{ margin: "4px 0" }}>{app.display_name}</h3>
            <p style={{ fontSize: 13, color: "var(--text-muted)", margin: "0 0 12px", flexGrow: 1 }}>
              {app.description || app.owner_team}
            </p>
            <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginBottom: 10 }}>
              Owner: {app.owner_team}
            </div>
            <Link href={app.route_prefix} className="btn btn-sm">
              Launch {app.app_slug}
            </Link>
          </div>
        ))}
      </div>
    </div>
  );
}
