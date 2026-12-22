"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "./AuthProvider";
import { CommandPalette, PaletteItem } from "./CommandPalette";
import {
  IconAudit,
  IconHome,
  IconPulse,
  IconReview,
  IconSearch,
  IconShield,
  IconTasks,
  ToolIcon,
} from "./Icons";
import { useTheme } from "./ThemeProvider";

const TOOL_LINKS = [
  { slug: "cost-estimator", label: "Cost Estimator", desc: "Proposal studio, WBS norms, Staff Loading & PPTX export", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "crm-sync", label: "CRM & Commercial Sync", desc: "Proposals → pipeline → 1-click Schedule + FAT spawn", roles: ["employee", "app_owner", "platform_admin"], pill: "NEW" },
  { slug: "fat-suite", label: "FAT Execution Suite", desc: "4 engines, 34 tests, tablet mode & Appendix D punch list", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "timesheet-analytics", label: "Timesheets & Utilization", desc: "Replicon CSV import, USA/AUS billed vs overhead trends", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "schedule-hub", label: "Schedule Hub", desc: "Gantt timeline, dependency cycle checks & capacity", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "compliance-assist", label: "Compliance & Standards", desc: "GMP, GAMP 5, ISA-95 & ISA-88/PackML automation studio", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "ops-reports", label: "Plant Operations", desc: "Site equipment status & utilization telemetry", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "catalog-sample", label: "Parts & Standards", desc: "Standardized engineering components & lead times", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "assistant-ui", label: "AI Assistant", desc: "Hybrid company docs, app data & live web search Q&A", roles: ["employee", "app_owner", "platform_admin"], pill: "AI" },
  { slug: "systems-map", label: "Roles & Systems Map", desc: "Purdue L4 ERP to L0-1 PLC/DCS role architecture", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "onboarding-hub", label: "Onboarding & Training", desc: "8-step checklist & GAMP/ISA/MES training rings", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "my-sandbox", label: "My Sandbox", desc: "Private reminders, notes, Git log & vault labels", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "shared-drive", label: "Shared Drive", desc: "Team folders with SHA-256 checksum & role ACLs", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "vm-access-stub", label: "VM Consoles & Access", desc: "Lab VM inventory & manager approval queue", roles: ["employee", "app_owner", "platform_admin"], pill: "" },
  { slug: "job-runner", label: "Automation Jobs", desc: "Allowlisted validation jobs & run history", roles: ["app_owner", "platform_admin"], pill: "" },
];

const ROLE_LABELS: Record<string, string> = {
  employee: "employee",
  app_owner: "app_owner",
  platform_admin: "admin",
};

function initials(name: string): string {
  const parts = name.replace(/\(.*?\)/g, "").trim().split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((p) => p[0]?.toUpperCase() || "").join("") || "EW";
}

function BrandGlobe() {
  return (
    <svg width="26" height="26" viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <defs>
        <radialGradient id="ewpGlobe" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stopColor="#38bdf8" />
          <stop offset="55%" stopColor="#0284c7" />
          <stop offset="100%" stopColor="#0b3b75" />
        </radialGradient>
      </defs>
      <circle cx="16" cy="16" r="13" fill="url(#ewpGlobe)" />
      <ellipse cx="16" cy="16" rx="13" ry="5.5" stroke="#e0f2fe" strokeOpacity="0.85" strokeWidth="1.2" transform="rotate(-18 16 16)" />
      <ellipse cx="16" cy="16" rx="6" ry="13" stroke="#e0f2fe" strokeOpacity="0.7" strokeWidth="1.2" transform="rotate(22 16 16)" />
      <circle cx="11" cy="12" r="1.6" fill="#fff" />
      <circle cx="21" cy="19" r="1.6" fill="#fff" />
      <circle cx="20" cy="10" r="1.3" fill="#bae6fd" />
    </svg>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();
  const { mode, cycle } = useTheme();
  const [paletteOpen, setPaletteOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  const role = user?.platform_role || "employee";
  const visibleTools = user ? TOOL_LINKS.filter((t) => t.roles.includes(role)) : [];
  const canViewStatus = role === "app_owner" || role === "platform_admin";
  const canViewAudit = role === "platform_admin";

  const paletteItems: PaletteItem[] = [
    { label: "Launchpad", href: "/", group: "Workspace", desc: "Unified engineering launchpad" },
    { label: "My Tasks", href: "/tasks", group: "Workspace", desc: "Owner-only private task tracker" },
    { label: "Drafts & Reviews", href: "/reviews", group: "Workspace", desc: "Frozen SHA-256 review snapshots" },
    ...visibleTools.map((t) => ({ label: t.label, href: `/tools/${t.slug}`, group: "Applications", desc: t.desc })),
    ...(canViewStatus ? [{ label: "Platform Status", href: "/status", group: "Admin", desc: "Live DB & 9-service health probes" }] : []),
    ...(canViewAudit ? [{ label: "Audit Log", href: "/audit", group: "Admin", desc: "Sanitized append-only security events" }] : []),
    { label: "Profile & Access", href: "/profile", group: "Account", desc: "Account identity & role permissions" },
  ];

  return (
    <div className="shell">
      <aside className="sidebar">
        <Link href="/" className="brand-pill">
          <BrandGlobe />
          <div>
            <div className="brand-wordmark">EWP HUB</div>
            <div className="brand-tag">Engineering Portal</div>
          </div>
        </Link>

        <nav className="nav-group">
          <div className="nav-group-label">Workspace</div>
          <Link href="/" className={`nav-link ${pathname === "/" ? "active" : ""}`}>
            <span className="nav-link-inner"><IconHome /> Launchpad</span>
          </Link>
          <Link href="/tasks" className={`nav-link ${pathname === "/tasks" ? "active" : ""}`}>
            <span className="nav-link-inner"><IconTasks /> My Tasks</span>
          </Link>
          <Link href="/reviews" className={`nav-link ${pathname === "/reviews" ? "active" : ""}`}>
            <span className="nav-link-inner"><IconReview /> Drafts &amp; Reviews</span>
          </Link>
        </nav>

        {user && (
          <nav className="nav-group">
            <div className="nav-group-label">Applications</div>
            {visibleTools.map((tool) => {
              const href = `/tools/${tool.slug}`;
              return (
                <Link key={tool.slug} href={href} className={`nav-link ${pathname === href ? "active" : ""}`}>
                  <span className="nav-link-inner"><ToolIcon slug={tool.slug} /> {tool.label}</span>
                  {tool.pill && <span className="nav-pill">{tool.pill}</span>}
                </Link>
              );
            })}
          </nav>
        )}

        {(canViewStatus || canViewAudit) && (
          <nav className="nav-group">
            <div className="nav-group-label">Platform</div>
            {canViewStatus && (
              <Link href="/status" className={`nav-link ${pathname === "/status" ? "active" : ""}`}>
                <span className="nav-link-inner"><IconPulse /> Platform Status</span>
              </Link>
            )}
            {canViewAudit && (
              <Link href="/audit" className={`nav-link ${pathname === "/audit" ? "active" : ""}`}>
                <span className="nav-link-inner"><IconAudit /> Audit Log</span>
              </Link>
            )}
          </nav>
        )}

        <nav className="nav-group" style={{ marginTop: "auto" }}>
          <div className="nav-group-label">Account</div>
          <Link href="/profile" className={`nav-link ${pathname === "/profile" ? "active" : ""}`}>
            <span className="nav-link-inner"><IconShield /> Profile &amp; Access</span>
          </Link>
        </nav>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <button type="button" className="topbar-search" onClick={() => setPaletteOpen(true)}>
            <IconSearch size={14} />
            <span>Search apps, tasks, routes…</span>
            <span className="kbd">Ctrl K</span>
          </button>

          <div className="topbar-right">
            <span className="status-chip"><span className="dot-live" /> 127.0.0.1:19080</span>
            <button type="button" className="theme-btn" onClick={cycle} title="Cycle Dark / Light / Auto">
              {mode === "dark" ? "🌙 Dark" : mode === "light" ? "☀️ Light" : "💻 Auto"}
            </button>
            {loading ? null : user ? (
              <div className="user-cluster">
                <div className="avatar">{initials(user.display_name)}</div>
                <div className="user-meta">
                  <span className="user-name">
                    {user.display_name.replace(/\s*\(Synthetic\)/i, "")}
                  </span>
                  <button type="button" className="user-signout" onClick={() => void logout()}>
                    Sign Out
                  </button>
                </div>
                <span className="badge badge-info">{ROLE_LABELS[user.platform_role] || user.platform_role}</span>
              </div>
            ) : (
              <Link href="/login" className="btn btn-primary btn-sm">Sign in</Link>
            )}
          </div>
        </header>

        <main className="content">{children}</main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} items={paletteItems} />
    </div>
  );
}
