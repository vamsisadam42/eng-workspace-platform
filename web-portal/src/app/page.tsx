"use client";

import Link from "next/link";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { IconSearch, ToolIcon } from "@/components/Icons";
import { apiFetch, CatalogApp, PrivateTask, ReviewSnapshot } from "@/lib/api";

const DISPLAY_OVERRIDES: Record<string, { title: string; subtitle: string }> = {
  "assistant-ui": { title: "Engineering Assistant", subtitle: "Ask questions across approved SOPs, lockout rules, and governance policies with verified citations." },
  "catalog-sample": { title: "Parts & Standards", subtitle: "Search standardized pumps, valves, seals, sensors, and vendor lead times." },
  "schedule-hub": { title: "Schedule Hub", subtitle: "Plan project milestones with Gantt timelines, cycle checks, and team capacity tracking." },
  "cost-estimator": { title: "Cost Estimator", subtitle: "Build Bill of Materials estimates with verified decimal math and saved snapshots." },
  "compliance-assist": { title: "Compliance & QA", subtitle: "Submit requirement evidence records and monitor control family coverage." },
  "ops-reports": { title: "Plant Operations", subtitle: "Monitor live site equipment status and utilization metrics across facilities." },
  "job-runner": { title: "Automation Jobs", subtitle: "Run approved validation workflows and inspect persisted execution history." },
  "vm-access-stub": { title: "Lab Access", subtitle: "Review role-based engineering lab VM entitlement requests." },
};

export default function HomePage() {
  const { user, loading } = useAuth();
  const [apps, setApps] = useState<CatalogApp[]>([]);
  const [taskCount, setTaskCount] = useState(0);
  const [reviewCount, setReviewCount] = useState(0);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    Promise.all([
      apiFetch<{ apps: CatalogApp[] }>("/api/v1/catalog"),
      apiFetch<{ tasks: PrivateTask[] }>("/api/v1/tasks"),
      apiFetch<{ reviews: ReviewSnapshot[] }>("/api/v1/reviews"),
    ])
      .then(([cat, t, r]) => {
        setApps(cat.apps);
        setTaskCount(t.tasks.length);
        setReviewCount(r.reviews.filter((x) => !x.revoked_at).length);
        setError("");
      })
      .catch((err: Error) => setError(err.message));
  }, [user]);

  if (loading) return <div className="card">Loading your workspace…</div>;

  if (!user) {
    return (
      <div className="card" style={{ maxWidth: 640, margin: "40px auto", textAlign: "center", padding: 36 }}>
        <div className="brand-mark" style={{ margin: "0 auto 14px", width: 48, height: 48, fontSize: 18 }}>EW</div>
        <h1 style={{ margin: "0 0 8px" }}>Engineering Hub</h1>
        <p style={{ color: "var(--text-muted)", margin: "0 0 20px" }}>
          Sign in to access your tasks, reviews, cost estimates, schedules, and engineering knowledge assistant.
        </p>
        <Link href="/login" className="btn btn-primary">Sign in to Workspace</Link>
      </div>
    );
  }

  const firstName = user.display_name.replace(/\s*\(Synthetic\)/i, "").split(" ")[0] || user.username;
  const q = search.trim().toLowerCase();
  const filteredApps = apps.filter((a) => {
    const ov = DISPLAY_OVERRIDES[a.app_slug];
    const hay = `${ov?.title || a.display_name} ${ov?.subtitle || a.description || ""} ${a.owner_team}`.toLowerCase();
    return !q || hay.includes(q);
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Welcome back, {firstName}</h1>
          <p>Your authorized engineering applications, private tasks, and active reviews in one workspace.</p>
        </div>
        <div className="row">
          <Link href="/tools/assistant-ui" className="btn btn-primary">Ask Engineering Assistant</Link>
          <Link href="/tasks" className="btn">New Task</Link>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid grid-4" style={{ marginBottom: 24 }}>
        <div className="kpi-card">
          <div className="kpi-label">Available Apps</div>
          <div className="kpi-value">{apps.length}</div>
          <div className="kpi-sub">Authorized for your role</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">My Open Tasks</div>
          <div className="kpi-value">{taskCount}</div>
          <div className="kpi-sub">Private to you only</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Active Reviews</div>
          <div className="kpi-value">{reviewCount}</div>
          <div className="kpi-sub">Immutable snapshots</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Workspace Mode</div>
          <div className="kpi-value" style={{ fontSize: 19, paddingTop: 4 }}>Protected</div>
          <div className="kpi-sub">Row-level isolation active</div>
        </div>
      </div>

      <div className="row between" style={{ marginBottom: 14 }}>
        <h2 style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>Applications</h2>
        <div className="search-wrap">
          <IconSearch />
          <input
            type="search"
            placeholder="Filter applications…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="grid grid-3">
        {filteredApps.map((app) => {
          const ov = DISPLAY_OVERRIDES[app.app_slug];
          return (
            <Link
              key={app.app_slug}
              href={app.route_prefix}
              className="card card-interactive"
              style={{ marginBottom: 0, display: "flex", flexDirection: "column", color: "inherit" }}
            >
              <div className="row between" style={{ marginBottom: 12 }}>
                <div className="icon-box">
                  <ToolIcon slug={app.app_slug} size={18} />
                </div>
                <span className={`badge ${app.status === "stub" ? "badge-warn" : "badge-ok"}`}>
                  {app.status === "stub" ? "Preview" : "Active"}
                </span>
              </div>
              <div style={{ fontSize: 15.5, fontWeight: 700, marginBottom: 4 }}>
                {ov?.title || app.display_name}
              </div>
              <p style={{ fontSize: 13, color: "var(--text-muted)", margin: "0 0 14px", flexGrow: 1 }}>
                {ov?.subtitle || app.description}
              </p>
              <div className="row between" style={{ fontSize: 12, color: "var(--text-muted)", borderTop: "1px solid var(--border)", paddingTop: 10 }}>
                <span>Team: {app.owner_team}</span>
                <span style={{ color: "var(--primary)", fontWeight: 600 }}>Open →</span>
              </div>
            </Link>
          );
        })}
      </div>
    </div>
  );
}
