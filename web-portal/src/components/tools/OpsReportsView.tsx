"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface EquipmentRow {
  asset_code: string;
  site_name: string;
  area_name: string;
  status: string;
  utilization_pct: number;
  updated_at: string;
}

export function OpsReportsView() {
  const [rows, setRows] = useState<EquipmentRow[]>([]);
  const [siteFilter, setSiteFilter] = useState("All");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ equipment: EquipmentRow[] }>("/tools/ops-reports/api/equipment");
      setRows(res.equipment || []);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load equipment telemetry.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const sites = ["All", ...Array.from(new Set(rows.map((r) => r.site_name)))];
  const visible = siteFilter === "All" ? rows : rows.filter((r) => r.site_name === siteFilter);
  const runningCount = rows.filter((r) => r.status === "running").length;
  const maintCount = rows.filter((r) => r.status !== "running").length;
  const avgUtil = rows.length ? (rows.reduce((s, r) => s + r.utilization_pct, 0) / rows.length).toFixed(1) : "0.0";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Plant Operations</h1>
          <p>Live equipment status and utilization telemetry across connected facilities.</p>
        </div>
        <button className="btn btn-primary" onClick={() => void load()} disabled={loading}>
          {loading ? "Refreshing…" : "Refresh Data"}
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid grid-4" style={{ marginBottom: 18 }}>
        <div className="kpi-card">
          <div className="kpi-label">Total Assets</div>
          <div className="kpi-value">{rows.length}</div>
          <div className="kpi-sub">Monitored units</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Running</div>
          <div className="kpi-value" style={{ color: "var(--success)" }}>{runningCount}</div>
          <div className="kpi-sub">Active production</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Standby / Maint.</div>
          <div className="kpi-value" style={{ color: "var(--warn)" }}>{maintCount}</div>
          <div className="kpi-sub">Non-active assets</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Avg Utilization</div>
          <div className="kpi-value">{avgUtil}%</div>
          <div className="kpi-sub">Across all sites</div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">
          <span>Equipment Status</span>
          <div className="row" style={{ gap: 6 }}>
            {sites.map((s) => (
              <button key={s} className={`chip ${siteFilter === s ? "active" : ""}`} onClick={() => setSiteFilter(s)}>
                {s}
              </button>
            ))}
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Asset Code</th>
                <th>Facility</th>
                <th>Area</th>
                <th>Status</th>
                <th style={{ width: 220 }}>Utilization</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((r) => (
                <tr key={r.asset_code}>
                  <td className="mono" style={{ fontWeight: 700 }}>{r.asset_code}</td>
                  <td>{r.site_name}</td>
                  <td style={{ color: "var(--text-secondary)" }}>{r.area_name}</td>
                  <td>
                    <span className={`badge ${r.status === "running" ? "badge-ok" : r.status === "maintenance" ? "badge-warn" : "badge-info"}`}>
                      {r.status}
                    </span>
                  </td>
                  <td>
                    <div className="row" style={{ gap: 10, flexWrap: "nowrap" }}>
                      <div className="bar-track">
                        <div
                          className={`bar-fill ${r.utilization_pct >= 70 ? "bar-ok" : r.utilization_pct >= 30 ? "bar-warn" : ""}`}
                          style={{ width: `${Math.max(0, Math.min(100, r.utilization_pct))}%` }}
                        />
                      </div>
                      <span className="mono" style={{ width: 46, textAlign: "right" }}>{r.utilization_pct.toFixed(0)}%</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
