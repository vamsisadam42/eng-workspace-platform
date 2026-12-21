"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { IconPlus, IconTrash } from "@/components/Icons";
import { apiFetch, PrivateTask } from "@/lib/api";

export default function TasksPage() {
  const { user, loading } = useAuth();
  const [tasks, setTasks] = useState<PrivateTask[]>([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [title, setTitle] = useState("");
  const [status, setStatus] = useState<PrivateTask["status"]>("todo");
  const [progress, setProgress] = useState(0);
  const [dueDate, setDueDate] = useState("");
  const [notes, setNotes] = useState("");

  const loadTasks = useCallback(async () => {
    try {
      const res = await apiFetch<{ tasks: PrivateTask[] }>("/api/v1/tasks");
      setTasks(res.tasks);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load tasks.");
    }
  }, []);

  useEffect(() => {
    if (user) void loadTasks();
  }, [user, loadTasks]);

  async function onCreate(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      await apiFetch("/api/v1/tasks", {
        method: "POST",
        body: JSON.stringify({ title, status, progress_pct: progress, due_date: dueDate || null, private_notes: notes }),
      });
      setTitle(""); setStatus("todo"); setProgress(0); setDueDate(""); setNotes("");
      setNotice("Task added to your private workspace.");
      await loadTasks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create task.");
    }
  }

  async function onUpdateStatus(task: PrivateTask, nextStatus: PrivateTask["status"]) {
    try {
      const pct = nextStatus === "done" ? 100 : task.progress_pct;
      await apiFetch(`/api/v1/tasks/${task.task_id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus, progress_pct: pct }),
      });
      await loadTasks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task.");
    }
  }

  async function onDelete(taskId: string) {
    try {
      await apiFetch(`/api/v1/tasks/${taskId}`, { method: "DELETE" });
      await loadTasks();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete task.");
    }
  }

  if (loading) return <div className="card">Loading…</div>;
  if (!user) return <div className="card"><p>Please sign in to view your tasks.</p><Link href="/login" className="btn btn-primary">Sign in</Link></div>;

  const counts = {
    todo: tasks.filter((t) => t.status === "todo").length,
    in_progress: tasks.filter((t) => t.status === "in_progress").length,
    blocked: tasks.filter((t) => t.status === "blocked").length,
    done: tasks.filter((t) => t.status === "done").length,
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>My Tasks</h1>
          <p>Personal engineering tasks visible strictly to you.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="grid grid-4" style={{ marginBottom: 18 }}>
        <div className="kpi-card"><div className="kpi-label">To Do</div><div className="kpi-value">{counts.todo}</div></div>
        <div className="kpi-card"><div className="kpi-label">In Progress</div><div className="kpi-value" style={{ color: "var(--primary)" }}>{counts.in_progress}</div></div>
        <div className="kpi-card"><div className="kpi-label">Blocked</div><div className="kpi-value" style={{ color: "var(--danger)" }}>{counts.blocked}</div></div>
        <div className="kpi-card"><div className="kpi-label">Completed</div><div className="kpi-value" style={{ color: "var(--success)" }}>{counts.done}</div></div>
      </div>

      <div className="grid grid-est">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Task List</span><span className="badge badge-info">{tasks.length}</span></div>
          {tasks.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: 13, margin: 0 }}>No private tasks yet for your account.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Task</th><th>Status</th><th style={{ width: 150 }}>Progress</th><th>Due</th><th style={{ width: 46 }} /></tr></thead>
                <tbody>
                  {tasks.map((t) => (
                    <tr key={t.task_id}>
                      <td>
                        <div style={{ fontWeight: 600 }}>{t.title}</div>
                        {t.private_notes && <div style={{ fontSize: 12, color: "var(--text-muted)", marginTop: 3 }}>{t.private_notes}</div>}
                      </td>
                      <td>
                        <select value={t.status} onChange={(e) => void onUpdateStatus(t, e.target.value as PrivateTask["status"])} style={{ width: 128 }}>
                          <option value="todo">To Do</option>
                          <option value="in_progress">In Progress</option>
                          <option value="blocked">Blocked</option>
                          <option value="done">Done</option>
                        </select>
                      </td>
                      <td>
                        <div className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
                          <div className="bar-track">
                            <div className={`bar-fill ${t.progress_pct === 100 ? "bar-ok" : t.status === "blocked" ? "bar-danger" : ""}`} style={{ width: `${t.progress_pct}%` }} />
                          </div>
                          <span className="mono" style={{ fontSize: 11.5 }}>{t.progress_pct}%</span>
                        </div>
                      </td>
                      <td className="mono" style={{ whiteSpace: "nowrap" }}>{t.due_date || "—"}</td>
                      <td>
                        <button className="btn btn-ghost btn-sm" onClick={() => void onDelete(t.task_id)} aria-label="Delete task"><IconTrash /></button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span><IconPlus size={14} /> New Private Task</span></div>
          <form onSubmit={(e) => void onCreate(e)}>
            <div className="field"><label htmlFor="t-title">Title</label><input id="t-title" type="text" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Inspect seal alignment" required /></div>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field">
                <label htmlFor="t-status">Status</label>
                <select id="t-status" value={status} onChange={(e) => setStatus(e.target.value as PrivateTask["status"])}>
                  <option value="todo">To Do</option>
                  <option value="in_progress">In Progress</option>
                  <option value="blocked">Blocked</option>
                  <option value="done">Done</option>
                </select>
              </div>
              <div className="field"><label htmlFor="t-pct">Progress (%)</label><input id="t-pct" type="number" min={0} max={100} value={progress} onChange={(e) => setProgress(Number(e.target.value))} /></div>
            </div>
            <div className="field"><label htmlFor="t-due">Due Date</label><input id="t-due" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} /></div>
            <div className="field"><label htmlFor="t-notes">Private Notes</label><textarea id="t-notes" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Only visible to you…" /></div>
            <button type="submit" className="btn btn-primary" style={{ width: "100%" }}>Create Task</button>
          </form>
        </div>
      </div>
    </div>
  );
}
