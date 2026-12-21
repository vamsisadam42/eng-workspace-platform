"use client";

import React, { useCallback, useEffect, useState } from "react";
import { IconSearch } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

export function CatalogSampleView() {
  const [items, setItems] = useState<Array<{ code: string; name: string; category: string; spec: string; lead_days: number }>>([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("All");
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<{ items: typeof items }>("/tools/catalog-sample/api/items")
      .then((r) => setItems(r.items || []))
      .catch((e: Error) => setError(e.message));
  }, []);

  const cats = ["All", ...Array.from(new Set(items.map((i) => i.category)))];
  const filtered = items.filter((i) => {
    const matchCat = cat === "All" || i.category === cat;
    const ql = q.trim().toLowerCase();
    const matchQ = !ql || `${i.code} ${i.name} ${i.spec}`.toLowerCase().includes(ql);
    return matchCat && matchQ;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Parts &amp; Standards Catalog</h1>
          <p>Approved engineering components, standards references, and typical lead times.</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="card">
        <div className="row between" style={{ marginBottom: 14 }}>
          <div className="search-wrap">
            <IconSearch />
            <input type="search" placeholder="Search part code, name, or standard…" value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <div className="row" style={{ gap: 6 }}>
            {cats.map((c) => (
              <button key={c} className={`chip ${cat === c ? "active" : ""}`} onClick={() => setCat(c)}>{c}</button>
            ))}
          </div>
        </div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Part Code</th><th>Component Name</th><th>Category</th><th>Standard</th><th>Lead Time</th></tr></thead>
            <tbody>
              {filtered.map((it) => (
                <tr key={it.code}>
                  <td className="mono" style={{ fontWeight: 700 }}>{it.code}</td>
                  <td style={{ fontWeight: 500 }}>{it.name}</td>
                  <td><span className="badge badge-info">{it.category}</span></td>
                  <td className="mono">{it.spec}</td>
                  <td><span className={`badge ${it.lead_days <= 21 ? "badge-ok" : it.lead_days <= 42 ? "badge-warn" : "badge-deny"}`}>{it.lead_days} days</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function ComplianceView() {
  const [records, setRecords] = useState<Array<{ intake_id: string; project_code: string; requirement_id: string; control_family: string; summary: string; status: string; submitted_by: string; receipt_sha256: string }>>([]);
  const [projectCode, setProjectCode] = useState("SYN-PUMP-RETROFIT");
  const [reqId, setReqId] = useState("REQ-SEC-03");
  const [family, setFamily] = useState("Access Control");
  const [ownerTeam, setOwnerTeam] = useState("platform-eng");
  const [summary, setSummary] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await apiFetch<{ records: typeof records }>("/tools/compliance-assist/api/matrix");
      setRecords(r.records || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load matrix.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      await apiFetch("/tools/compliance-assist/api/intake", {
        method: "POST",
        body: JSON.stringify({ project_code: projectCode, requirement_id: reqId, control_family: family, owner_team: ownerTeam, summary }),
      });
      setSummary("");
      setNotice("Compliance evidence recorded with SHA-256 receipt.");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record intake.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Compliance &amp; QA</h1>
          <p>Capture durable requirement evidence and track traceability across engineering controls.</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}
      <div className="grid grid-est" style={{ marginBottom: 18 }}>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Traceability Records</span><span className="badge badge-info">{records.length}</span></div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Requirement</th><th>Control Family</th><th>Status</th><th>Receipt</th></tr></thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.intake_id}>
                    <td className="mono" style={{ fontWeight: 700 }}>{r.intake_id}</td>
                    <td><div style={{ fontWeight: 600 }}>{r.requirement_id}</div><div style={{ fontSize: 12, color: "var(--text-muted)" }}>{r.project_code}</div></td>
                    <td><span className="badge">{r.control_family}</span></td>
                    <td><span className={`badge ${r.status === "accepted" ? "badge-ok" : "badge-info"}`}>{r.status}</span></td>
                    <td className="mono">{r.receipt_sha256.slice(0, 12)}…</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Record Evidence Intake</span></div>
          <form onSubmit={(e) => void submit(e)}>
            <div className="field"><label>Project Code</label><input type="text" value={projectCode} onChange={(e) => setProjectCode(e.target.value)} required /></div>
            <div className="field"><label>Requirement ID</label><input type="text" value={reqId} onChange={(e) => setReqId(e.target.value)} required /></div>
            <div className="field"><label>Control Family</label><input type="text" value={family} onChange={(e) => setFamily(e.target.value)} required /></div>
            <div className="field"><label>Owner Team</label><input type="text" value={ownerTeam} onChange={(e) => setOwnerTeam(e.target.value)} required /></div>
            <div className="field"><label>Evidence Summary</label><textarea value={summary} onChange={(e) => setSummary(e.target.value)} placeholder="Describe control verification…" required /></div>
            <button type="submit" className="btn btn-primary" style={{ width: "100%" }}>Submit Intake</button>
          </form>
        </div>
      </div>
    </div>
  );
}

export function JobRunnerView() {
  const [allowlist, setAllowlist] = useState<Array<{ job_name: string; description: string }>>([]);
  const [history, setHistory] = useState<Array<{ run_id: string; job_name: string; status: string; executed_by: string; executed_at: string }>>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await apiFetch<{ allowlist: typeof allowlist; history: typeof history }>("/tools/job-runner/api/jobs");
      setAllowlist(r.allowlist || []);
      setHistory(r.history || []);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Access restricted.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function runJob(name: string) {
    setError(""); setNotice("");
    try {
      const res = await apiFetch<{ run_id: string }>("/tools/job-runner/api/run", {
        method: "POST",
        body: JSON.stringify({ job_name: name }),
      });
      setNotice(`Job ${name} completed (${res.run_id}).`);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Job failed.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Automation Jobs</h1>
          <p>Trigger pre-approved validation jobs and review durable execution history.</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}
      <div className="grid grid-3" style={{ marginBottom: 18 }}>
        {allowlist.map((j) => (
          <div key={j.job_name} className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column" }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }} className="mono">{j.job_name}</div>
            <p style={{ fontSize: 13, color: "var(--text-muted)", flexGrow: 1, margin: "0 0 12px" }}>{j.description}</p>
            <button className="btn btn-primary btn-sm" onClick={() => void runJob(j.job_name)}>Run Job</button>
          </div>
        ))}
      </div>
      <div className="card">
        <div className="card-title"><span>Execution History</span><span className="badge">{history.length}</span></div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Run ID</th><th>Job</th><th>Status</th><th>Executed By</th><th>Timestamp</th></tr></thead>
            <tbody>
              {history.map((h) => (
                <tr key={h.run_id}>
                  <td className="mono" style={{ fontWeight: 700 }}>{h.run_id}</td>
                  <td className="mono">{h.job_name}</td>
                  <td><span className="badge badge-ok">{h.status}</span></td>
                  <td>{h.executed_by}</td>
                  <td className="mono">{h.executed_at.slice(0, 19).replace("T", " ")}Z</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function VmAccessView() {
  const [vm, setVm] = useState("ewp-lab-01");
  const [res, setRes] = useState<{ target_vm: string; role: string; entitled: boolean; reason: string } | null>(null);
  const [error, setError] = useState("");

  async function check() {
    setError("");
    try {
      const r = await apiFetch<NonNullable<typeof res>>("/tools/vm-access-stub/api/request", {
        method: "POST",
        body: JSON.stringify({ target_vm: vm }),
      });
      setRes(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Not entitled.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Lab Access</h1>
          <p>Check role-based entitlement for isolated engineering lab environments (preview).</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="card" style={{ maxWidth: 540 }}>
        <div className="field"><label>Target Lab Environment</label><input type="text" value={vm} onChange={(e) => setVm(e.target.value)} /></div>
        <button className="btn btn-primary" onClick={() => void check()}>Check Entitlement</button>
        {res && (
          <div className={`alert ${res.entitled ? "alert-success" : "alert-error"}`} style={{ marginTop: 14, marginBottom: 0 }}>
            <strong>{res.entitled ? "Approved:" : "Denied:"}</strong> {res.target_vm} — {res.reason}
          </div>
        )}
      </div>
    </div>
  );
}
