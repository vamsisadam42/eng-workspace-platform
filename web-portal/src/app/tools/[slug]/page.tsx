"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import React, { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

export default function ToolPage() {
  const params = useParams<{ slug: string }>();
  const slug = String(params?.slug || "");
  const { user, loading } = useAuth();
  const [error, setError] = useState("");
  const [output, setOutput] = useState<unknown>(null);

  // Inputs per tool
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
      apiFetch(`/tools/catalog-sample/api/items`)
        .then(setOutput)
        .catch((e: Error) => setError(e.message));
    } else if (slug === "schedule-hub") {
      apiFetch(`/tools/schedule-hub/api/schedule`)
        .then(setOutput)
        .catch((e: Error) => setError(e.message));
    } else if (slug === "compliance-assist") {
      apiFetch(`/tools/compliance-assist/api/matrix`)
        .then(setOutput)
        .catch((e: Error) => setError(e.message));
    } else if (slug === "job-runner") {
      apiFetch(`/tools/job-runner/api/jobs`)
        .then(setOutput)
        .catch((e: Error) => setError(e.message));
    } else if (slug === "ops-reports") {
      apiFetch(`/tools/ops-reports/api/equipment`)
        .then(setOutput)
        .catch((e: Error) => setError(e.message));
    } else if (slug === "vm-access-stub") {
      apiFetch(`/tools/vm-access-stub/api/entitlement?vm=${encodeURIComponent(vmName)}`)
        .then(setOutput)
        .catch((e: Error) => setError(e.message));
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
      const res = await fn();
      setOutput(res);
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
            <button className="btn" onClick={() => void runAction(() => apiFetch(`/tools/schedule-hub/api/schedule`))}>
              Refresh Schedule Analysis
            </button>
            <button className="btn" onClick={() => void runAction(() => apiFetch(`/tools/schedule-hub/api/saved`))}>
              Load My Saved Schedules
            </button>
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
            <div className="field">
              <label>Snapshot Title</label>
              <input type="text" value={saveTitle} onChange={(e) => setSaveTitle(e.target.value)} />
            </div>
            <div className="field">
              <label>Quantity</label>
              <input type="number" value={qty} onChange={(e) => setQty(Number(e.target.value))} />
            </div>
            <div className="field">
              <label>Unit Cost (USD)</label>
              <input type="text" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} />
            </div>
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
          <button
            className="btn btn-primary"
            onClick={() =>
              void runAction(() =>
                apiFetch("/tools/compliance-assist/api/intake", {
                  method: "POST",
                  body: JSON.stringify({
                    project_code: projectCode,
                    requirement_id: reqId,
                    control_family: controlFamily,
                    summary,
                    owner_team: ownerTeam,
                  }),
                })
              )
            }
          >
            Record Synthetic Intake
          </button>
        </div>
      )}

      {slug === "assistant-ui" && (
        <div className="card">
          <p style={{ margin: "0 0 10px", fontSize: 13, color: "var(--text-muted)" }}>
            Calls private <code>knowledge-search</code> internally with your verified role ACL and returns extractive quotes only.
          </p>
          <div className="row">
            <input type="text" value={question} onChange={(e) => setQuestion(e.target.value)} style={{ maxWidth: 460 }} />
            <button
              className="btn btn-primary"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/assistant-ui/api/ask", {
                    method: "POST",
                    body: JSON.stringify({ question }),
                  })
                )
              }
            >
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
            <button
              className="btn btn-primary"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/job-runner/api/run", {
                    method: "POST",
                    body: JSON.stringify({ job_name: jobName }),
                  })
                )
              }
            >
              Run Allowlisted Job
            </button>
          </div>
        </div>
      )}

      {slug === "ops-reports" && (
        <div className="card">
          <div className="row">
            <button className="btn btn-primary" onClick={() => void runAction(() => apiFetch("/tools/ops-reports/api/equipment"))}>
              Refresh Equipment Telemetry (ewp_reporting_ro)
            </button>
          </div>
        </div>
      )}

      {slug === "vm-access-stub" && (
        <div className="card">
          <div className="row">
            <input type="text" value={vmName} onChange={(e) => setVmName(e.target.value)} style={{ maxWidth: 240 }} />
            <button
              className="btn btn-primary"
              onClick={() =>
                void runAction(() =>
                  apiFetch("/tools/vm-access-stub/api/request", {
                    method: "POST",
                    body: JSON.stringify({ target_vm: vmName }),
                  })
                )
              }
            >
              Check Synthetic Entitlement
            </button>
          </div>
        </div>
      )}

      <div className="card">
        <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
          <strong>Live Service Response</strong>
          <span className="badge badge-info">Synthetic</span>
        </div>
        <pre className="mono" style={{ background: "var(--surface-alt)", padding: 12, borderRadius: 6, overflowX: "auto", margin: 0 }}>
          {output ? JSON.stringify(output, null, 2) : "Trigger an action above to inspect the live response."}
        </pre>
      </div>
    </div>
  );
}
