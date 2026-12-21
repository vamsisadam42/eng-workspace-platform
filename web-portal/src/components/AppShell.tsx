"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import React from "react";
import { useAuth } from "./AuthProvider";

const TOOL_LINKS = [
  { slug: "catalog-sample", label: "Catalog Sample", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "schedule-hub", label: "Schedule Hub", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "cost-estimator", label: "Cost Estimator", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "compliance-assist", label: "Compliance Assist", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "assistant-ui", label: "Assistant UI", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "job-runner", label: "Job Runner", roles: ["app_owner", "platform_admin"] },
  { slug: "ops-reports", label: "Ops Reports", roles: ["employee", "app_owner", "platform_admin"] },
  { slug: "vm-access-stub", label: "VM Access Stub", roles: ["app_owner", "platform_admin"] },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user, loading, logout } = useAuth();

  if (pathname === "/login") {
    return <>{children}</>;
  }

  const role = user?.platform_role || "employee";
  const visibleTools = user ? TOOL_LINKS.filter((t) => t.roles.includes(role)) : [];

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-title">Engineering Workspace</div>
          <div className="brand-sub">Isolated Platform v1.0</div>
        </div>

        <nav className="nav-group">
          <div className="nav-group-label">Workspace</div>
          <Link href="/" className={`nav-link ${pathname === "/" ? "active" : ""}`}>
            Home &amp; Catalog
          </Link>
          <Link href="/tasks" className={`nav-link ${pathname === "/tasks" ? "active" : ""}`}>
            My Tasks
          </Link>
          <Link href="/reviews" className={`nav-link ${pathname === "/reviews" ? "active" : ""}`}>
            Drafts &amp; Reviews
          </Link>
        </nav>

        {user && (
          <nav className="nav-group">
            <div className="nav-group-label">Engineering Tools</div>
            {visibleTools.map((tool) => {
              const href = `/tools/${tool.slug}`;
              return (
                <Link
                  key={tool.slug}
                  href={href}
                  className={`nav-link ${pathname === href ? "active" : ""}`}
                >
                  {tool.label}
                </Link>
              );
            })}
          </nav>
        )}

        <nav className="nav-group">
          <div className="nav-group-label">Governance</div>
          <Link href="/status" className={`nav-link ${pathname === "/status" ? "active" : ""}`}>
            Platform Status
          </Link>
          <Link href="/audit" className={`nav-link ${pathname === "/audit" ? "active" : ""}`}>
            Audit Log
          </Link>
        </nav>

        <div className="sidebar-footer">
          {loading ? (
            <div>Checking session...</div>
          ) : user ? (
            <div>
              <div style={{ color: "#fff", fontWeight: 600 }}>{user.display_name}</div>
              <div style={{ color: "#9ca3af", fontSize: 11.5, marginBottom: 8 }}>
                {user.username} · {user.platform_role}
              </div>
              <button className="btn btn-sm" onClick={() => void logout()} style={{ width: "100%", justifyContent: "center" }}>
                Sign out
              </button>
            </div>
          ) : (
            <Link href="/login" className="btn btn-primary btn-sm" style={{ width: "100%", justifyContent: "center" }}>
              Sign in
            </Link>
          )}
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <div className="banner-synth">Synthetic Data Only · Loopback 127.0.0.1:19080</div>
          <div className="row" style={{ fontSize: 13, color: "var(--text-muted)" }}>
            <span>PostgreSQL 16 FORCE RLS</span>
            {user && <span className="badge badge-info">{user.platform_role}</span>}
          </div>
        </header>
        <main className="content">{children}</main>
      </div>
    </div>
  );
}
