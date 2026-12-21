"use client";

import Link from "next/link";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch, AuditEvent } from "@/lib/api";

export default function AuditPage() {
  const { user, loading } = useAuth();
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    apiFetch<{ events: AuditEvent[] }>("/api/v1/audit?limit=100")
      .then((res) => {
        setEvents(res.events);
        setError("");
      })
      .catch((err: Error) => {
        setEvents([]);
        setError(err.message);
      });
  }, [user]);

  if (loading) return <div className="card">Loading...</div>;
  if (!user) {
    return (
      <div className="card">
        <p>Please sign in as <span className="mono">platform_admin</span> to view sanitized audit logs.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h1>Audit Log (Admin-Only)</h1>
        <p>Append-only sanitized security events enforced by PostgreSQL FORCE RLS. Unauthorized reads log a deny event.</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {!error && (
        <div className="card">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Occurred At</th>
                  <th>Action</th>
                  <th>Outcome</th>
                  <th>Target</th>
                  <th>Actor</th>
                  <th>Safe Metadata</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev) => (
                  <tr key={ev.event_id}>
                    <td className="mono">{ev.occurred_at.slice(0, 19).replace("T", " ")}Z</td>
                    <td className="mono">{ev.action}</td>
                    <td>
                      <span className={`badge ${ev.outcome === "allow" ? "badge-ok" : ev.outcome === "deny" ? "badge-deny" : "badge-warn"}`}>
                        {ev.outcome}
                      </span>
                    </td>
                    <td className="mono">{ev.target_type}:{ev.target_id || "—"}</td>
                    <td className="mono">{ev.actor_user_id ? ev.actor_user_id.slice(0, 8) : "anon"}</td>
                    <td className="mono">{JSON.stringify(ev.safe_metadata)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
