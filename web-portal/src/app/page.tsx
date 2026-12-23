"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { IconCalc, IconPulse, IconReview, IconSearch, IconShield, IconTasks } from "@/components/Icons";
import { apiFetch, PrivateTask, ReviewSnapshot } from "@/lib/api";

export default function HomePage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [tasks, setTasks] = useState<PrivateTask[]>([]);
  const [reviews, setReviews] = useState<ReviewSnapshot[]>([]);
  const [quickAsk, setQuickAsk] = useState("");
  const [error, setError] = useState("");
  const [todayLabel, setTodayLabel] = useState("");

  useEffect(() => {
    const now = new Date();
    setTodayLabel(now.toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long", year: "numeric" }));
  }, []);

  useEffect(() => {
    if (!user) return;
    Promise.all([
      apiFetch<{ tasks: PrivateTask[] }>("/api/v1/tasks"),
      apiFetch<{ reviews: ReviewSnapshot[] }>("/api/v1/reviews"),
    ])
      .then(([t, r]) => {
        setTasks(t.tasks || []);
        setReviews(r.reviews || []);
        setError("");
      })
      .catch((e: Error) => setError(e.message));
  }, [user]);

  if (loading) return <div className="card">Loading dashboard…</div>;

  if (!user) {
    return (
      <div className="dash-banner" style={{ padding: 36, marginTop: 28 }}>
        <div>
          <h2 style={{ fontSize: 28, marginBottom: 8 }}>Engineering Workspace Hub</h2>
          <p>Sign in to manage proposals, projects, validation, timesheets, reviews, and AI knowledge search.</p>
        </div>
        <Link href="/login" className="btn-banner-white">Sign in →</Link>
      </div>
    );
  }

  const firstName = user.display_name.replace(/\s*\(Synthetic\)/i, "").split(" ")[0] || user.username;
  const fullName = user.display_name.replace(/\s*\(Synthetic\)/i, "");
  const openTasks = tasks.filter((t) => t.status !== "done");
  const doneTasks = tasks.filter((t) => t.status === "done");
  const activeReviews = reviews.filter((r) => !r.revoked_at);
  const needsAttentionCount = openTasks.length + activeReviews.length;
  const isPriv = user.platform_role === "app_owner" || user.platform_role === "platform_admin";
  const rolePretty =
    user.platform_role === "platform_admin"
      ? "Platform Administrator"
      : user.platform_role === "app_owner"
        ? "Engineering Lead / App Owner"
        : "Project Engineer";

  return (
    <div>
      {/* Clean Page Header (Exact Image 1) */}
      <div className="page-header">
        <div>
          <h1>Dashboard</h1>
          <p>Manage proposals, project schedules, validation, timesheets, and engineering reviews.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Deep Navy Welcome Banner (Exact Image 1) */}
      <section className="dash-banner">
        <div>
          <h2>Welcome back, {firstName}</h2>
          <p>{todayLabel || "Workspace Ready"} · {needsAttentionCount} item{needsAttentionCount === 1 ? "" : "s"} need your attention</p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <Link href="/tools/cost-estimator" className="btn-banner-white">+ New proposal</Link>
          <Link href="/tools/assistant-ui" className="btn-banner-outline">Ask AI Assistant</Link>
        </div>
      </section>

      {/* 5-Column Top-Accent KPI Strip (Exact Image 1) */}
      <div className="grid grid-5" style={{ marginBottom: 18 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#0d6efd" }}>
          <div className="kpi-top"><span>My Tasks</span><IconTasks size={15} /></div>
          <div className="kpi-value">{openTasks.length}<span className="kpi-unit">open</span></div>
          <div className="kpi-sub">{doneTasks.length} completed</div>
          <Link href="/tasks" className="kpi-link">View all</Link>
        </div>

        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#14b8a6" }}>
          <div className="kpi-top"><span>Active Reviews</span><IconReview size={15} /></div>
          <div className="kpi-value">{activeReviews.length}<span className="kpi-unit">open</span></div>
          <div className="kpi-sub">{reviews.length - activeReviews.length} closed</div>
          <Link href="/reviews" className="kpi-link">View all</Link>
        </div>

        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <div className="kpi-top"><span>Proposals &amp; CRM</span><IconCalc size={15} /></div>
          <div className="kpi-value">3<span className="kpi-unit">deals</span></div>
          <div className="kpi-sub">Linked to delivery</div>
          <Link href="/tools/crm-sync" className="kpi-link">View all</Link>
        </div>

        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#0284c7" }}>
          <div className="kpi-top"><span>FAT &amp; Standards</span><IconShield size={15} /></div>
          <div className="kpi-value">4<span className="kpi-unit">engines</span></div>
          <div className="kpi-sub">34 ready checksheets</div>
          <Link href="/tools/fat-suite" className="kpi-link">Open suite</Link>
        </div>

        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#4f46e5" }}>
          <div className="kpi-top"><span>System Status</span><IconPulse size={15} /></div>
          <div className="kpi-value" style={{ fontSize: 22, color: "var(--success-fg)" }}>Online</div>
          <div className="kpi-sub">All tools available</div>
          <Link href={isPriv ? "/status" : "/tools/systems-map"} className="kpi-link">{isPriv ? "Inspect" : "Systems map"}</Link>
        </div>
      </div>

      {/* Main 2-Column Bento Layout (Exact Image 1) */}
      <div className="grid grid-dash">
        {/* Left Column */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Needs your attention</span></div>
            {openTasks.length === 0 && activeReviews.length === 0 ? (
              <p style={{ color: "var(--text-muted)", fontSize: 13, margin: 0 }}>You&apos;re all caught up — no pending tasks or reviews.</p>
            ) : (
              <div>
                {openTasks.slice(0, 4).map((t) => (
                  <div key={t.task_id} className="list-row">
                    <div>
                      <div className="list-title">{t.title}</div>
                      <div className="list-meta">Personal task · {t.progress_pct}% complete</div>
                    </div>
                    <Link href="/tasks" className="btn btn-sm">Open task</Link>
                  </div>
                ))}
                {activeReviews.slice(0, 3).map((r) => (
                  <div key={r.snapshot_id} className="list-row">
                    <div>
                      <div className="list-title">{r.title}</div>
                      <div className="list-meta">Review snapshot awaiting action</div>
                    </div>
                    <Link href="/reviews" className="btn btn-sm">Review</Link>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <span>Ask the AI Assistant</span>
              <Link href="/tools/assistant-ui" style={{ fontSize: 12, fontWeight: 600 }}>Full workspace</Link>
            </div>
            <form
              className="row"
              style={{ gap: 10 }}
              onSubmit={(e) => {
                e.preventDefault();
                const q = quickAsk.trim();
                router.push(q ? `/tools/assistant-ui?q=${encodeURIComponent(q)}` : "/tools/assistant-ui");
              }}
            >
              <div className="search-wrap" style={{ maxWidth: "none", flex: 1 }}>
                <IconSearch />
                <input
                  type="search"
                  placeholder="Search company SOPs, parts, GMP/GAMP 5, ISA-88, or live web…"
                  value={quickAsk}
                  onChange={(e) => setQuickAsk(e.target.value)}
                />
              </div>
              <button type="submit" className="btn btn-primary">Ask AI</button>
            </form>
          </section>

          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <span>Recent activity</span>
              <Link href="/tools/timesheet-analytics" style={{ fontSize: 12, fontWeight: 600 }}>View all</Link>
            </div>
            <div>
              {tasks.slice(0, 2).map((t) => (
                <div key={`act-${t.task_id}`} className="list-row">
                  <div>
                    <div className="list-title">{t.title}</div>
                    <div className="list-meta">My Tasks · {fullName}</div>
                  </div>
                  <span className={`badge ${t.status === "done" ? "badge-ok" : "badge-warn"}`}>
                    {t.status === "done" ? "Done" : "Pending"}
                  </span>
                </div>
              ))}
              <div className="list-row">
                <div>
                  <div className="list-title">FAT Execution Suite · 34 checksheets ready</div>
                  <div className="list-meta">Testing &amp; Validation · Field tablet mode enabled</div>
                </div>
                <span className="badge badge-ok">Ready</span>
              </div>
              <div className="list-row">
                <div>
                  <div className="list-title">Timesheets &amp; Utilization · Excel/CSV sync</div>
                  <div className="list-meta">Project Controls · Regional billing split active</div>
                </div>
                <span className="badge badge-info">Updated</span>
              </div>
            </div>
          </section>
        </div>

        {/* Right Column */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Announcements &amp; updates</span></div>
            <div className="list-row">
              <div>
                <div className="list-title">Hybrid AI search live</div>
                <div className="list-meta">Searches internal docs + live web</div>
              </div>
            </div>
            <div className="list-row">
              <div>
                <div className="list-title">Compliance Standards Studio</div>
                <div className="list-meta">GMP, GAMP 5, ISA-95 &amp; ISA-88</div>
              </div>
              <Link href="/tools/compliance-assist" className="btn btn-primary btn-sm">Open</Link>
            </div>
          </section>

          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Quick workspaces</span></div>
            <div className="list-row">
              <div><div className="list-title">Onboarding &amp; Training</div><div className="list-meta">8-step checklist &amp; cert rings</div></div>
              <Link href="/tools/onboarding-hub" className="btn btn-sm">Open</Link>
            </div>
            <div className="list-row">
              <div><div className="list-title">Shared Drive</div><div className="list-meta">Project folders &amp; templates</div></div>
              <Link href="/tools/shared-drive" className="btn btn-sm">Open</Link>
            </div>
            <div className="list-row">
              <div><div className="list-title">My Sandbox</div><div className="list-meta">Private notes &amp; reminders</div></div>
              <Link href="/tools/my-sandbox" className="btn btn-sm">Open</Link>
            </div>
          </section>

          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <span>My reporting line</span>
              <Link href="/tools/systems-map" style={{ fontSize: 12, fontWeight: 600 }}>Systems Map</Link>
            </div>
            <div className="line-tree">
              <div className="line-node">
                <div className="list-title">Engineering Operations</div>
                <div className="list-meta">Quality &amp; Delivery Governance</div>
              </div>
              <div className="line-node">
                <div className="list-title">{fullName} · You</div>
                <div className="list-meta">{rolePretty}</div>
              </div>
            </div>
          </section>

          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Upcoming deadlines</span></div>
            <p style={{ fontSize: 12.5, color: "var(--text-muted)", margin: 0 }}>
              {openTasks.length === 0 ? "No upcoming deadlines." : `${openTasks.length} open task(s) tracked in My Tasks.`}
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
