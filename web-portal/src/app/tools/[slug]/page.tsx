"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

function asRecord(val: unknown): Record<string, unknown> {
  return val && typeof val === "object" ? (val as Record<string, unknown>) : {};
}

function asArray(val: unknown): Record<string, unknown>[] {
  return Array.isArray(val) ? (val as Record<string, unknown>[]) : [];
}

function DataTable({ rows, columns }: { rows: Record<string, unknown>[]; columns: string[] }) {
  if (rows.length === 0) return <p style={{ color: "var(--text-muted)", fontSize: 13 }}>No records returned.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c}>{c.replace(/_/g, " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {columns.map((c) => {
                const v = r[c];
                const text = Array.isArray(v) ? v.join(", ") : v === null || v === undefined ? "—" : String(v);
                return (
                  <td key={c} className={c.includes("sha256") || c.includes("id") || c.includes("code") ? "mono" : ""}>
                    {c === "status" ? (
                      <span className={`badge ${text === "running" || text === "completed" || text === "accepted" || text === "ok" ? "badge-ok" : text === "maintenance" ? "badge-warn" : "badge-info"}`}>
                        {text}
                      </span>
                    ) : c === "receipt_sha256" || c === "content_sha256" ? (
                      text.slice(0, 14) + "…"
                    ) : (
                      text
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ToolPage() {
  const params = useParams<{ slug: string }>();
  const slug = String(params?.slug || "");
  const { user, loading } = useAuth();
  const [error, setError] = useState("");
  const [output, setOutput] = useState<unknown>(null);

  const [query, setQuery] = useState("");
  const [question, setQuestion] = useState("What is the synthetic torque value for bolts?");
  const [jobName, setJobName] = useState("validate_bom");
  const [qty, setQty] = useState(2);
  const [unitCost, setUnitCost] = useState("4200.00");
  const [claimedTotal, setClaimedTotal] = useState("");
  const [projectCode, setProjectCode] = useState("SYN-PUMP-RETROFIT");
  const [reqId, setReqId] = useState("REQ-SEC-02");
  const [controlFamily, setControlFamily] = useState("Audit");
  const [summary, setSummary] = useState("Confirm sanitized audit logging.");
  const [ownerTeam, setOwnerTeam] = useState("platform-eng");
  const [vmName, setVmName] = useState("ewp-lab-01");
  const [saveTitle, setSaveTitle] = useState("SYN-Q1-Snapshot");

  useEffect(() => {
    setError("");
    setOutput(null);
    if (!user) return;
    if (slug === "catalog-sample") {
      apiFetch(`/tools/catalog-sample/api/items`).then(setOutput).catch((e: Error) => setError(e.message));
    } else if (slug === "schedule-hub") {
      apiFetch(`/tools/schedule-hub/api/schedule`).then(setOutput).catch((e: Error) => setError(e.message));
    } else if (slug === "compliance-assist") {
      apiFetch(`/tools/compliance-assist/api/matrix`).then(setOutput).catch((e: Error) => setError(e.message));
    } else if (slug === "job-runner") {
      apiFetch(`/tools/job-runner/api/jobs`).then(setOutput).catch((e: Error) => setError(e.message));
    } else if (slug === "ops-reports") {
      apiFetch(`/tools/ops-reports/api/equipment`).then(setOutput).catch((e: Error) => setError(e.message));
    } else if (slug === "vm-access-stub") {
      apiFetch(`/tools/vm-access-stub/api/entitlement?vm=${encodeURIComponent(vmName)}`).then(setOutput).catch((e: Error) => setError(e.message));
    }
  }, [slug, user, vmName]);

  if (loading) return <div className="card">Loading...</div>;
  if (!user) {
    return (
      <div className="card">
        <p>Please sign in to access tool microservices.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  async function runAction(fn: () => Promise<unknown>) {
    setError("");
    try {
      setOutput(await fn());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Tool request failed.");
    }
  }

  if (slug === "knowledge-search") {
    return (
      <div className="card">
        <h1>Access Denied</h1>
        <div className="alert alert-error">
          <code>knowledge-search</code> is a private internal service with no gateway route. Use Assistant UI instead.
        </div>
      </div>
    );
  }

  const out = asRecord(output);

  return (
    <div>
      <div className="page-header">
        <h1>Tool: {slug}</h1>
        <p>Served by isolated non-root read-only container with fail-closed session verification.</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {slug === "catalog-sample" && (
        <div className="card">
          <div className="row">
            <input type="text" placeholder="Search code, name, spec..." value={query} onChange={(e) => setQuery(e.target.value)} style={{ maxWidth: 320 }} />
            <button className="btn btn-primary" onClick={() => void runAction(() => apiFetch(`/tools/catalog-sample/api/items?q=${encodeURIComponent(query)}`))}>
              Search Catalog
            </button>
          </div>
        </div>
      )}

      {slug === "schedule-hub" && (
        <div className="card">
          <div className="row" style={{ marginBottom: 8 }}>
            <input type="text" placeholder="Schedule snapshot title" value={saveTitle} onChange={(e) => setSaveTitle(e.target.value)} style={{ maxWidth: 260 }} />
            <button
              className="btn btn-primary"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/schedule-hub/api/save", {
                    method: "POST",
                    body: JSON.stringify({ title: saveTitle, weekly_capacity_hours: 40 }),
                  })
                )
              }
            >
              Save to PostgreSQL (FORCE RLS)
            </button>
          </div>
          <div className="row">
            <button className="btn" onClick={() => void runAction(() => apiFetch(`/tools/schedule-hub/api/schedule`))}>Refresh Schedule Analysis</button>
            <button className="btn" onClick={() => void runAction(() => apiFetch(`/tools/schedule-hub/api/saved`))}>Load My Saved Schedules</button>
            <button
              className="btn"
              onClick={() =>
                void runAction(async () => {
                  const resp = await fetch("/tools/schedule-hub/api/export-csv", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    credentials: "same-origin",
                    body: JSON.stringify({}),
                  });
                  return { csv_preview: await resp.text() };
                })
              }
            >
              Preview Safe CSV Export
            </button>
          </div>
        </div>
      )}

      {slug === "cost-estimator" && (
        <div className="card">
          <div className="grid grid-3">
            <div className="field"><label>Snapshot Title</label><input type="text" value={saveTitle} onChange={(e) => setSaveTitle(e.target.value)} /></div>
            <div className="field"><label>Quantity</label><input type="number" value={qty} onChange={(e) => setQty(Number(e.target.value))} /></div>
            <div className="field"><label>Unit Cost (USD)</label><input type="text" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} /></div>
          </div>
          <div className="field" style={{ maxWidth: 320 }}>
            <label>Claimed Total (optional reconciliation)</label>
            <input type="text" value={claimedTotal} onChange={(e) => setClaimedTotal(e.target.value)} placeholder="e.g. 9240.00" />
          </div>
          <div className="row">
            <button
              className="btn btn-primary"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/cost-estimator/api/estimate", {
                    method: "POST",
                    body: JSON.stringify({
                      contingency_pct: "10",
                      claimed_total: claimedTotal || undefined,
                      items: [{ code: "SEAL-KIT-A", description: "Synthetic seal kit", qty, unit_cost: unitCost }],
                    }),
                  })
                )
              }
            >
              Calculate Server-Side Decimal Total
            </button>
            <button
              className="btn"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/cost-estimator/api/save", {
                    method: "POST",
                    body: JSON.stringify({
                      title: saveTitle,
                      contingency_pct: "10",
                      items: [{ code: "SEAL-KIT-A", description: "Synthetic seal kit", qty, unit_cost: unitCost }],
                    }),
                  })
                )
              }
            >
              Save to PostgreSQL (FORCE RLS)
            </button>
            <button className="btn" onClick={() => void runAction(() => apiFetch("/tools/cost-estimator/api/saved"))}>
              Load My Saved Estimates
            </button>
          </div>
        </div>
      )}

      {slug === "compliance-assist" && (
        <div className="card">
          <div className="grid grid-2">
            <div className="field"><label>Project Code</label><input type="text" value={projectCode} onChange={(e) => setProjectCode(e.target.value)} /></div>
            <div className="field"><label>Requirement ID</label><input type="text" value={reqId} onChange={(e) => setReqId(e.target.value)} /></div>
            <div className="field"><label>Control Family</label><input type="text" value={controlFamily} onChange={(e) => setControlFamily(e.target.value)} /></div>
            <div className="field"><label>Owner Team</label><input type="text" value={ownerTeam} onChange={(e) => setOwnerTeam(e.target.value)} /></div>
          </div>
          <div className="field"><label>Summary</label><input type="text" value={summary} onChange={(e) => setSummary(e.target.value)} /></div>
          <div className="row">
            <button
              className="btn btn-primary"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/compliance-assist/api/intake", {
                    method: "POST",
                    body: JSON.stringify({ project_code: projectCode, requirement_id: reqId, control_family: controlFamily, summary, owner_team: ownerTeam }),
                  })
                )
              }
            >
              Record Synthetic Intake
            </button>
            <button className="btn" onClick={() => void runAction(() => apiFetch("/tools/compliance-assist/api/matrix"))}>
              Load Traceability Matrix
            </button>
          </div>
        </div>
      )}

      {slug === "assistant-ui" && (
        <div className="card">
          <p style={{ margin: "0 0 10px", fontSize: 13, color: "var(--text-muted)" }}>
            Calls private <code>knowledge-search</code> internally with your verified role ACL and returns extractive quotes only.
          </p>
          <div className="row">
            <input type="text" value={question} onChange={(e) => setQuestion(e.target.value)} style={{ maxWidth: 460 }} />
            <button className="btn btn-primary" onClick={() => void runAction(() => apiFetch("/tools/assistant-ui/api/ask", { method: "POST", body: JSON.stringify({ question }) }))}>
              Ask Grounded Assistant
            </button>
          </div>
        </div>
      )}

      {slug === "job-runner" && (
        <div className="card">
          <div className="row">
            <select value={jobName} onChange={(e) => setJobName(e.target.value)} style={{ maxWidth: 260 }}>
              <option value="validate_bom">validate_bom</option>
              <option value="check_schedule_cycles">check_schedule_cycles</option>
              <option value="compliance_summary">compliance_summary</option>
            </select>
            <button className="btn btn-primary" onClick={() => void runAction(() => apiFetch("/tools/job-runner/api/run", { method: "POST", body: JSON.stringify({ job_name: jobName }) }))}>
              Run Allowlisted Job
            </button>
            <button className="btn" onClick={() => void runAction(() => apiFetch("/tools/job-runner/api/jobs"))}>
              Refresh Run History
            </button>
          </div>
        </div>
      )}

      {slug === "ops-reports" && (
        <div className="card">
          <button className="btn btn-primary" onClick={() => void runAction(() => apiFetch("/tools/ops-reports/api/equipment"))}>
            Refresh Equipment Telemetry (ewp_reporting_ro)
          </button>
        </div>
      )}

      {slug === "vm-access-stub" && (
        <div className="card">
          <div className="row">
            <input type="text" value={vmName} onChange={(e) => setVmName(e.target.value)} style={{ maxWidth: 240 }} />
            <button className="btn btn-primary" onClick={() => void runAction(() => apiFetch("/tools/vm-access-stub/api/request", { method: "POST", body: JSON.stringify({ target_vm: vmName }) }))}>
              Check Synthetic Entitlement
            </button>
          </div>
        </div>
      )}

      {output !== null && (
        <div className="card">
          <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
            <strong>Live Service Output</strong>
            <div className="row">
              {typeof out.storage === "string" && <span className="badge badge-ok">{out.storage}</span>}
              {typeof out.db_role === "string" && <span className="badge badge-ok">{out.db_role}</span>}
              <span className="badge badge-info">Synthetic</span>
            </div>
          </div>

          {slug === "catalog-sample" && Array.isArray(out.items) && (
            <DataTable rows={asArray(out.items)} columns={["code", "name", "category", "spec", "lead_days"]} />
          )}

          {slug === "ops-reports" && Array.isArray(out.equipment) && (
            <DataTable rows={asArray(out.equipment)} columns={["asset_code", "site_name", "area_name", "status", "utilization_pct"]} />
          )}

          {slug === "compliance-assist" && Array.isArray(out.records) && (
            <DataTable rows={asArray(out.records)} columns={["intake_id", "project_code", "requirement_id", "control_family", "status", "submitted_by", "receipt_sha256"]} />
          )}

          {slug === "schedule-hub" && Array.isArray(out.tasks) && (
            <>
              <div className="row" style={{ marginBottom: 10 }}>
                <span className={`badge ${out.has_cycles ? "badge-deny" : "badge-ok"}`}>
                  {out.has_cycles ? "Cycles Detected" : "No Dependency Cycles"}
                </span>
                <span className="badge badge-info">Capacity: {String(out.weekly_capacity_hours ?? 40)} hrs/wk</span>
              </div>
              <DataTable rows={asArray(out.tasks)} columns={["id", "title", "owner_team", "week", "hours", "depends_on"]} />
            </>
          )}

          {slug === "schedule-hub" && Array.isArray(out.schedules) && (
            <DataTable rows={asArray(out.schedules)} columns={["schedule_id", "title", "weekly_capacity_hours", "has_cycles", "warning_count", "created_at"]} />
          )}

          {slug === "cost-estimator" && typeof out.computed_total === "string" && (
            <div className="row" style={{ marginBottom: 12 }}>
              <span className="badge badge-info">Subtotal: ${out.subtotal as string}</span>
              <span className="badge badge-warn">Contingency: ${out.contingency_amount as string}</span>
              <span className="badge badge-ok">Total: ${out.computed_total}</span>
              <span className={`badge ${out.reconciled ? "badge-ok" : "badge-deny"}`}>
                {out.reconciled ? "Reconciled" : `Mismatch (${String(out.reconciliation_delta)})`}
              </span>
            </div>
          )}

          {slug === "cost-estimator" && Array.isArray(out.estimates) && (
            <DataTable rows={asArray(out.estimates)} columns={["estimate_id", "title", "subtotal", "contingency_pct", "computed_total", "content_sha256"]} />
          )}

          {slug === "job-runner" && Array.isArray(out.history) && (
            <DataTable rows={asArray(out.history)} columns={["run_id", "job_name", "status", "executed_by", "executed_at"]} />
          )}

          {slug === "assistant-ui" && typeof out.answer === "string" && (
            <div className="alert alert-info">
              <strong>Grounded Answer ({String(out.mode)}):</strong> {out.answer}
              {Array.isArray(out.citations) && out.citations.length > 0 && (
                <ul style={{ margin: "8px 0 0", paddingLeft: 18 }}>
                  {asArray(out.citations).map((c, idx) => (
                    <li key={idx}><span className="mono">{String(c.doc_id)}</span> — {String(c.title)}</li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <details style={{ marginTop: 12 }}>
            <summary style={{ cursor: "pointer", fontSize: 12.5, color: "var(--text-muted)" }}>Inspect Raw JSON Payload</summary>
            <pre className="mono" style={{ background: "var(--surface-alt)", padding: 12, borderRadius: 6, overflowX: "auto", marginTop: 8 }}>
              {JSON.stringify(output, null, 2)}
            </pre>
          </details>
        </div>
      )}
    </div>
  );
}
