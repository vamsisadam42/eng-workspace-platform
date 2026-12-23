"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "./AuthProvider";
import { CommandPalette, PaletteItem } from "./CommandPalette";
import {
  IconAudit,
  IconCatalog,
  IconHome,
  IconPulse,
  IconReview,
  IconSearch,
  IconShield,
  IconTasks,
  ToolIcon,
} from "./Icons";
import { useTheme } from "./ThemeProvider";

interface AppEntry {
  slug: string;
  label: string;
  desc: string;
  group: string;
  href: string;
  roles: string[];
}

const ALL_APPS: AppEntry[] = [
  { slug: "cost-estimator", label: "Proposal Builder", desc: "WBS norms, staff loading, equipment quotes & slide decks", group: "Commercial", href: "/tools/cost-estimator", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "crm-sync", label: "CRM & Pipeline", desc: "Track deals and promote won bids straight into delivery", group: "Commercial", href: "/tools/crm-sync", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "timesheet-analytics", label: "Timesheets", desc: "Utilization trends, region splits & Excel/CSV imports", group: "Commercial", href: "/tools/timesheet-analytics", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "schedule-hub", label: "Planning", desc: "Timelines, dependency checks & team capacity", group: "Engineering", href: "/tools/schedule-hub", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "fat-suite", label: "FAT Execution", desc: "Field tablet checksheets & live punch list", group: "Engineering", href: "/tools/fat-suite", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "compliance-assist", label: "Standards & QA", desc: "GMP, GAMP 5, ISA-95 & ISA-88 automation", group: "Engineering", href: "/tools/compliance-assist", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "catalog-sample", label: "Parts Catalog", desc: "Approved components, specs & lead times", group: "Engineering", href: "/tools/catalog-sample", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "assistant-ui", label: "AI Assistant", desc: "Company docs, project data & live web search", group: "Operations", href: "/tools/assistant-ui", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "ops-reports", label: "Plant Operations", desc: "Live equipment status & utilization", group: "Operations", href: "/tools/ops-reports", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "systems-map", label: "Systems Map", desc: "Enterprise-to-plant roles & architecture", group: "Operations", href: "/tools/systems-map", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "onboarding-hub", label: "Onboarding", desc: "Day-1 checklist & competency rings", group: "Workspace", href: "/tools/onboarding-hub", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "shared-drive", label: "Shared Drive", desc: "Team folders & verified file sharing", group: "Workspace", href: "/tools/shared-drive", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "my-sandbox", label: "My Sandbox", desc: "Private reminders, notes & vault labels", group: "Workspace", href: "/tools/my-sandbox", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "vm-access-stub", label: "Lab Consoles", desc: "Virtual labs & manager approval queue", group: "Workspace", href: "/tools/vm-access-stub", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "tasks", label: "My Tasks", desc: "Personal task board", group: "Workspace", href: "/tasks", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "reviews", label: "Reviews", desc: "Frozen snapshots & sign-offs", group: "Workspace", href: "/reviews", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "job-runner", label: "Automation Jobs", desc: "Run pre-approved validation workflows", group: "Admin", href: "/tools/job-runner", roles: ["app_owner", "platform_admin"] },
  { slug: "status", label: "System Health", desc: "Service probes & diagnostics", group: "Admin", href: "/status", roles: ["app_owner", "platform_admin"] },
  { slug: "audit", label: "Audit Log", desc: "Security & governance event history", group: "Admin", href: "/audit", roles: ["platform_admin"] },
];

const DOCK_PRIMARY = [
  { href: "/", label: "Home", icon: "home" },
  { href: "/tools/assistant-ui", label: "AI", icon: "assistant-ui" },
  { href: "/tools/cost-estimator", label: "Proposals", icon: "cost-estimator" },
  { href: "/tools/crm-sync", label: "CRM", icon: "crm-sync" },
  { href: "/tools/fat-suite", label: "FAT", icon: "fat-suite" },
  { href: "/tools/timesheet-analytics", label: "Time", icon: "timesheet-analytics" },
  { href: "/tools/compliance-assist", label: "Standards", icon: "compliance-assist" },
  { href: "/tasks", label: "Tasks", icon: "tasks" },
];

function initials(name: string): string {
  const parts = name.replace(/\(.*?\)/g, "").trim().split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((p) => p[0]?.toUpperCase() || "").join("") || "EW";
}

function ReticleMark() {
  return (
    <svg width="24" height="24" viewBox="0 0 28 28" fill="none" aria-hidden="true">
      <rect x="2" y="2" width="24" height="24" rx="6" fill="rgba(245,158,11,0.14)" stroke="#f59e0b" strokeWidth="1.4" />
      <circle cx="14" cy="14" r="5" stroke="#14b8a6" strokeWidth="1.8" />
      <circle cx="14" cy="14" r="1.8" fill="#f59e0b" />
      <path d="M14 5v3M14 20v3M5 14h3M20 14h3" stroke="#f59e0b" strokeWidth="1.4" strokeLinecap="round" />
    </svg>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();
  const { mode, cycle } = useTheme();
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      } else if (e.key === "Escape") {
        setDrawerOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  const role = user?.platform_role || "employee";
  const visibleApps = ALL_APPS.filter((a) => a.roles.includes(role));
  const paletteItems: PaletteItem[] = [
    { label: "Home Launcher", href: "/", group: "Workspace", desc: "Full-screen application launcher" },
    ...visibleApps.map((a) => ({ label: a.label, href: a.href, group: a.group, desc: a.desc })),
    { label: "Profile & Access", href: "/profile", group: "Account", desc: "Role and account settings" },
  ];

  const renderDockIcon = (key: string) => {
    if (key === "home") return <IconHome size={17} />;
    if (key === "tasks") return <IconTasks size={17} />;
    return <ToolIcon slug={key} size={17} />;
  };

  return (
    <div className="shell-dock">
      {/* Floating Minimal Top HUD */}
      <header className="hud-bar">
        <Link href="/" className="hud-brand">
          <ReticleMark />
          <span className="hud-wordmark">EWP <span>//</span> HUB</span>
        </Link>

        <button type="button" className="hud-search" onClick={() => setPaletteOpen(true)}>
          <IconSearch size={14} />
          <span>Jump to any app, task, or command…</span>
          <span className="kbd">Ctrl K</span>
        </button>

        <div className="hud-right">
          <span className="status-chip"><span className="dot-live" /> Systems Ready</span>
          <button type="button" className="hud-icon-btn" onClick={cycle} title="Switch theme">
            {mode === "dark" ? "DARK" : mode === "light" ? "LIGHT" : "AUTO"}
          </button>
          {loading ? null : user ? (
            <div className="user-cluster">
              <Link href="/profile" className="avatar" title="Profile & Access">
                {initials(user.display_name)}
              </Link>
              <div className="user-meta">
                <span className="user-name">{user.display_name.replace(/\s*\(Synthetic\)/i, "")}</span>
                <button type="button" className="user-signout" onClick={() => void logout()}>Sign Out</button>
              </div>
            </div>
          ) : (
            <Link href="/login" className="btn btn-primary btn-sm">Sign in</Link>
          )}
        </div>
      </header>

      {/* Full-Width Workspace Canvas */}
      <main className="content">{children}</main>

      {/* Floating Bottom Precision Dock */}
      {user && (
        <div className="dock-anchor">
          <nav className="dock-bar" aria-label="Primary dock">
            {DOCK_PRIMARY.map((item) => {
              const active = item.href === "/" ? pathname === "/" : pathname?.startsWith(item.href);
              return (
                <Link key={item.href} href={item.href} className={`dock-item ${active ? "active" : ""}`}>
                  {renderDockIcon(item.icon)}
                  <span>{item.label}</span>
                </Link>
              );
            })}
            <span className="dock-sep" />
            <button
              type="button"
              className={`dock-item ${drawerOpen ? "active" : ""}`}
              onClick={() => setDrawerOpen((v) => !v)}
            >
              <IconCatalog size={17} />
              <span>All Apps</span>
            </button>
          </nav>
        </div>
      )}

      {/* All Apps Floating Drawer */}
      {drawerOpen && user && (
        <>
          <div className="drawer-backdrop" onClick={() => setDrawerOpen(false)} />
          <div className="apps-drawer" role="dialog" aria-label="All Applications">
            <div className="row between" style={{ marginBottom: 14 }}>
              <div>
                <div className="launcher-eyebrow" style={{ marginBottom: 2 }}>Directory</div>
                <strong style={{ fontSize: 16 }}>All Workspace Applications</strong>
              </div>
              <button type="button" className="btn btn-sm" onClick={() => setDrawerOpen(false)}>Close (Esc)</button>
            </div>
            <div className="drawer-grid">
              {visibleApps.map((app) => (
                <Link key={app.href} href={app.href} className="drawer-tile">
                  <div className="tile-icon" style={{ width: 34, height: 34, ["--tile-accent" as string]: app.group === "Commercial" ? "#f59e0b" : app.group === "Engineering" ? "#14b8a6" : "#94a3b8" }}>
                    {app.slug === "tasks" ? <IconTasks size={16} /> : app.slug === "reviews" ? <IconReview size={16} /> : app.slug === "status" ? <IconPulse size={16} /> : app.slug === "audit" ? <IconAudit size={16} /> : <ToolIcon slug={app.slug} size={16} />}
                  </div>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ fontSize: 13, fontWeight: 700 }}>{app.label}</div>
                    <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{app.desc}</div>
                  </div>
                </Link>
              ))}
            </div>
            <div className="row between" style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid var(--border)", fontSize: 12, color: "var(--text-muted)" }}>
              <Link href="/profile" className="row" style={{ gap: 6, color: "var(--text-secondary)" }}><IconShield size={14} /> Profile &amp; Permissions</Link>
              <span className="mono">ROLE: {role.toUpperCase()}</span>
            </div>
          </div>
        </>
      )}

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} items={paletteItems} />
    </div>
  );
}
