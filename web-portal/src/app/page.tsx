"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { IconPlus, IconSearch, ToolIcon } from "@/components/Icons";
import { apiFetch, CatalogApp, PrivateTask, ReviewSnapshot } from "@/lib/api";

const APP_DETAILS: Record<string, { title: string; subtitle: string; meta: string }> = {
  "cost-estimator": {
    title: "Cost Estimator",
    subtitle: "Industrial BoM modeling, server-side Decimal integrity, contingency checks, and saved RLS snapshots.",
    meta: "ewp-cost-estimator · PostgreSQL 16 FORCE RLS",
  },
  "schedule-hub": {
    title: "Schedule Hub",
    subtitle: "4-week Gantt timeline, dependency cycle validation, team capacity tracking, and safe CSV export.",
    meta: "ewp-schedule-hub · PostgreSQL 16 FORCE RLS",
  },
  "compliance-assist": {
    title: "Compliance & Standards Studio",
    subtitle: "GMP (FDA 503B & WHO), GAMP 5/CSA, ISA-95 ERP-MES, and ISA-88/PackML automation & export pack.",
    meta: "ewp-compliance-assist · PostgreSQL 16 FORCE RLS",
  },
  "timesheet-analytics": {
    title: "Timesheet & Utilization Analytics",
    subtitle: "Executive utilization trends (USA & AUS-billed), project/task overhead classification, and incremental Replicon CSV imports.",
    meta: "ewp-timesheet-analytics · PostgreSQL 16 FORCE RLS",
  },
  "ops-reports": {
    title: "Plant Operations",
    subtitle: "Live equipment status and facility utilization telemetry queried strictly via read-only reporting role.",
    meta: "ewp-ops-reports · ewp_reporting_ro",
  },
  "catalog-sample": {
    title: "Parts & Standards",
    subtitle: "Standardized rotating, piping, thermal, instrumentation, and controls parts with lead-time tracking.",
    meta: "ewp-catalog-sample · Read-only reference",
  },
  "assistant-ui": {
    title: "Engineering Assistant",
    subtitle: "Role-filtered Q&A across approved SOPs and operational policies with exact quoted source citations.",
    meta: "ewp-assistant-ui · Internal ACL search",
  },
  "job-runner": {
    title: "Automation Jobs",
    subtitle: "Pre-approved engineering validation workflows with persisted execution history.",
    meta: "ewp-job-runner · app_owner / admin",
  },
  "workspace-suite": {
    title: "Onboarding & Corporate Suite",
    subtitle: "Day-1 onboarding checklist, training rings, Roles & Systems Map, VM Approval Queue, Shared Drive, and My Sandbox.",
    meta: "ewp-workspace-suite · PostgreSQL 16 FORCE RLS",
  },
  "vm-access-stub": {
    title: "VM Consoles & Access Queue",
    subtitle: "Lab VM inventory (PCS 7, Opcenter, TIA Portal, Studio 5000) with manager approval workflow & expiry tracking.",
    meta: "ewp-workspace-suite · Manager Queue",
  },
};

export default function HomePage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [apps, setApps] = useState<CatalogApp[]>([]);
  const [taskCount, setTaskCount] = useState(0);
  const [reviewCount, setReviewCount] = useState(0);
  const [quickAsk, setQuickAsk] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!user) return;
    Promise.all([
      apiFetch<{ apps: CatalogApp[] }>("/api/v1/catalog"),
      apiFetch<{ tasks: PrivateTask[] }>("/api/v1/tasks"),
      apiFetch<{ reviews: ReviewSnapshot[] }>("/api/v1/reviews"),
    ])
      .then(([cat, t, r]) => {
        setApps(cat.apps || []);
        setTaskCount(t.tasks?.length || 0);
        setReviewCount((r.reviews || []).filter((x) => !x.revoked_at).length);
        setError("");
      })
      .catch((e: Error) => setError(e.message));
  }, [user]);

  if (loading) return <div className="card">Loading launchpad…</div>;

  if (!user) {
    return (
      <div className="hero-banner" style={{ padding: 36, marginTop: 20 }}>
        <div>
          <span className="badge badge-ok" style={{ marginBottom: 10 }}>Gateway Active · 127.0.0.1:19080</span>
          <h2 style={{ fontSize: 28, marginBottom: 8 }}>Engineering Workspace Launchpad</h2>
          <p>Sign in to access your role-filtered engineering applications, private tasks, frozen reviews, and operational telemetry.</p>
        </div>
        <Link href="/login" className="btn-hero-light">Sign In →</Link>
      </div>
    );
  }

  const firstName = user.display_name.replace(/\s*\(Synthetic\)/i, "").split(" ")[0] || user.username;
  const activeCount = apps.filter((a) => a.status === "active").length;
  const stubCount = apps.filter((a) => a.status === "stub").length;
  const canSeeStatus = user.platform_role === "app_owner" || user.platform_role === "platform_admin";
  const canSeeAudit = user.platform_role === "platform_admin";

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Launchpad</h1>
          <p>Central unified launchpad for engineering applications, private workflows, and operational analytics.</p>
        </div>
        <span className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
          PostgreSQL 16 FORCE RLS · Loopback Gateway
        </span>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Deep-Navy Welcome Banner + Ask the Assistant Quick Bar */}
      <section className="hero-banner" style={{ flexDirection: "column", alignItems: "stretch", gap: 14 }}>
        <div className="row between" style={{ width: "100%" }}>
          <div>
            <h2>Welcome back, {firstName}</h2>
            <p>All {activeCount + stubCount} engineering applications are running isolated. Press <span className="mono" style={{ background: "rgba(255,255,255,0.12)", padding: "1px 6px", borderRadius: 4 }}>Ctrl K</span> anytime to jump between apps.</p>
          </div>
          <div className="row">
            <Link href="/tasks" className="btn-hero-light"><IconPlus size={14} /> New Task</Link>
            <Link href="/tools/assistant-ui" className="btn-hero-outline">Open Assistant ↗</Link>
          </div>
        </div>
        <form
          className="row"
          style={{ width: "100%", gap: 10 }}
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
              placeholder="Ask the assistant — company SOPs, parts, GMP/GAMP 5, ISA-88, or live web search…"
              value={quickAsk}
              onChange={(e) => setQuickAsk(e.target.value)}
              style={{ background: "var(--surface)", color: "var(--text)" }}
            />
          </div>
          <button type="submit" className="btn-hero-light">Ask AI →</button>
        </form>
      </section>

      {/* 5-Column Top-Accent KPI Strip */}
      <div className="grid grid-5" style={{ marginBottom: 18 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#3b82f6" }}>
          <div className="kpi-top"><span>Engineering Assistant</span><span className="mono">/assistant</span></div>
          <div className="kpi-value">Live</div>
          <div className="kpi-sub">ACL-filtered SOPs</div>
          <Link href="/tools/assistant-ui" className="kpi-link">Open assistant ↗</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <div className="kpi-top"><span>My Private Tasks</span><span className="mono">owner-only</span></div>
          <div className="kpi-value">{taskCount}</div>
          <div className="kpi-sub">Hidden from admins</div>
          <Link href="/tasks" className="kpi-link">Open tasks →</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <div className="kpi-top"><span>Active Reviews</span><span className="mono">SHA-256</span></div>
          <div className="kpi-value">{reviewCount}</div>
          <div className="kpi-sub">Frozen snapshots</div>
          <Link href="/reviews" className="kpi-link">Open reviews →</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#0ea5e9" }}>
          <div className="kpi-top"><span>Authorized Apps</span><span className="mono">{user.platform_role}</span></div>
          <div className="kpi-value">{activeCount}</div>
          <div className="kpi-sub">{stubCount > 0 ? `${stubCount} preview` : "All active"}</div>
          <Link href="/tools/catalog-sample" className="kpi-link">Browse catalog →</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#6366f1" }}>
          <div className="kpi-top"><span>Gateway Health</span><span className="mono">HTTP :19080</span></div>
          <div className="kpi-value" style={{ color: "var(--success-fg)" }}>Online</div>
          <div className="kpi-sub">Loopback only</div>
          <Link href={canSeeStatus ? "/status" : "/profile"} className="kpi-link">
            {canSeeStatus ? "Check status ↗" : "View access ↗"}
          </Link>
        </div>
      </div>

      {/* Main 2-Column Bento Layout */}
      <div className="grid grid-launchpad">
        {/* Left: Stacked Developer & Engineering Applications */}
        <section className="card" style={{ marginBottom: 0 }}>
          <div className="card-title">
            <div>
              <div>Engineering Applications</div>
              <div className="card-subtitle">Isolated non-root microservices authorized for your role</div>
            </div>
            <span className="badge badge-ok">{activeCount} Live{stubCount > 0 ? ` · ${stubCount} Preview` : ""}</span>
          </div>

          <div className="spoke-list">
            {apps.map((app) => {
              const info = APP_DETAILS[app.app_slug];
              return (
                <div key={app.app_slug} className="spoke-row">
                  <div className="icon-box"><ToolIcon slug={app.app_slug} size={18} /></div>
                  <div className="spoke-body">
                    <div className="spoke-head">
                      <span className="spoke-name">{info?.title || app.display_name}</span>
                      <span className="route-chip">{app.route_prefix}</span>
                      <span className={`badge ${app.status === "stub" ? "badge-warn" : "badge-ok"}`}>
                        {app.status === "stub" ? "Preview" : "Online"}
                      </span>
                    </div>
                    <p className="spoke-desc">{info?.subtitle || app.description}</p>
                    <div className="spoke-meta">{info?.meta || `${app.owner_team} · v${app.version}`}</div>
                  </div>
                  <Link href={app.route_prefix} className="btn btn-primary btn-sm">Launch →</Link>
                </div>
              );
            })}
          </div>
        </section>

        {/* Right: Platform Services & Quick Resources */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <div>
                <div>Workspace &amp; Governance</div>
                <div className="card-subtitle">Private work, approvals, and security oversight</div>
              </div>
            </div>

            <div className="svc-row">
              <div>
                <div className="row" style={{ gap: 6, marginBottom: 2 }}>
                  <strong style={{ fontSize: 13.5 }}>My Private Tasks</strong>
                  <span className="route-chip">/tasks</span>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Owner-only personal engineering tracker</div>
              </div>
              <Link href="/tasks" className="btn btn-sm">Open ↗</Link>
            </div>

            <div className="svc-row">
              <div>
                <div className="row" style={{ gap: 6, marginBottom: 2 }}>
                  <strong style={{ fontSize: 13.5 }}>Drafts &amp; Reviews</strong>
                  <span className="route-chip">/reviews</span>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Immutable snapshots &amp; instant revocation</div>
              </div>
              <Link href="/reviews" className="btn btn-sm">Open ↗</Link>
            </div>

            {canSeeStatus && (
              <div className="svc-row">
                <div>
                  <div className="row" style={{ gap: 6, marginBottom: 2 }}>
                    <strong style={{ fontSize: 13.5 }}>Platform Status</strong>
                    <span className="route-chip">/status</span>
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Live DB latency, migrations &amp; 9/9 probes</div>
                </div>
                <Link href="/status" className="btn btn-sm">Inspect ↗</Link>
              </div>
            )}

            {canSeeAudit && (
              <div className="svc-row">
                <div>
                  <div className="row" style={{ gap: 6, marginBottom: 2 }}>
                    <strong style={{ fontSize: 13.5 }}>Audit Log</strong>
                    <span className="badge badge-warn">Admin</span>
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Sanitized append-only security events</div>
                </div>
                <Link href="/audit" className="btn btn-sm">Admin ↗</Link>
              </div>
            )}
          </section>

          <section className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <div>
                <div>Quick Resources</div>
                <div className="card-subtitle">Common workflows &amp; live checks</div>
              </div>
            </div>

            <div className="svc-row">
              <div>
                <div className="row" style={{ gap: 6, marginBottom: 2 }}>
                  <strong style={{ fontSize: 13.5 }}>Engineering Assistant</strong>
                  <span className="badge badge-info">AI</span>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Ask SOP &amp; safety policy questions</div>
              </div>
              <Link href="/tools/assistant-ui" className="btn btn-primary btn-sm">Launch ↗</Link>
            </div>

            <div className="svc-row">
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>Profile &amp; Access</div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Inspect your role &amp; session security</div>
              </div>
              <Link href="/profile" className="btn btn-sm">Open →</Link>
            </div>

            <div className="svc-row">
              <div>
                <div style={{ fontWeight: 600, fontSize: 13.5 }}>Gateway Health Endpoint</div>
                <div style={{ fontSize: 12, color: "var(--text-muted)" }}>Direct loopback JSON health probe</div>
              </div>
              <a href="/api/v1/health" target="_blank" rel="noreferrer" className="btn btn-sm">JSON ↗</a>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
