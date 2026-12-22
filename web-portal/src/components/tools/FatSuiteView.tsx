"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

const API = "/tools/workspace-suite/api/fat";

type TabKey = "projects" | "execute" | "punchlist" | "report";

interface FatEngineMeta { label: string; desc: string }
interface FatProject { fat_id: string; project_code: string; system_name: string; client_name: string; engines: string[]; status: string; created_by: string; created_at: string | null }
interface FatTest { test_id: string; engine_key: string; category: string; test_code: string; title: string; acceptance_criteria: string; result: "pending" | "pass" | "fail" | "na"; actual_reading: string; notes: string; executed_by: string | null; executed_at: string | null }
interface FatPunch { punch_id: string; test_code: string; severity: "critical" | "major" | "minor"; description: string; owner_team: string; status: "open" | "in_progress" | "closed"; created_by: string; closed_by: string | null; created_at: string | null }
interface FatSummary { total_tests: number; passed: number; failed: number; na: number; pending: number; progress_pct: number; pass_rate_pct: number; open_punch_total: number; open_critical: number; open_major: number; open_minor: number; ready_for_sat: boolean }
interface FatDetail { project: FatProject; tests: FatTest[]; punchlist: FatPunch[]; summary: FatSummary }

export function FatSuiteView() {
  const [tab, setTab] = useState<TabKey>("projects");
  const [engines, setEngines] = useState<Record<string, FatEngineMeta>>({});
  const [projects, setProjects] = useState<FatProject[]>([]);
  const [detail, setDetail] = useState<FatDetail | null>(null);
  const [engineFilter, setEngineFilter] = useState("ALL");
  const [resultFilter, setResultFilter] = useState("ALL");
  const [readings, setReadings] = useState<Record<string, string>>({});
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  // Create form
  const [projCode, setProjCode] = useState("FAT-2026-019");
  const [sysName, setSysName] = useState("Cooling-Loop-A Skid & PLC Control");
  const [clientName, setClientName] = useState("Apex Biopharma Inc.");
  const [selEngines, setSelEngines] = useState<string[]>(["plc_controls", "scada_hmi", "skid_mechanical", "mes_integration"]);

  // Punch form
  const [pCode, setPCode] = useState("");
  const [pSev, setPSev] = useState<"critical" | "major" | "minor">("major");
  const [pTeam, setPTeam] = useState("automation");
  const [pDesc, setPDesc] = useState("");

  const loadDetail = useCallback(async (fatId: string) => {
    try {
      const d = await apiFetch<FatDetail>(`${API}/detail?fat_id=${encodeURIComponent(fatId)}`);
      setDetail(d);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load FAT package.");
    }
  }, []);

  const loadProjects = useCallback(async () => {
    try {
      const r = await apiFetch<{ projects: FatProject[]; engines: Record<string, FatEngineMeta> }>(`${API}/projects`);
      setProjects(r.projects || []);
      setEngines(r.engines || {});
      if (r.projects?.[0] && !detail) {
        await loadDetail(r.projects[0].fat_id);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load FAT projects.");
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => { void loadProjects(); }, [loadProjects]);

  async function createPackage(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      const d = await apiFetch<FatDetail>(`${API}/projects`, {
        method: "POST",
        body: JSON.stringify({ project_code: projCode, system_name: sysName, client_name: clientName, engines: selEngines }),
      });
      setDetail(d);
      setProjects((prev) => [d.project, ...prev]);
      setNotice(`Created ${d.project.project_code} with ${d.tests.length} automated FAT tests across ${d.project.engines.length} engine(s).`);
      setTab("execute");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create FAT package.");
    }
  }

  async function markTest(t: FatTest, result: "pass" | "fail" | "na") {
    setError(""); setNotice("");
    try {
      const d = await apiFetch<FatDetail>(`${API}/test`, {
        method: "POST",
        body: JSON.stringify({
          test_id: t.test_id,
          result,
          actual_reading: readings[t.test_id] ?? t.actual_reading,
          notes: result === "fail" ? "Logged during field tablet FAT execution" : "",
          auto_punch: result === "fail",
        }),
      });
      setDetail(d);
      setNotice(result === "fail" ? `${t.test_code} marked FAIL — Appendix D punch item auto-created.` : `${t.test_code} marked ${result.toUpperCase()}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  }

  async function addPunch(e: React.FormEvent) {
    e.preventDefault();
    if (!detail || !pDesc.trim()) return;
    setError(""); setNotice("");
    try {
      const d = await apiFetch<FatDetail>(`${API}/punch`, {
        method: "POST",
        body: JSON.stringify({ fat_id: detail.project.fat_id, test_code: pCode, severity: pSev, owner_team: pTeam, description: pDesc }),
      });
      setDetail(d);
      setPDesc(""); setPCode("");
      setNotice("Added Appendix D punch list item.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to add punch item.");
    }
  }

  async function setPunchStatus(pid: string, status: "open" | "in_progress" | "closed") {
    setError(""); setNotice("");
    try {
      const d = await apiFetch<FatDetail>(`${API}/punch/status`, {
        method: "POST",
        body: JSON.stringify({ punch_id: pid, status }),
      });
      setDetail(d);
      setNotice(`Punch item updated to ${status}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed.");
    }
  }

  const s = detail?.summary;
  const visibleTests = (detail?.tests || []).filter((t) => {
    const mEng = engineFilter === "ALL" || t.engine_key === engineFilter;
    const mRes = resultFilter === "ALL" || t.result === resultFilter;
    return mEng && mRes;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>FAT Document &amp; Execution Suite</h1>
          <p>Automated checksheet generation (34 test types, 4 engines), field tablet execution mode, and live Appendix D punch list tracking.</p>
        </div>
        {detail && (
          <div className="row" style={{ gap: 8 }}>
            <a className="btn btn-sm" href={`${API}/export-csv?fat_id=${detail.project.fat_id}`}>Export CSV</a>
            <a className="btn btn-primary btn-sm" href={`${API}/export-md?fat_id=${detail.project.fat_id}`}>Export Report (.md)</a>
          </div>
        )}
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {/* KPI Strip */}
      <div className="grid grid-5" style={{ marginBottom: 16 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#1d6fe8" }}>
          <span className="kpi-label">Execution Progress</span>
          <div className="kpi-value">{s ? `${s.progress_pct}%` : "—"}</div>
          <span className="kpi-sub">{s ? `${s.pending} pending of ${s.total_tests}` : "Select package"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <span className="kpi-label">Passed / Rate</span>
          <div className="kpi-value">{s ? `${s.passed}` : "—"}</div>
          <span className="kpi-sub">{s ? `${s.pass_rate_pct}% pass rate` : "—"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#ef4444" }}>
          <span className="kpi-label">Failed Tests</span>
          <div className="kpi-value">{s ? s.failed : "—"}</div>
          <span className="kpi-sub">Auto-logs Appendix D</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <span className="kpi-label">Open Punch List</span>
          <div className="kpi-value">{s ? s.open_punch_total : "—"}</div>
          <span className="kpi-sub">{s ? `${s.open_critical} Crit · ${s.open_major} Maj` : "—"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: s?.ready_for_sat ? "#10b981" : "#64748b" }}>
          <span className="kpi-label">SAT Readiness</span>
          <div className="kpi-value" style={{ fontSize: 18 }}>{s ? (s.ready_for_sat ? "READY" : "HOLD") : "—"}</div>
          <span className="kpi-sub">{detail ? detail.project.project_code : "No package"}</span>
        </div>
      </div>

      {/* Tabs */}
      <div className="row" style={{ gap: 6, marginBottom: 16 }}>
        <button className={`chip ${tab === "projects" ? "active" : ""}`} onClick={() => setTab("projects")}>1. Projects &amp; Generator ({projects.length})</button>
        <button className={`chip ${tab === "execute" ? "active" : ""}`} onClick={() => setTab("execute")} disabled={!detail}>2. Field Tablet Mode</button>
        <button className={`chip ${tab === "punchlist" ? "active" : ""}`} onClick={() => setTab("punchlist")} disabled={!detail}>3. Appendix D Punch List ({s?.open_punch_total || 0})</button>
        <button className={`chip ${tab === "report" ? "active" : ""}`} onClick={() => setTab("report")} disabled={!detail}>4. Report &amp; Sign-off</button>
      </div>

      {/* TAB 1: PROJECTS & PROTOCOL GENERATOR */}
      {tab === "projects" && (
        <div className="grid grid-est">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Generate New FAT Protocol Package</span></div>
            <form onSubmit={(e) => void createPackage(e)}>
              <div className="grid grid-2" style={{ gap: 10 }}>
                <div className="field"><label>Project / FAT Code</label><input type="text" value={projCode} onChange={(e) => setProjCode(e.target.value)} required /></div>
                <div className="field"><label>Client Name</label><input type="text" value={clientName} onChange={(e) => setClientName(e.target.value)} required /></div>
              </div>
              <div className="field"><label>System / Equipment Name</label><input type="text" value={sysName} onChange={(e) => setSysName(e.target.value)} required /></div>
              <div className="field">
                <label>Select Test Engines (34 checksheets total)</label>
                <div className="grid grid-2" style={{ gap: 8 }}>
                  {Object.entries(engines).map(([key, meta]) => (
                    <label key={key} style={{ padding: 10, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", display: "flex", gap: 8, alignItems: "flex-start", cursor: "pointer" }}>
                      <input
                        type="checkbox"
                        style={{ width: 16, height: 16, marginTop: 2 }}
                        checked={selEngines.includes(key)}
                        onChange={(e) => setSelEngines((prev) => e.target.checked ? [...prev, key] : prev.filter((x) => x !== key))}
                      />
                      <div>
                        <div style={{ fontWeight: 700, fontSize: 12.5 }}>{meta.label}</div>
                        <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{meta.desc}</div>
                      </div>
                    </label>
                  ))}
                </div>
              </div>
              <button type="submit" className="btn btn-primary">Generate FAT Package →</button>
            </form>
          </div>

          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Saved FAT Packages</span></div>
            {projects.length === 0 ? (
              <p style={{ color: "var(--text-muted)", fontSize: 13, margin: 0 }}>No FAT packages yet. Generate one on the left to start tablet testing.</p>
            ) : (
              <div className="spoke-list">
                {projects.map((p) => (
                  <div key={p.fat_id} className="spoke-row" style={{ padding: 12 }}>
                    <div className="spoke-body">
                      <div className="spoke-head">
                        <strong className="mono">{p.project_code}</strong>
                        <span className="badge badge-info">{p.engines.length} engines</span>
                      </div>
                      <div style={{ fontSize: 12.5 }}>{p.system_name} · {p.client_name}</div>
                    </div>
                    <button className="btn btn-primary btn-sm" onClick={() => { void loadDetail(p.fat_id); setTab("execute"); }}>Open →</button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: FIELD TABLET EXECUTION MODE */}
      {tab === "execute" && detail && (
        <div className="card">
          <div className="row between" style={{ marginBottom: 12, gap: 10 }}>
            <div className="row" style={{ gap: 6 }}>
              {["ALL", ...detail.project.engines].map((ek) => (
                <button key={ek} className={`chip ${engineFilter === ek ? "active" : ""}`} onClick={() => setEngineFilter(ek)}>
                  {ek === "ALL" ? "All Engines" : (engines[ek]?.label || ek)}
                </button>
              ))}
            </div>
            <select style={{ width: 150 }} value={resultFilter} onChange={(e) => setResultFilter(e.target.value)}>
              <option value="ALL">All Statuses</option>
              <option value="pending">Pending</option>
              <option value="pass">Pass</option>
              <option value="fail">Fail</option>
              <option value="na">N/A</option>
            </select>
          </div>
          <div className="bar-track" style={{ marginBottom: 16 }}>
            <div className="bar-fill bar-ok" style={{ width: `${detail.summary.progress_pct}%` }} />
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {visibleTests.map((t) => (
              <div key={t.test_id} style={{ padding: 14, borderRadius: 10, background: "var(--surface-alt)", border: `1px solid ${t.result === "fail" ? "var(--danger)" : t.result === "pass" ? "var(--success)" : "var(--border)"}` }}>
                <div className="row between" style={{ marginBottom: 6, gap: 10 }}>
                  <div>
                    <span className="mono" style={{ fontWeight: 800, marginRight: 8 }}>{t.test_code}</span>
                    <strong style={{ fontSize: 14 }}>{t.title}</strong>
                    <span className="route-chip" style={{ marginLeft: 8 }}>{t.category}</span>
                  </div>
                  <span className={`badge ${t.result === "pass" ? "badge-ok" : t.result === "fail" ? "badge-deny" : t.result === "na" ? "" : "badge-warn"}`}>{t.result.toUpperCase()}</span>
                </div>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 10 }}>
                  <strong>Criteria:</strong> {t.acceptance_criteria}
                  {t.executed_by && <span className="mono" style={{ marginLeft: 10, fontSize: 11, color: "var(--text-muted)" }}>Last: {t.executed_by}</span>}
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <input
                    type="text"
                    placeholder="Measured reading / value (e.g., 24.1 VDC, 1.2 bar)…"
                    style={{ flex: 1, minWidth: 200 }}
                    value={readings[t.test_id] ?? t.actual_reading}
                    onChange={(e) => setReadings((p) => ({ ...p, [t.test_id]: e.target.value }))}
                  />
                  <button className="btn btn-sm" style={{ background: "var(--success)", borderColor: "var(--success)", color: "#fff", minWidth: 74 }} onClick={() => void markTest(t, "pass")}>PASS</button>
                  <button className="btn btn-danger btn-sm" style={{ minWidth: 74 }} onClick={() => void markTest(t, "fail")}>FAIL</button>
                  <button className="btn btn-sm" style={{ minWidth: 64 }} onClick={() => void markTest(t, "na")}>N/A</button>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 3: APPENDIX D PUNCH LIST */}
      {tab === "punchlist" && detail && (
        <div className="grid grid-est">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Appendix D — Live Punch List</span><span className="badge badge-warn">{detail.summary.open_punch_total} Open</span></div>
            {detail.punchlist.length === 0 ? (
              <p style={{ fontSize: 13, color: "var(--text-muted)", margin: 0 }}>No punch list items yet. Failing a test in Field Tablet Mode automatically logs one here.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Test</th><th>Severity</th><th>Description</th><th>Owner</th><th>Status</th><th>Action</th></tr></thead>
                  <tbody>
                    {detail.punchlist.map((p) => (
                      <tr key={p.punch_id}>
                        <td className="mono" style={{ fontWeight: 700 }}>{p.test_code || "GEN"}</td>
                        <td><span className={`badge ${p.severity === "critical" ? "badge-deny" : p.severity === "major" ? "badge-warn" : "badge-info"}`}>{p.severity}</span></td>
                        <td style={{ fontSize: 12.5 }}>{p.description}</td>
                        <td>{p.owner_team}</td>
                        <td><span className={`badge ${p.status === "closed" ? "badge-ok" : p.status === "in_progress" ? "badge-info" : "badge-warn"}`}>{p.status}</span></td>
                        <td>
                          {p.status !== "closed" ? (
                            <div className="row" style={{ gap: 4 }}>
                              {p.status === "open" && <button className="btn btn-sm" onClick={() => void setPunchStatus(p.punch_id, "in_progress")}>Start</button>}
                              <button className="btn btn-primary btn-sm" onClick={() => void setPunchStatus(p.punch_id, "closed")}>Close</button>
                            </div>
                          ) : (
                            <span className="mono" style={{ fontSize: 11 }}>{p.closed_by}</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Log Manual Punch Item</span></div>
            <form onSubmit={(e) => void addPunch(e)}>
              <div className="field"><label>Related Test Code (optional)</label><input type="text" placeholder="e.g., PLC-07" value={pCode} onChange={(e) => setPCode(e.target.value)} /></div>
              <div className="field">
                <label>Severity</label>
                <select value={pSev} onChange={(e) => setPSev(e.target.value as "critical" | "major" | "minor")}>
                  <option value="critical">Critical (Blocks SAT)</option>
                  <option value="major">Major</option>
                  <option value="minor">Minor</option>
                </select>
              </div>
              <div className="field"><label>Owner Team</label><input type="text" value={pTeam} onChange={(e) => setPTeam(e.target.value)} /></div>
              <div className="field"><label>Issue Description</label><textarea rows={3} value={pDesc} onChange={(e) => setPDesc(e.target.value)} required /></div>
              <button type="submit" className="btn btn-primary" style={{ width: "100%" }}>Add Punch Item</button>
            </form>
          </div>
        </div>
      )}

      {/* TAB 4: REPORT & EXPORT */}
      {tab === "report" && detail && (
        <div className="card">
          <div className="card-title">
            <span>FAT Execution Summary — {detail.project.project_code}</span>
            <div className="row" style={{ gap: 8 }}>
              <a className="btn btn-sm" href={`${API}/export-csv?fat_id=${detail.project.fat_id}`}>Download Safe CSV</a>
              <a className="btn btn-primary btn-sm" href={`${API}/export-md?fat_id=${detail.project.fat_id}`}>Download Markdown Report</a>
            </div>
          </div>
          <div className={`alert ${detail.summary.ready_for_sat ? "alert-success" : "alert-info"}`}>
            <strong>SAT Readiness Gate:</strong> {detail.summary.ready_for_sat ? "ALL TESTS PASSED & ZERO CRITICAL PUNCH ITEMS — READY FOR SAT" : `${detail.summary.pending} pending, ${detail.summary.failed} failed, ${detail.summary.open_critical} critical punch items remaining.`}
          </div>
          <div className="grid grid-3" style={{ gap: 12, fontSize: 13 }}>
            <div style={{ padding: 14, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}><strong>Prepared / Executed By</strong><div style={{ marginTop: 18, borderBottom: "1px solid var(--border-strong)" }} /></div>
            <div style={{ padding: 14, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}><strong>QA Reviewer Approval</strong><div style={{ marginTop: 18, borderBottom: "1px solid var(--border-strong)" }} /></div>
            <div style={{ padding: 14, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}><strong>Client Witness Sign-off</strong><div style={{ marginTop: 18, borderBottom: "1px solid var(--border-strong)" }} /></div>
          </div>
        </div>
      )}
    </div>
  );
}
