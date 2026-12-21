"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React from "react";
import { useAuth } from "./AuthProvider";
import {
  IconAudit,
  IconHome,
  IconLogout,
  IconPulse,
  IconReview,
  IconTasks,
  ToolIcon,
} from "./Icons";

const TOOL_LINKS = [
  { slug: "assistant-ui", label: "Engineering Assistant", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "catalog-sample", label: "Parts & Standards", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "schedule-hub", label: "Schedule Hub", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "cost-estimator", label: "Cost Estimator", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "compliance-assist", label: "Compliance & QA", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "ops-reports", label: "Plant Operations", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "job-runner", label: "Automation Jobs", roles: ["app_owner", "platform_admin"] },
  { slug: "vm-access-stub", label: "Lab Access", roles: ["app_owner", "platform_admin"] },
];

const ROLE_LABELS: Record<string, string> = {
  employee: "Employee",
  app_owner: "App Owner",
  platform_admin: "Admin",
};

function initials(name: string): string {
  const parts = name.replace(/\(.*?\)/g, "").trim().split(/\s+/).filter(Boolean);
  return (parts.slice(0, 2).map((p) => p[0]?.toUpperCase() || "").join("")) || "EU";
}

function pageTitleFromPath(pathname: string): string {
  if (pathname === "/") return "Engineering Hub";
  if (pathname === "/tasks") return "My Tasks";
  if (pathname === "/reviews") return "Drafts & Reviews";
  if (pathname === "/status") return "Platform Status";
  if (pathname === "/audit") return "Audit Log";
  if (pathname.startsWith("/tools/")) {
    const slug = pathname.replace("/tools/", "");
    return TOOL_LINKS.find((t) => t.slug === slug)?.label || slug;
  }
  return "Engineering Workspace";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();

  if (pathname === "/login") {
    return <>{children}</>;
  }

  const role = user?.platform_role || "employee";
  const visibleTools = user ? TOOL_LINKS.filter((t) => t.roles.includes(role)) : [];
  const canViewStatus = role === "app_owner" || role === "platform_admin";
  const canViewAudit = role === "platform_admin";

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">EW</div>
          <div>
            <div className="brand-title">Engineering Hub</div>
            <div className="brand-sub">Enterprise Workspace</div>
          </div>
        </div>

        <nav className="nav-group">
          <div className="nav-group-label">Workspace</div>
          <Link href="/" className={`nav-link ${pathname === "/" ? "active" : ""}`}>
            <IconHome /> Home
          </Link>
          <Link href="/tasks" className={`nav-link ${pathname === "/tasks" ? "active" : ""}`}>
            <IconTasks /> My Tasks
          </Link>
          <Link href="/reviews" className={`nav-link ${pathname === "/reviews" ? "active" : ""}`}>
            <IconReview /> Drafts &amp; Reviews
          </Link>
        </nav>

        {user && (
          <nav className="nav-group">
            <div className="nav-group-label">Applications</div>
            {visibleTools.map((tool) => {
              const href = `/tools/${tool.slug}`;
              return (
                <Link key={tool.slug} href={href} className={`nav-link ${pathname === href ? "active" : ""}`}>
                  <ToolIcon slug={tool.slug} /> {tool.label}
                </Link>
              );
            })}
          </nav>
        )}

        {(canViewStatus || canViewAudit) && (
          <nav className="nav-group">
            <div className="nav-group-label">Administration</div>
            {canViewStatus && (
              <Link href="/status" className={`nav-link ${pathname === "/status" ? "active" : ""}`}>
                <IconPulse /> Platform Status
              </Link>
            )}
            {canViewAudit && (
              <Link href="/audit" className={`nav-link ${pathname === "/audit" ? "active" : ""}`}>
                <IconAudit /> Audit Log
              </Link>
            )}
          </nav>
        )}

        <div className="sidebar-footer">
          {loading ? (
            <div style={{ fontSize: 12, color: "var(--sidebar-muted)", padding: "0 8px" }}>Loading session…</div>
          ) : user ? (
            <>
              <div className="profile-card">
                <div className="avatar">{initials(user.display_name)}</div>
                <div style={{ minWidth: 0 }}>
                  <div style={{ color: "#f8fafc", fontWeight: 600, fontSize: 13, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {user.display_name.replace(/\s*\(Synthetic\)/i, "")}
                  </div>
                  <div style={{ color: "#94a3b8", fontSize: 11.5 }}>
                    {ROLE_LABELS[user.platform_role] || user.platform_role}
                  </div>
                </div>
              </div>
              <button className="signout-btn" onClick={() => void logout()}>
                <IconLogout /> Sign out
              </button>
            </>
          ) : (
            <Link href="/login" className="btn btn-primary" style={{ width: "100%" }}>
              Sign in
            </Link>
          )}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <span className="breadcrumb">{pageTitleFromPath(pathname)}</span>
          </div>
          <div className="topbar-right">
            <span className="pill-env">
              <span className="dot-live" /> Sandbox Data
            </span>
            {user && (
              <div className="row" style={{ gap: 8, flexWrap: "nowrap" }}>
                <div className="avatar avatar-sm">{initials(user.display_name)}</div>
                <span className="badge badge-info">{ROLE_LABELS[user.platform_role] || user.platform_role}</span>
              </div>
            )}
          </div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
