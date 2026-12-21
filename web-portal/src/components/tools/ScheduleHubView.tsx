"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

interface ScheduleTask {
  id: string;
  title: string;
  owner_team: string;
  week: number;
  hours: number;
  depends_on: string[];
}

interface SavedSchedule {
  schedule_id: string;
  title: string;
  weekly_capacity_hours: number;
  has_cycles: boolean;
  warning_count: number;
  created_at: string;
}

export function ScheduleHubView() {
  const [tasks, setTasks] = useState<ScheduleTask[]>([]);
  const [hasCycles, setHasCycles] = useState(false);
  const [capacity, setCapacity] = useState(40);
  const [warnings, setWarnings] = useState<number>(0);
  const [saved, setSaved] = useState<SavedSchedule[]>([]);
  const [title, setTitle] = useState("Q1 Retrofit Plan");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const [sRes, savedRes] = await Promise.all([
        apiFetch<{ tasks: ScheduleTask[]; has_cycles: boolean; weekly_capacity_hours: number; capacity_warnings: unknown[] }>("/tools/schedule-hub/api/schedule"),
        apiFetch<{ schedules: SavedSchedule[] }>("/tools/schedule-hub/api/saved"),
      ]);
      setTasks(sRes.tasks || []);
      setHasCycles(Boolean(sRes.has_cycles));
      setCapacity(sRes.weekly_capacity_hours || 40);
      setWarnings((sRes.capacity_warnings || []).length);
      setSaved(savedRes.schedules || []);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load schedules.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function saveSnapshot() {
    setNotice("");
    setError("");
    try {
      await apiFetch("/tools/schedule-hub/api/save", {
        method: "POST",
        body: JSON.stringify({ title, weekly_capacity_hours: capacity }),
      });
      setNotice("Schedule snapshot saved privately to your account.");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save schedule.");
    }
  }

  async function downloadCsv() {
    const resp = await fetch("/tools/schedule-hub/api/export-csv", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      body: JSON.stringify({}),
    });
    const text = await resp.text();
    const blob = new Blob([text], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "schedule-export.csv";
    a.click();
    URL.revokeObjectURL(url);
  }

  const totalHours = tasks.reduce((s, t) => s + Number(t.hours || 0), 0);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Schedule Hub</h1>
          <p>Milestone timeline, dependency validation, team capacity tracking, and safe CSV export.</p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => void downloadCsv()}>Export Safe CSV</button>
          <input type="text" value={title} onChange={(e) => setTitle(e.target.value)} style={{ width: 200 }} placeholder="Snapshot title" />
          <button className="btn btn-primary" onClick={() => void saveSnapshot()}>Save Snapshot</button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="grid grid-4" style={{ marginBottom: 18 }}>
        <div className="kpi-card">
          <div className="kpi-label">Milestones</div>
          <div className="kpi-value">{tasks.length}</div>
          <div className="kpi-sub">Across 4 weeks</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Effort</div>
          <div className="kpi-value">{totalHours}h</div>
          <div className="kpi-sub">Cap: {capacity}h / week / team</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Dependency Check</div>
          <div className="kpi-value" style={{ fontSize: 18, paddingTop: 6, color: hasCycles ? "var(--danger)" : "var(--success)" }}>
            {hasCycles ? "Cycle Found" : "Healthy"}
          </div>
          <div className="kpi-sub">Topological check</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Capacity Alerts</div>
          <div className="kpi-value" style={{ color: warnings > 0 ? "var(--warn)" : "var(--success)" }}>{warnings}</div>
          <div className="kpi-sub">Over-allocated buckets</div>
        </div>
      </div>

      <div className="card">
        <div className="card-title">
          <span>Project Timeline (Weeks 1–4)</span>
          <span className="badge badge-info">Gantt View</span>
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Milestone</th>
                <th>Team</th>
                <th>Effort</th>
                <th>Depends On</th>
                <th style={{ width: 260 }}>W1 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; W2 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; W3 &nbsp;&nbsp;&nbsp;&nbsp;&nbsp; W4</th>
              </tr>
            </thead>
            <tbody>
              {tasks.map((t) => {
                const wk = Math.max(1, Math.min(4, Number(t.week || 1)));
                return (
                  <tr key={t.id}>
                    <td className="mono" style={{ fontWeight: 700 }}>{t.id}</td>
                    <td style={{ fontWeight: 500 }}>{t.title}</td>
                    <td><span className="badge">{t.owner_team}</span></td>
                    <td className="mono">{t.hours}h</td>
                    <td className="mono">{t.depends_on?.length ? t.depends_on.join(", ") : "—"}</td>
                    <td>
                      <div className="gantt-grid">
                        <div className="gantt-bar" style={{ gridColumn: `${wk} / span 1` }} />
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div className="card-title">
          <span>My Saved Schedules</span>
          <span className="badge">{saved.length}</span>
        </div>
        {saved.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: 13, margin: 0 }}>No saved schedule snapshots yet. Click “Save Snapshot” above to store one privately.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Title</th><th>Capacity</th><th>Dependencies</th><th>Warnings</th><th>Saved</th></tr>
              </thead>
              <tbody>
                {saved.map((s) => (
                  <tr key={s.schedule_id}>
                    <td style={{ fontWeight: 600 }}>{s.title}</td>
                    <td className="mono">{s.weekly_capacity_hours}h/wk</td>
                    <td><span className={`badge ${s.has_cycles ? "badge-deny" : "badge-ok"}`}>{s.has_cycles ? "cycle" : "clean"}</span></td>
                    <td>{s.warning_count}</td>
                    <td className="mono">{s.created_at.slice(0, 16).replace("T", " ")}Z</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
