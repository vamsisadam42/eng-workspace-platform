"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { IconReview, IconSearch, IconSpark, IconTasks, ToolIcon } from "@/components/Icons";
import { apiFetch, PrivateTask, ReviewSnapshot } from "@/lib/api";

interface LauncherTile {
  label: string;
  desc: string;
  href: string;
  icon: string;
  tag: string;
  accent: string;
  roles?: string[];
}

const GROUPS: Array<{ title: string; tiles: LauncherTile[] }> = [
  {
    title: "Commercial & Delivery",
    tiles: [
      { label: "Proposal Builder", desc: "Model scope, labor loading, equipment pricing & client slide decks.", href: "/tools/cost-estimator", icon: "cost-estimator", tag: "Commercial", accent: "#f59e0b" },
      { label: "CRM & Pipeline", desc: "Track active bids and launch delivery workspaces in one click.", href: "/tools/crm-sync", icon: "crm-sync", tag: "Pipeline", accent: "#f59e0b" },
      { label: "Timesheets", desc: "Regional billing splits, overhead tracking & Excel/CSV imports.", href: "/tools/timesheet-analytics", icon: "timesheet-analytics", tag: "Analytics", accent: "#f59e0b" },
      { label: "Planning", desc: "Project timelines, dependency checks & team capacity views.", href: "/tools/schedule-hub", icon: "schedule-hub", tag: "Schedule", accent: "#f59e0b" },
    ],
  },
  {
    title: "Engineering & Validation",
    tiles: [
      { label: "FAT Execution", desc: "Field checksheets across 4 test engines with live punch lists.", href: "/tools/fat-suite", icon: "fat-suite", tag: "Testing", accent: "#14b8a6" },
      { label: "Standards & QA", desc: "GMP, GAMP 5, ISA-95 & ISA-88 calculators and SOP generators.", href: "/tools/compliance-assist", icon: "compliance-assist", tag: "Compliance", accent: "#14b8a6" },
      { label: "Parts Catalog", desc: "Standardized components, engineering specs & lead times.", href: "/tools/catalog-sample", icon: "catalog-sample", tag: "Reference", accent: "#14b8a6" },
      { label: "Plant Operations", desc: "Equipment status and facility utilization snapshots.", href: "/tools/ops-reports", icon: "ops-reports", tag: "Telemetry", accent: "#14b8a6" },
    ],
  },
  {
    title: "Knowledge, Workspace & Labs",
    tiles: [
      { label: "AI Assistant", desc: "Ask company docs, project data & live web search with citations.", href: "/tools/assistant-ui", icon: "assistant-ui", tag: "Hybrid AI", accent: "#38bdf8" },
      { label: "Systems Map", desc: "Visual enterprise-to-plant map linked to roles & guides.", href: "/tools/systems-map", icon: "systems-map", tag: "Architecture", accent: "#94a3b8" },
      { label: "Onboarding", desc: "Day-1 setup checklist and competency training rings.", href: "/tools/onboarding-hub", icon: "onboarding-hub", tag: "Training", accent: "#94a3b8" },
      { label: "Shared Drive", desc: "Organized team folders with verified file sharing.", href: "/tools/shared-drive", icon: "shared-drive", tag: "Files", accent: "#94a3b8" },
      { label: "My Sandbox", desc: "Private reminders, notes, Git log & vault pointers.", href: "/tools/my-sandbox", icon: "my-sandbox", tag: "Private", accent: "#94a3b8" },
      { label: "Lab Consoles", desc: "Virtual engineering labs & access request queue.", href: "/tools/vm-access-stub", icon: "vm-access-stub", tag: "Labs", accent: "#94a3b8" },
      { label: "My Tasks", desc: "Personal task board visible strictly to you.", href: "/tasks", icon: "tasks", tag: "Personal", accent: "#94a3b8" },
      { label: "Reviews", desc: "Submitted snapshots, approvals & instant revocation.", href: "/reviews", icon: "reviews", tag: "Approvals", accent: "#94a3b8" },
    ],
  },
];

export default function HomePage() {
  const router = useRouter();
  const { user, loading } = useAuth();
  const [taskCount, setTaskCount] = useState(0);
  const [reviewCount, setReviewCount] = useState(0);
  const [quickAsk, setQuickAsk] = useState("");
  const [error, setError] = useState("");
  const [clock, setClock] = useState("");

  useEffect(() => {
    const tick = () => {
      const now = new Date();
      setClock(now.toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }));
    };
    tick();
    const id = setInterval(tick, 30000);
    return () => clearInterval(id);
  }, []);

  useEffect(() => {
    if (!user) return;
    Promise.all([
      apiFetch<{ tasks: PrivateTask[] }>("/api/v1/tasks"),
      apiFetch<{ reviews: ReviewSnapshot[] }>("/api/v1/reviews"),
    ])
      .then(([t, r]) => {
        setTaskCount(t.tasks?.length || 0);
        setReviewCount((r.reviews || []).filter((x) => !x.revoked_at).length);
        setError("");
      })
      .catch((e: Error) => setError(e.message));
  }, [user]);

  if (loading) return <div className="card">Loading workspace…</div>;

  if (!user) {
    return (
      <div style={{ maxWidth: 680, margin: "80px auto", textAlign: "center" }}>
        <div className="launcher-eyebrow">Precision Engineering Workspace</div>
        <h1 className="launcher-title" style={{ fontSize: 40, marginBottom: 12 }}>EWP // Hub</h1>
        <p className="launcher-sub" style={{ marginBottom: 24 }}>
          Unified control center for proposals, planning, validation, testing, timesheets, and engineering intelligence.
        </p>
        <Link href="/login" className="btn btn-primary" style={{ padding: "11px 22px", fontSize: 14 }}>Sign in to Workspace →</Link>
      </div>
    );
  }

  const firstName = user.display_name.replace(/\s*\(Synthetic\)/i, "").split(" ")[0] || user.username;
  const role = user.platform_role;
  const isPriv = role === "app_owner" || role === "platform_admin";
  const isAdmin = role === "platform_admin";

  const adminTiles: LauncherTile[] = isPriv
    ? [
        { label: "Automation Jobs", desc: "Trigger pre-approved validation workflows.", href: "/tools/job-runner", icon: "job-runner", tag: "Ops", accent: "#f43f5e" },
        { label: "System Health", desc: "Live service diagnostics & response checks.", href: "/status", icon: "ops-reports", tag: "Monitor", accent: "#f43f5e" },
        ...(isAdmin ? [{ label: "Audit Log", desc: "Governance & security event history.", href: "/audit", icon: "reviews", tag: "Admin", accent: "#f43f5e" }] : []),
      ]
    : [];

  return (
    <div>
      {/* Quiet, Full-Screen Launcher Header + Command Prompt */}
      <section className="launcher-hero">
        <div className="launcher-head">
          <div>
            <div className="launcher-eyebrow">Command Center · {clock || "Live"}</div>
            <h1 className="launcher-title">Good to see you, {firstName}</h1>
            <p className="launcher-sub">Pick an application below, use the bottom dock, or press <span className="mono">Ctrl K</span> anywhere.</p>
          </div>
          <div className="row" style={{ gap: 8 }}>
            <Link href="/tasks" className="btn">+ New Task</Link>
            <Link href="/tools/assistant-ui" className="btn btn-primary"><IconSpark size={14} /> Open AI Assistant</Link>
          </div>
        </div>

        <form
          className="console-prompt"
          onSubmit={(e) => {
            e.preventDefault();
            const q = quickAsk.trim();
            router.push(q ? `/tools/assistant-ui?q=${encodeURIComponent(q)}` : "/tools/assistant-ui");
          }}
        >
          <IconSearch size={17} />
          <input
            type="search"
            placeholder="Ask AI across company SOPs, parts, GMP/GAMP 5, ISA-88, or live web search…"
            value={quickAsk}
            onChange={(e) => setQuickAsk(e.target.value)}
          />
          <button type="submit" className="btn btn-primary">Ask AI ↵</button>
        </form>
      </section>

      {error && <div className="alert alert-error">{error}</div>}

      {/* Minimal 4-Column Telemetry Strip (zero jargon) */}
      <div className="grid grid-4" style={{ marginBottom: 28 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#14b8a6" }}>
          <span className="kpi-label">My Tasks</span>
          <div className="kpi-value">{taskCount}</div>
          <Link href="/tasks" className="kpi-link">Open board →</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <span className="kpi-label">Active Reviews</span>
          <div className="kpi-value">{reviewCount}</div>
          <Link href="/reviews" className="kpi-link">View reviews →</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#38bdf8" }}>
          <span className="kpi-label">Available Apps</span>
          <div className="kpi-value">{16 + adminTiles.length}</div>
          <Link href="/tools/systems-map" className="kpi-link">Systems map →</Link>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#14b8a6" }}>
          <span className="kpi-label">Workspace Status</span>
          <div className="kpi-value" style={{ color: "var(--teal-fg)", fontSize: 20 }}>Nominal</div>
          <Link href={isPriv ? "/status" : "/profile"} className="kpi-link">{isPriv ? "System health →" : "Account →"}</Link>
        </div>
      </div>

      {/* Categorized Full-Screen Bento App Launcher */}
      {GROUPS.map((g) => (
        <section key={g.title} className="launcher-section">
          <div className="section-label">{g.title}</div>
          <div className="launcher-grid">
            {g.tiles.map((tile) => (
              <Link key={tile.href} href={tile.href} className="app-tile" style={{ ["--tile-accent" as string]: tile.accent }}>
                <div className="tile-top">
                  <div className="tile-icon">
                    {tile.icon === "tasks" ? <IconTasks size={19} /> : tile.icon === "reviews" ? <IconReview size={19} /> : <ToolIcon slug={tile.icon} size={19} />}
                  </div>
                  <span className="tile-arrow">↗</span>
                </div>
                <div>
                  <div className="tile-name">{tile.label}</div>
                  <div className="tile-desc">{tile.desc}</div>
                </div>
                <div className="tile-foot">
                  <span className="tile-dot" />
                  <span>{tile.tag}</span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      ))}

      {adminTiles.length > 0 && (
        <section className="launcher-section">
          <div className="section-label">Administration</div>
          <div className="launcher-grid">
            {adminTiles.map((tile) => (
              <Link key={tile.href} href={tile.href} className="app-tile" style={{ ["--tile-accent" as string]: tile.accent }}>
                <div className="tile-top">
                  <div className="tile-icon">
                    {tile.icon === "reviews" ? <IconReview size={19} /> : <ToolIcon slug={tile.icon} size={19} />}
                  </div>
                  <span className="tile-arrow">↗</span>
                </div>
                <div>
                  <div className="tile-name">{tile.label}</div>
                  <div className="tile-desc">{tile.desc}</div>
                </div>
                <div className="tile-foot">
                  <span className="tile-dot" />
                  <span>{tile.tag}</span>
                </div>
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
