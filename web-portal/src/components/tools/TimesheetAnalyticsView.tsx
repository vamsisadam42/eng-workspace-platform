"use client";

import React, { useCallback, useEffect, useState } from "react";
import { IconSearch } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

type TabKey = "overview" | "employees" | "import" | "ledger";

interface TimesheetEntry {
  entry_id?: string;
  employee_name: string;
  employee_region: string;
  week_start: string;
  project_code: string;
  project_name: string;
  task_name: string;
  category: string;
  category_label?: string;
  hours: string;
  bill_rate: string;
  source_file?: string;
}

interface UtilizationAnalytics {
  kpis: {
    entry_count: number;
    total_hours: number;
    billable_hours: number;
    billable_usa_hours: number;
    billable_aus_hours: number;
    overhead_hours: number;
    pto_hours: number;
    available_hours: number;
    utilization_pct: number;
    gross_utilization_pct: number;
    target_utilization_pct: number;
    revenue_estimate: string;
  };
  weekly_trend: Array<{
    week_start: string;
    billable_usa: number;
    billable_aus: number;
    overhead: number;
    pto: number;
    total: number;
    utilization_pct: number;
  }>;
  regions: Array<{
    region: string;
    total_hours: number;
    billable_hours: number;
    overhead_hours: number;
    pto_hours: number;
    utilization_pct: number;
    revenue: number;
  }>;
  employees: Array<{
    employee_name: string;
    region: string;
    weeks_logged: number;
    billable_usa: number;
    billable_aus: number;
    billable_total: number;
    overhead: number;
    pto: number;
    total_hours: number;
    utilization_pct: number;
    revenue: number;
    status: string;
  }>;
  projects: Array<{
    project_code: string;
    project_name: string;
    category: string;
    category_label: string;
    hours: number;
    revenue: number;
  }>;
  categories: Array<{
    category: string;
    label: string;
    hours: number;
    pct: number;
  }>;
  alerts: string[];
  available_weeks: string[];
}

const API_BASE = "/tools/timesheet-analytics";

const CAT_COLORS: Record<string, string> = {
  billable_usa: "#1d6fe8",
  billable_aus: "#10b981",
  overhead_presales: "#f59e0b",
  overhead_training: "#8b5cf6",
  overhead_admin: "#64748b",
  pto_leave: "#0ea5e9",
};

function fmtUsd(val: string | number): string {
  const num = Number(val || 0);
  return num.toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function TimesheetAnalyticsView() {
  const [tab, setTab] = useState<TabKey>("overview");
  const [entries, setEntries] = useState<TimesheetEntry[]>([]);
  const [analytics, setAnalytics] = useState<UtilizationAnalytics | null>(null);
  const [regionFilter, setRegionFilter] = useState("ALL");
  const [weekFilter, setWeekFilter] = useState("ALL");
  const [targetPct, setTargetPct] = useState(78);
  const [ledgerQ, setLedgerQ] = useState("");
  const [ledgerCat, setLedgerCat] = useState("ALL");
  const [csvText, setCsvText] = useState("");
  const [defaultRegion, setDefaultRegion] = useState("USA");
  const [sourceFile, setSourceFile] = useState("replicon-export.csv");
  const [lastImport, setLastImport] = useState<{ inserted: number; skipped_duplicates: number; invalid_rows: Array<{ line: number; error: string }> } | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadAnalytics = useCallback(async (reg = regionFilter, wk = weekFilter, tgt = targetPct) => {
    try {
      const qs = new URLSearchParams({ region: reg, week_start: wk, target_pct: String(tgt) });
      const res = await apiFetch<{ entries: TimesheetEntry[]; analytics: UtilizationAnalytics }>(`${API_BASE}/api/analytics?${qs.toString()}`);
      setEntries(res.entries || []);
      setAnalytics(res.analytics);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load timesheet analytics.");
    } finally {
      setLoading(false);
    }
  }, [regionFilter, weekFilter, targetPct]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  async function importSampleData() {
    setError(""); setNotice("");
    try {
      const res = await apiFetch<{ inserted: number; skipped_duplicates: number; entries: TimesheetEntry[]; analytics: UtilizationAnalytics }>(`${API_BASE}/api/import-sample`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setEntries(res.entries || []);
      setAnalytics(res.analytics);
      setLastImport({ inserted: res.inserted, skipped_duplicates: res.skipped_duplicates, invalid_rows: [] });
      setNotice(`Imported synthetic Replicon sample: ${res.inserted} new entries, ${res.skipped_duplicates} duplicates skipped.`);
      setTab("overview");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sample import failed.");
    }
  }

  async function importCsv() {
    setError(""); setNotice("");
    if (!csvText.trim()) {
      setError("Paste CSV text or select a Replicon .csv file first.");
      return;
    }
    try {
      const res = await apiFetch<{ inserted: number; skipped_duplicates: number; invalid_rows: Array<{ line: number; error: string }>; entries: TimesheetEntry[]; analytics: UtilizationAnalytics }>(`${API_BASE}/api/import-csv`, {
        method: "POST",
        body: JSON.stringify({ csv_text: csvText, default_region: defaultRegion, source_file: sourceFile }),
      });
      setEntries(res.entries || []);
      setAnalytics(res.analytics);
      setLastImport({ inserted: res.inserted, skipped_duplicates: res.skipped_duplicates, invalid_rows: res.invalid_rows || [] });
      setNotice(`Incremental import complete: ${res.inserted} inserted, ${res.skipped_duplicates} duplicates skipped.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "CSV import failed.");
    }
  }

  async function clearData() {
    setError(""); setNotice("");
    try {
      const res = await apiFetch<{ deleted: number; analytics: UtilizationAnalytics }>(`${API_BASE}/api/clear`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      setEntries([]);
      setAnalytics(res.analytics);
      setNotice(`Cleared ${res.deleted} entries from your private workspace.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Clear failed.");
    }
  }

  async function exportSafeCsv() {
    try {
      const resp = await fetch(`${API_BASE}/api/export-csv`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({ region: regionFilter, week_start: weekFilter }),
      });
      if (!resp.ok) throw new Error(`Export failed (${resp.status})`);
      triggerDownload(await resp.blob(), "EWP-Utilization-Report.csv");
      setNotice("Downloaded formula-safe utilization report (.csv).");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed.");
    }
  }

  async function downloadSampleCsv() {
    try {
      const resp = await fetch(`${API_BASE}/api/sample-csv`, { credentials: "same-origin" });
      if (!resp.ok) throw new Error(`Download failed (${resp.status})`);
      triggerDownload(await resp.blob(), "replicon-sample-synthetic.csv");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed.");
    }
  }

  async function downloadSampleXlsx() {
    try {
      const resp = await fetch(`${API_BASE}/api/sample-xlsx`, { credentials: "same-origin" });
      if (!resp.ok) throw new Error(`Download failed (${resp.status})`);
      triggerDownload(await resp.blob(), "replicon-sample-synthetic.xlsx");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Download failed.");
    }
  }

  function onFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setSourceFile(file.name);
    if (file.name.toLowerCase().endsWith(".xlsx")) {
      const reader = new FileReader();
      reader.onload = async () => {
        try {
          const bytes = new Uint8Array(reader.result as ArrayBuffer);
          let bin = "";
          for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
          const b64 = btoa(bin);
          const res = await apiFetch<{ inserted: number; skipped_duplicates: number; invalid_rows: Array<{ line: number; error: string }>; entries: TimesheetEntry[]; analytics: UtilizationAnalytics }>(`${API_BASE}/api/import-xlsx`, {
            method: "POST",
            body: JSON.stringify({ file_base64: b64, default_region: defaultRegion, source_file: file.name }),
          });
          setEntries(res.entries || []);
          setAnalytics(res.analytics);
          setLastImport({ inserted: res.inserted, skipped_duplicates: res.skipped_duplicates, invalid_rows: res.invalid_rows || [] });
          setNotice(`Native Excel (.xlsx) import complete: ${res.inserted} inserted, ${res.skipped_duplicates} duplicates skipped.`);
        } catch (err) {
          setError(err instanceof Error ? err.message : "Excel import failed.");
        }
      };
      reader.readAsArrayBuffer(file);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setCsvText(String(reader.result || ""));
    reader.readAsText(file);
  }

  const k = analytics?.kpis;
  const maxWeekTotal = Math.max(40, ...(analytics?.weekly_trend.map((w) => w.total) || [40]));
  const filteredLedger = entries.filter((e) => {
    const matchReg = regionFilter === "ALL" || e.employee_region === regionFilter;
    const matchWk = weekFilter === "ALL" || e.week_start === weekFilter;
    const matchCat = ledgerCat === "ALL" || e.category === ledgerCat;
    const ql = ledgerQ.trim().toLowerCase();
    const matchQ = !ql || `${e.employee_name} ${e.project_code} ${e.project_name} ${e.task_name}`.toLowerCase().includes(ql);
    return matchReg && matchWk && matchCat && matchQ;
  });

  const tabs: Array<{ key: TabKey; label: string }> = [
    { key: "overview", label: "1. Executive Overview" },
    { key: "employees", label: `2. Employee Scorecard (${analytics?.employees.length || 0})` },
    { key: "import", label: "3. Replicon CSV Import" },
    { key: "ledger", label: `4. Timesheet Ledger (${filteredLedger.length})` },
  ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Timesheet &amp; Utilization Analytics</h1>
          <p>Executive utilization trends (USA &amp; AUS-billed), project/task overhead classification, and incremental Replicon CSV imports.</p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <button className="btn btn-sm" onClick={() => void exportSafeCsv()}>Export Safe CSV</button>
          <button className="btn btn-primary btn-sm" onClick={() => void importSampleData()}>Load Sample Replicon Data</button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {/* Top Filters */}
      <div className="card" style={{ padding: "12px 16px", marginBottom: 16 }}>
        <div className="row between" style={{ gap: 12 }}>
          <div className="row" style={{ gap: 8 }}>
            <span style={{ fontSize: 12, fontWeight: 700, color: "var(--text-muted)" }}>REGION</span>
            {["ALL", "USA", "AUS"].map((reg) => (
              <button key={reg} className={`chip ${regionFilter === reg ? "active" : ""}`} onClick={() => setRegionFilter(reg)}>{reg}</button>
            ))}
          </div>
          <div className="row" style={{ gap: 10 }}>
            <select style={{ width: 165 }} value={weekFilter} onChange={(e) => setWeekFilter(e.target.value)}>
              <option value="ALL">All Weeks</option>
              {(analytics?.available_weeks || []).map((w) => <option key={w} value={w}>Week of {w}</option>)}
            </select>
            <div className="row" style={{ gap: 6 }}>
              <span style={{ fontSize: 12, color: "var(--text-muted)", whiteSpace: "nowrap" }}>Target %</span>
              <input type="number" min={50} max={100} style={{ width: 72 }} value={targetPct} onChange={(e) => setTargetPct(Number(e.target.value) || 78)} />
            </div>
          </div>
        </div>
      </div>

      {/* 5-Column KPI Strip */}
      <div className="grid grid-5" style={{ marginBottom: 16 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#1d6fe8" }}>
          <span className="kpi-label">Billable Utilization</span>
          <div className="kpi-value">{k ? `${k.utilization_pct}%` : "—"}</div>
          <span className="kpi-sub">Target {targetPct}% · Gross {k ? `${k.gross_utilization_pct}%` : "—"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#3b82f6" }}>
          <span className="kpi-label">USA Billed Hours</span>
          <div className="kpi-value">{k ? `${k.billable_usa_hours.toFixed(1)}h` : "—"}</div>
          <span className="kpi-sub">Client-billable (US)</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <span className="kpi-label">AUS Billed Hours</span>
          <div className="kpi-value">{k ? `${k.billable_aus_hours.toFixed(1)}h` : "—"}</div>
          <span className="kpi-sub">Client-billable (AU)</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <span className="kpi-label">Overhead + PTO</span>
          <div className="kpi-value">{k ? `${(k.overhead_hours + k.pto_hours).toFixed(1)}h` : "—"}</div>
          <span className="kpi-sub">{k ? `${k.overhead_hours.toFixed(0)}h OH · ${k.pto_hours.toFixed(0)}h PTO` : "—"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#6366f1" }}>
          <span className="kpi-label">Est. Billed Revenue</span>
          <div className="kpi-value" style={{ fontSize: 21 }}>{k ? fmtUsd(k.revenue_estimate) : "—"}</div>
          <span className="kpi-sub">{k ? `${k.total_hours.toFixed(1)} total hrs` : "—"}</span>
        </div>
      </div>

      {/* Tabs */}
      <div className="row" style={{ gap: 6, marginBottom: 16 }}>
        {tabs.map((t) => (
          <button key={t.key} className={`chip ${tab === t.key ? "active" : ""}`} onClick={() => setTab(t.key)}>{t.label}</button>
        ))}
      </div>

      {loading ? (
        <div className="card">Loading utilization analytics…</div>
      ) : entries.length === 0 && tab !== "import" ? (
        <div className="card" style={{ textAlign: "center", padding: 36 }}>
          <h2 style={{ marginTop: 0 }}>No timesheet entries yet</h2>
          <p style={{ color: "var(--text-muted)", maxWidth: 500, margin: "0 auto 18px" }}>
            Import a Replicon CSV export or load the built-in 4-week synthetic USA &amp; AUS dataset to populate executive utilization trends.
          </p>
          <div className="row" style={{ justifyContent: "center", gap: 10 }}>
            <button className="btn btn-primary" onClick={() => void importSampleData()}>Load Sample Replicon Data</button>
            <button className="btn" onClick={() => setTab("import")}>Upload Replicon CSV</button>
          </div>
        </div>
      ) : (
        <>
          {/* TAB 1: EXECUTIVE OVERVIEW */}
          {tab === "overview" && analytics && (
            <div>
              {analytics.alerts.length > 0 && (
                <div className="card" style={{ borderLeft: "4px solid var(--warn)", marginBottom: 16 }}>
                  <div style={{ fontWeight: 700, fontSize: 13.5, marginBottom: 6 }}>Utilization &amp; Workload Alerts</div>
                  <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12.5, color: "var(--text-secondary)" }}>
                    {analytics.alerts.map((a) => <li key={a}>{a}</li>)}
                  </ul>
                </div>
              )}

              <div className="grid grid-launchpad" style={{ marginBottom: 16 }}>
                {/* Stacked Weekly Utilization Trend */}
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="card-title">
                    <span>Weekly Utilization Trend (USA vs AUS vs Overhead)</span>
                    <div className="row" style={{ gap: 10, fontSize: 11.5 }}>
                      <span className="row" style={{ gap: 4 }}><span style={{ width: 10, height: 10, borderRadius: 3, background: CAT_COLORS.billable_usa }} />USA</span>
                      <span className="row" style={{ gap: 4 }}><span style={{ width: 10, height: 10, borderRadius: 3, background: CAT_COLORS.billable_aus }} />AUS</span>
                      <span className="row" style={{ gap: 4 }}><span style={{ width: 10, height: 10, borderRadius: 3, background: CAT_COLORS.overhead_presales }} />Overhead</span>
                      <span className="row" style={{ gap: 4 }}><span style={{ width: 10, height: 10, borderRadius: 3, background: CAT_COLORS.pto_leave }} />PTO</span>
                    </div>
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                    {analytics.weekly_trend.map((wk) => {
                      const pctUsa = (wk.billable_usa / maxWeekTotal) * 100;
                      const pctAus = (wk.billable_aus / maxWeekTotal) * 100;
                      const pctOh = (wk.overhead / maxWeekTotal) * 100;
                      const pctPto = (wk.pto / maxWeekTotal) * 100;
                      return (
                        <div key={wk.week_start}>
                          <div className="row between" style={{ fontSize: 12.5, marginBottom: 5 }}>
                            <strong className="mono">Week of {wk.week_start}</strong>
                            <span className="row" style={{ gap: 10 }}>
                              <span className="mono" style={{ color: "var(--text-muted)" }}>{wk.total.toFixed(1)}h</span>
                              <span className={`badge ${wk.utilization_pct >= targetPct ? "badge-ok" : "badge-warn"}`}>{wk.utilization_pct}% Util</span>
                            </span>
                          </div>
                          <div style={{ display: "flex", height: 22, borderRadius: 6, overflow: "hidden", background: "rgba(148,163,184,0.16)" }}>
                            {pctUsa > 0 && <div title={`USA Billed: ${wk.billable_usa}h`} style={{ width: `${pctUsa}%`, background: CAT_COLORS.billable_usa }} />}
                            {pctAus > 0 && <div title={`AUS Billed: ${wk.billable_aus}h`} style={{ width: `${pctAus}%`, background: CAT_COLORS.billable_aus }} />}
                            {pctOh > 0 && <div title={`Overhead: ${wk.overhead}h`} style={{ width: `${pctOh}%`, background: CAT_COLORS.overhead_presales }} />}
                            {pctPto > 0 && <div title={`PTO: ${wk.pto}h`} style={{ width: `${pctPto}%`, background: CAT_COLORS.pto_leave }} />}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                </div>

                {/* Regional Summary */}
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="card-title"><span>USA vs AUS Region Breakdown</span></div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                    {analytics.regions.map((r) => (
                      <div key={r.region} style={{ padding: 12, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                        <div className="row between" style={{ marginBottom: 6 }}>
                          <strong>{r.region} Engineering Team</strong>
                          <span className={`badge ${r.utilization_pct >= targetPct ? "badge-ok" : "badge-warn"}`}>{r.utilization_pct}%</span>
                        </div>
                        <div className="bar-track" style={{ marginBottom: 8 }}>
                          <div className={`bar-fill ${r.utilization_pct >= targetPct ? "bar-ok" : "bar-warn"}`} style={{ width: `${Math.min(100, r.utilization_pct)}%` }} />
                        </div>
                        <div className="grid grid-3" style={{ gap: 6, fontSize: 11.5 }}>
                          <div><strong>Billed:</strong> {r.billable_hours.toFixed(0)}h</div>
                          <div><strong>Overhead:</strong> {r.overhead_hours.toFixed(0)}h</div>
                          <div><strong>Revenue:</strong> {fmtUsd(r.revenue)}</div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="grid grid-2">
                {/* Category Classification Split */}
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="card-title"><span>Task &amp; Overhead Classification</span></div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    {analytics.categories.map((c) => (
                      <div key={c.category}>
                        <div className="row between" style={{ fontSize: 12.5, marginBottom: 4 }}>
                          <span className="row" style={{ gap: 6 }}>
                            <span style={{ width: 9, height: 9, borderRadius: 999, background: CAT_COLORS[c.category] || "#64748b" }} />
                            <strong>{c.label}</strong>
                          </span>
                          <span className="mono">{c.hours.toFixed(1)}h ({c.pct}%)</span>
                        </div>
                        <div className="bar-track">
                          <div className="bar-fill" style={{ width: `${c.pct}%`, background: CAT_COLORS[c.category] || "#64748b" }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                {/* Top Projects */}
                <div className="card" style={{ marginBottom: 0 }}>
                  <div className="card-title"><span>Hours &amp; Revenue by Project</span></div>
                  <div className="table-wrap">
                    <table>
                      <thead><tr><th>Project</th><th>Category</th><th>Hours</th><th>Revenue</th></tr></thead>
                      <tbody>
                        {analytics.projects.map((p) => (
                          <tr key={p.project_code}>
                            <td><div className="mono" style={{ fontWeight: 700 }}>{p.project_code}</div><div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{p.project_name}</div></td>
                            <td><span className="badge badge-info">{p.category_label}</span></td>
                            <td className="mono">{p.hours.toFixed(1)}h</td>
                            <td className="mono">{p.revenue > 0 ? fmtUsd(p.revenue) : "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 2: EMPLOYEE SCORECARD */}
          {tab === "employees" && analytics && (
            <div className="card">
              <div className="card-title"><span>Employee Utilization Scorecard</span><span className="badge badge-info">Target ≥ {targetPct}%</span></div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr><th>Employee</th><th>Region</th><th>USA Billed</th><th>AUS Billed</th><th>Overhead</th><th>PTO</th><th>Utilization</th><th>Revenue</th><th>Status</th></tr>
                  </thead>
                  <tbody>
                    {analytics.employees.map((emp) => (
                      <tr key={emp.employee_name}>
                        <td style={{ fontWeight: 600 }}>{emp.employee_name}</td>
                        <td><span className="badge">{emp.region}</span></td>
                        <td className="mono">{emp.billable_usa.toFixed(1)}h</td>
                        <td className="mono">{emp.billable_aus.toFixed(1)}h</td>
                        <td className="mono">{emp.overhead.toFixed(1)}h</td>
                        <td className="mono">{emp.pto.toFixed(1)}h</td>
                        <td style={{ minWidth: 130 }}>
                          <div className="row" style={{ gap: 8 }}>
                            <div className="bar-track" style={{ flex: 1 }}>
                              <div className={`bar-fill ${emp.utilization_pct >= targetPct ? "bar-ok" : emp.utilization_pct >= 65 ? "bar-warn" : "bar-danger"}`} style={{ width: `${Math.min(100, emp.utilization_pct)}%` }} />
                            </div>
                            <span className="mono" style={{ fontWeight: 700 }}>{emp.utilization_pct}%</span>
                          </div>
                        </td>
                        <td className="mono">{fmtUsd(emp.revenue)}</td>
                        <td>
                          <span className={`badge ${emp.status === "Target Met" ? "badge-ok" : emp.status === "Overloaded" || emp.status === "Under-Utilized" ? "badge-deny" : "badge-warn"}`}>
                            {emp.status}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* TAB 3: REPLICON CSV IMPORT */}
          {tab === "import" && (
            <div className="grid grid-est">
              <div className="card" style={{ marginBottom: 0 }}>
                <div className="card-title">
                  <span>Incremental Replicon CSV Import</span>
                  <div className="row" style={{ gap: 6 }}>
                    <button className="btn btn-sm" onClick={() => void downloadSampleCsv()}>Sample CSV</button>
                    <button className="btn btn-sm" onClick={() => void downloadSampleXlsx()}>Sample .xlsx</button>
                    <button className="btn btn-sm btn-danger" onClick={() => void clearData()}>Clear My Data</button>
                  </div>
                </div>
                <div className="grid grid-2" style={{ gap: 10, marginBottom: 10 }}>
                  <div className="field">
                    <label>Upload Replicon .csv or Excel .xlsx File</label>
                    <input type="file" accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" onChange={onFileSelect} />
                  </div>
                  <div className="field">
                    <label>Default Region (if blank in CSV)</label>
                    <select value={defaultRegion} onChange={(e) => setDefaultRegion(e.target.value)}>
                      <option value="USA">USA</option>
                      <option value="AUS">AUS</option>
                      <option value="OTHER">OTHER</option>
                    </select>
                  </div>
                </div>
                <div className="field">
                  <label>Or Paste CSV Contents</label>
                  <textarea
                    rows={8}
                    className="mono"
                    placeholder="employee_name,employee_region,week_start,project_code,project_name,task_name,billable,hours,bill_rate"
                    value={csvText}
                    onChange={(e) => setCsvText(e.target.value)}
                  />
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <button className="btn btn-primary" onClick={() => void importCsv()}>Run Incremental Import</button>
                  <button className="btn" onClick={() => void importSampleData()}>Load 4-Week Synthetic Sample</button>
                </div>
                {lastImport && (
                  <div className="alert alert-info" style={{ marginTop: 14, marginBottom: 0, flexDirection: "column", alignItems: "flex-start" }}>
                    <strong>Last Import: {lastImport.inserted} inserted · {lastImport.skipped_duplicates} duplicates skipped · {lastImport.invalid_rows.length} invalid rows</strong>
                    {lastImport.invalid_rows.slice(0, 5).map((r) => (
                      <div key={r.line} className="mono" style={{ fontSize: 11.5 }}>Line {r.line}: {r.error}</div>
                    ))}
                  </div>
                )}
              </div>

              <div className="card" style={{ marginBottom: 0 }}>
                <div className="card-title"><span>Auto-Classification Rules</span></div>
                <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 0 }}>
                  Every imported row is deduplicated via SHA-256 hash in PostgreSQL (`FORCE RLS`, owner-only) so re-uploading overlapping weekly exports never double-counts hours.
                </p>
                <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: 12.5 }}>
                  <div><span className="badge badge-info">USA Billed</span> Billable project with `US-`/`USA-` prefix or USA region.</div>
                  <div><span className="badge badge-ok">AUS Billed</span> Billable project with `AU-`/`AUS-` prefix, Sydney/Melbourne, or AUS region.</div>
                  <div><span className="badge badge-warn">Pre-Sales / Proposals</span> Tasks matching proposal, bid, RFQ, estimate, or pre-sales.</div>
                  <div><span className="badge">Training &amp; Certs</span> Tasks matching training, workshop, certification, or onboarding.</div>
                  <div><span className="badge">PTO / Leave</span> Vacation, leave, holiday, sick, or time off entries.</div>
                  <div><span className="badge">Internal Admin</span> Non-billable or `INT-`/`OH-` internal overhead codes.</div>
                </div>
              </div>
            </div>
          )}

          {/* TAB 4: TIMESHEET LEDGER */}
          {tab === "ledger" && (
            <div className="card">
              <div className="row between" style={{ marginBottom: 14, gap: 10 }}>
                <div className="search-wrap">
                  <IconSearch />
                  <input type="search" placeholder="Search employee, project, or task…" value={ledgerQ} onChange={(e) => setLedgerQ(e.target.value)} />
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <select style={{ width: 190 }} value={ledgerCat} onChange={(e) => setLedgerCat(e.target.value)}>
                    <option value="ALL">All Categories</option>
                    <option value="billable_usa">USA Billed</option>
                    <option value="billable_aus">AUS Billed</option>
                    <option value="overhead_presales">Pre-Sales / Proposals</option>
                    <option value="overhead_training">Training &amp; Certs</option>
                    <option value="overhead_admin">Internal Admin</option>
                    <option value="pto_leave">PTO / Leave</option>
                  </select>
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Week</th><th>Employee</th><th>Region</th><th>Project</th><th>Task</th><th>Classification</th><th>Hours</th><th>Rate</th></tr></thead>
                  <tbody>
                    {filteredLedger.map((e, i) => (
                      <tr key={e.entry_id || `${e.employee_name}-${i}`}>
                        <td className="mono">{e.week_start}</td>
                        <td style={{ fontWeight: 600 }}>{e.employee_name}</td>
                        <td><span className="badge">{e.employee_region}</span></td>
                        <td><span className="mono" style={{ fontWeight: 700 }}>{e.project_code}</span> <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{e.project_name}</span></td>
                        <td style={{ fontSize: 12.5 }}>{e.task_name}</td>
                        <td><span className="badge badge-info">{e.category_label || e.category}</span></td>
                        <td className="mono">{Number(e.hours).toFixed(2)}h</td>
                        <td className="mono">{Number(e.bill_rate) > 0 ? `$${Number(e.bill_rate).toFixed(0)}` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
