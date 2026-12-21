"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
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
    setError("");
    setNotice("");
    try {
      await apiFetch("/api/v1/tasks", {
        method: "POST",
        body: JSON.stringify({
          title,
          status,
          progress_pct: progress,
          due_date: dueDate || null,
          private_notes: notes,
        }),
      });
      setTitle("");
      setStatus("todo");
      setProgress(0);
      setDueDate("");
      setNotes("");
      setNotice("Private task created (visible strictly to you via FORCE RLS).");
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

  if (loading) return <div className="card">Loading...</div>;
  if (!user) {
    return (
      <div className="card">
        <p>Please sign in to access your private tasks.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h1>My Tasks (Owner-Only)</h1>
        <p>Stored under PostgreSQL FORCE RLS. Even platform_admin and peers cannot read or modify your tasks.</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="card">
        <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Create Private Task</h2>
        <form onSubmit={(e) => void onCreate(e)}>
          <div className="grid grid-2">
            <div className="field">
              <label htmlFor="t-title">Title</label>
              <input id="t-title" type="text" value={title} onChange={(e) => setTitle(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="t-due">Due Date (optional)</label>
              <input id="t-due" type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
            </div>
          </div>
          <div className="grid grid-2">
            <div className="field">
              <label htmlFor="t-status">Status</label>
              <select id="t-status" value={status} onChange={(e) => setStatus(e.target.value as PrivateTask["status"])}>
                <option value="todo">todo</option>
                <option value="in_progress">in_progress</option>
                <option value="blocked">blocked</option>
                <option value="done">done</option>
              </select>
            </div>
            <div className="field">
              <label htmlFor="t-pct">Progress ({progress}%)</label>
              <input id="t-pct" type="number" min={0} max={100} value={progress} onChange={(e) => setProgress(Number(e.target.value))} />
            </div>
          </div>
          <div className="field">
            <label htmlFor="t-notes">Private Notes (never written to audit logs)</label>
            <textarea id="t-notes" value={notes} onChange={(e) => setNotes(e.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary">Add Task</button>
        </form>
      </div>

      <div className="card">
        <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Your Tasks ({tasks.length})</h2>
        {tasks.length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No private tasks yet for {user.username}.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Title &amp; Private Notes</th>
                  <th>Status</th>
                  <th>Progress</th>
                  <th>Due</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {tasks.map((t) => (
                  <tr key={t.task_id}>
                    <td>
                      <div style={{ fontWeight: 600 }}>{t.title}</div>
                      {t.private_notes && (
                        <div style={{ fontSize: 12.5, color: "var(--text-muted)", marginTop: 4 }}>{t.private_notes}</div>
                      )}
                    </td>
                    <td>
                      <select
                        value={t.status}
                        onChange={(e) => void onUpdateStatus(t, e.target.value as PrivateTask["status"])}
                        style={{ width: 130 }}
                      >
                        <option value="todo">todo</option>
                        <option value="in_progress">in_progress</option>
                        <option value="blocked">blocked</option>
                        <option value="done">done</option>
                      </select>
                    </td>
                    <td>{t.progress_pct}%</td>
                    <td className="mono">{t.due_date || "—"}</td>
                    <td>
                      <button className="btn btn-danger btn-sm" onClick={() => void onDelete(t.task_id)}>
                        Delete
                      </button>
                    </td>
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
