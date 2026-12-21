"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

interface ServiceStatus {
  app_slug: string;
  display_name: string;
  gateway_exposed: boolean;
  status: string;
  latency_ms: number;
}

interface PlatformStatusPayload {
  overall: string;
  version: string;
  uptime_seconds: number;
  database: { status: string; latency_ms: number };
  migrations: string[];
  services: ServiceStatus[];
  synthetic: boolean;
}

export default function StatusPage() {
  const { user, loading } = useAuth();
  const [data, setData] = useState<PlatformStatusPayload | null>(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<PlatformStatusPayload>("/api/v1/platform/status");
      setData(res);
      setError("");
    } catch (e) {
      setData(null);
      setError(e instanceof Error ? e.message : "Unable to load platform status.");
    }
  }, []);

  useEffect(() => {
    if (user) void load();
  }, [user, load]);

  if (loading) return <div className="card">Loading...</div>;
  if (!user) {
    return (
      <div className="card">
        <p>Please sign in as <span className="mono">app_owner</span> or <span className="mono">platform_admin</span> to view live platform health.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header row" style={{ justifyContent: "space-between" }}>
        <div>
          <h1>Platform Health &amp; Migrations</h1>
          <p>Live probes across PostgreSQL 16 and all 9 isolated microservices (including private knowledge-search).</p>
        </div>
        <button className="btn btn-primary btn-sm" onClick={() => void load()}>Refresh Probes</button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {data && (
        <>
          <div className="grid grid-3" style={{ marginBottom: 16 }}>
            <div className="card" style={{ marginBottom: 0 }}>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Overall Status</div>
              <div style={{ marginTop: 6 }}>
                <span className={`badge ${data.overall === "healthy" ? "badge-ok" : "badge-warn"}`}>
                  {data.overall}
                </span>{" "}
                <span className="mono">v{data.version}</span>
              </div>
              <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 6 }}>
                Core uptime: {data.uptime_seconds}s
              </div>
            </div>
            <div className="card" style={{ marginBottom: 0 }}>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>PostgreSQL 16 (FORCE RLS)</div>
              <div style={{ marginTop: 6 }}>
                <span className={`badge ${data.database.status === "ok" ? "badge-ok" : "badge-deny"}`}>
                  {data.database.status}
                </span>{" "}
                <span className="mono">{data.database.latency_ms} ms</span>
              </div>
            </div>
            <div className="card" style={{ marginBottom: 0 }}>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Applied Migrations</div>
              <div className="mono" style={{ fontSize: 11.5, marginTop: 6 }}>
                {data.migrations.join(", ") || "—"}
              </div>
            </div>
          </div>

          <div className="card">
            <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Microservice Health Probes ({data.services.length})</h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Service</th>
                    <th>Exposure</th>
                    <th>Status</th>
                    <th>Latency</th>
                  </tr>
                </thead>
                <tbody>
                  {data.services.map((s) => (
                    <tr key={s.app_slug}>
                      <td>
                        <strong>{s.display_name}</strong>
                        <div className="mono" style={{ color: "var(--text-muted)" }}>{s.app_slug}</div>
                      </td>
                      <td>
                        <span className={`badge ${s.gateway_exposed ? "badge-info" : "badge-warn"}`}>
                          {s.gateway_exposed ? "gateway" : "private only"}
                        </span>
                      </td>
                      <td>
                        <span className={`badge ${s.status === "healthy" ? "badge-ok" : "badge-deny"}`}>
                          {s.status}
                        </span>
                      </td>
                      <td className="mono">{s.latency_ms} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
