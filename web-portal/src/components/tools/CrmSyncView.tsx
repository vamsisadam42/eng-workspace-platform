"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

const API = "/tools/workspace-suite/api/crm";

interface CrmDeal {
  deal_id: string;
  deal_code: string;
  client_name: string;
  project_title: string;
  region: string;
  stage: "lead" | "proposal_sent" | "negotiation" | "won" | "lost";
  contract_value: string;
  target_margin_pct: string;
  source_proposal_code: string;
  billing_project_code: string;
  promoted_fat_id: string | null;
  promoted_schedule_id: string | null;
  actual_hours: number;
  actual_billed: number;
  burn_pct: number;
  notes: string;
}

interface ProposalLite {
  proposal_code: string;
  client_name: string;
  project_title: string;
  sell_price: string;
  target_margin_pct: string;
}

interface CrmSummary {
  deal_count: number;
  won_count: number;
  pipeline_value: string;
  won_backlog: string;
  avg_margin_pct: number;
  by_stage: Record<string, number>;
}

function fmtUsd(v: string | number): string {
  return Number(v || 0).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

export function CrmSyncView() {
  const [deals, setDeals] = useState<CrmDeal[]>([]);
  const [summary, setSummary] = useState<CrmSummary | null>(null);
  const [proposals, setProposals] = useState<ProposalLite[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    client_name: "",
    project_title: "",
    region: "USA",
    stage: "proposal_sent",
    contract_value: "125000",
    target_margin_pct: "22",
    source_proposal_code: "",
    billing_project_code: "",
    notes: "",
  });

  const load = useCallback(async () => {
    try {
      const r = await apiFetch<{ deals: CrmDeal[]; summary: CrmSummary; available_proposals: ProposalLite[] }>(`${API}/deals`);
      setDeals(r.deals || []);
      setSummary(r.summary || null);
      setProposals(r.available_proposals || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load CRM deals.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function createDeal(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      const r = await apiFetch<{ deals: CrmDeal[]; summary: CrmSummary; available_proposals: ProposalLite[] }>(`${API}/deals`, {
        method: "POST",
        body: JSON.stringify(form),
      });
      setDeals(r.deals); setSummary(r.summary); setProposals(r.available_proposals);
      setForm((p) => ({ ...p, client_name: "", project_title: "", source_proposal_code: "", billing_project_code: "", notes: "" }));
      setNotice("Deal added to commercial pipeline.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create deal.");
    }
  }

  async function changeStage(dealId: string, stage: string) {
    setError(""); setNotice("");
    try {
      const r = await apiFetch<{ deals: CrmDeal[]; summary: CrmSummary; available_proposals: ProposalLite[] }>(`${API}/stage`, {
        method: "POST",
        body: JSON.stringify({ deal_id: dealId, stage }),
      });
      setDeals(r.deals); setSummary(r.summary);
      setNotice(`Deal stage updated to ${stage.replace("_", " ")}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Stage update failed.");
    }
  }

  async function promoteDeal(d: CrmDeal) {
    setError(""); setNotice("");
    try {
      const res = await apiFetch<{ already_promoted: boolean; fat_tests_created?: number; billing_project_code: string }>(`${API}/promote`, {
        method: "POST",
        body: JSON.stringify({ deal_id: d.deal_id }),
      });
      if (res.already_promoted) {
        setNotice(`${d.deal_code} was already promoted to Delivery (billing code ${res.billing_project_code}).`);
      } else {
        setNotice(`Promoted ${d.deal_code}! Auto-created Schedule Hub project, FAT Suite package (${res.fat_tests_created || 34} tests), and linked billing code ${res.billing_project_code}.`);
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Promotion failed.");
    }
  }

  function importProposal(p: ProposalLite) {
    setForm((prev) => ({
      ...prev,
      client_name: p.client_name,
      project_title: p.project_title,
      contract_value: p.sell_price,
      target_margin_pct: p.target_margin_pct,
      source_proposal_code: p.proposal_code,
    }));
    setNotice(`Pulled commercial terms from saved proposal ${p.proposal_code}. Click “Add Deal” to sync.`);
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>CRM &amp; Commercial Sync</h1>
          <p>End-to-end handoff: Proposals → Pipeline → Won PO → 1-click spawn of Schedule Hub, FAT Suite (34 tests) &amp; Timesheet burn tracking.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {/* KPI Strip */}
      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#1d6fe8" }}>
          <span className="kpi-label">Active Pipeline</span>
          <div className="kpi-value">{summary ? fmtUsd(summary.pipeline_value) : "—"}</div>
          <span className="kpi-sub">{summary ? `${summary.deal_count} deals tracked` : "—"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <span className="kpi-label">Won Backlog</span>
          <div className="kpi-value">{summary ? fmtUsd(summary.won_backlog) : "—"}</div>
          <span className="kpi-sub">{summary ? `${summary.won_count} won projects` : "—"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <span className="kpi-label">Avg Target Margin</span>
          <div className="kpi-value">{summary ? `${summary.avg_margin_pct}%` : "—"}</div>
          <span className="kpi-sub">Active &amp; won deals</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#6366f1" }}>
          <span className="kpi-label">Saved Proposals Ready</span>
          <div className="kpi-value">{proposals.length}</div>
          <span className="kpi-sub">From Proposal Builder</span>
        </div>
      </div>

      {/* Pipeline Table */}
      <div className="card">
        <div className="card-title"><span>Commercial Pipeline &amp; Live Burn vs Budget</span><span className="badge badge-info">{deals.length}</span></div>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Deal / Billing</th><th>Client &amp; Project</th><th>Region</th><th>Value / Margin</th><th>Timesheet Burn</th><th>Stage</th><th>Delivery Handoff</th></tr></thead>
            <tbody>
              {deals.map((d) => (
                <tr key={d.deal_id}>
                  <td>
                    <div className="mono" style={{ fontWeight: 700 }}>{d.deal_code}</div>
                    <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>{d.billing_project_code || "—"}</div>
                  </td>
                  <td>
                    <div style={{ fontWeight: 600 }}>{d.project_title}</div>
                    <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{d.client_name}{d.source_proposal_code ? ` · ${d.source_proposal_code}` : ""}</div>
                  </td>
                  <td><span className="badge">{d.region}</span></td>
                  <td className="mono">{fmtUsd(d.contract_value)}<div style={{ fontSize: 11, color: "var(--text-muted)" }}>{d.target_margin_pct}% margin</div></td>
                  <td style={{ minWidth: 140 }}>
                    <div className="row between" style={{ fontSize: 11, marginBottom: 3 }}>
                      <span className="mono">{d.actual_hours.toFixed(0)}h · {fmtUsd(d.actual_billed)}</span>
                      <span className="mono">{d.burn_pct}%</span>
                    </div>
                    <div className="bar-track"><div className={`bar-fill ${d.burn_pct > 90 ? "bar-danger" : d.burn_pct > 60 ? "bar-warn" : "bar-ok"}`} style={{ width: `${Math.min(100, d.burn_pct)}%` }} /></div>
                  </td>
                  <td>
                    <select value={d.stage} onChange={(e) => void changeStage(d.deal_id, e.target.value)} style={{ width: 130, padding: "4px 6px", fontSize: 12 }}>
                      <option value="lead">Lead</option>
                      <option value="proposal_sent">Proposal Sent</option>
                      <option value="negotiation">Negotiation</option>
                      <option value="won">Won</option>
                      <option value="lost">Lost</option>
                    </select>
                  </td>
                  <td>
                    {d.promoted_fat_id ? (
                      <div className="row" style={{ gap: 6 }}>
                        <Link href="/tools/fat-suite" className="badge badge-ok">FAT ↗</Link>
                        <Link href="/tools/schedule-hub" className="badge badge-info">Sched ↗</Link>
                      </div>
                    ) : (
                      <button className="btn btn-primary btn-sm" onClick={() => void promoteDeal(d)}>Promote →</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Deal + Pull from Proposal Builder */}
      <div className="grid grid-est">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Add Commercial Deal</span></div>
          <form onSubmit={(e) => void createDeal(e)}>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field"><label>Client Name</label><input type="text" value={form.client_name} onChange={(e) => setForm((p) => ({ ...p, client_name: e.target.value }))} required /></div>
              <div className="field"><label>Project Title</label><input type="text" value={form.project_title} onChange={(e) => setForm((p) => ({ ...p, project_title: e.target.value }))} required /></div>
              <div className="field">
                <label>Region</label>
                <select value={form.region} onChange={(e) => setForm((p) => ({ ...p, region: e.target.value }))}>
                  <option value="USA">USA</option>
                  <option value="AUS">AUS</option>
                  <option value="OTHER">OTHER</option>
                </select>
              </div>
              <div className="field"><label>Billing Project Code</label><input type="text" placeholder="e.g., US-BIO-104" value={form.billing_project_code} onChange={(e) => setForm((p) => ({ ...p, billing_project_code: e.target.value }))} /></div>
              <div className="field"><label>Contract Value (USD)</label><input type="number" min={0} step="0.01" value={form.contract_value} onChange={(e) => setForm((p) => ({ ...p, contract_value: e.target.value }))} /></div>
              <div className="field"><label>Target Margin %</label><input type="number" min={0} max={95} value={form.target_margin_pct} onChange={(e) => setForm((p) => ({ ...p, target_margin_pct: e.target.value }))} /></div>
            </div>
            <button type="submit" className="btn btn-primary">Add Deal to Pipeline</button>
          </form>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Sync from Proposal Builder</span></div>
          {proposals.length === 0 ? (
            <p style={{ fontSize: 12.5, color: "var(--text-muted)", margin: 0 }}>No saved proposals in your workspace yet. Create one in <Link href="/tools/cost-estimator">Proposal Builder</Link> to sync here.</p>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
              {proposals.map((p) => (
                <div key={p.proposal_code} className="svc-row" style={{ marginBottom: 0 }}>
                  <div>
                    <div className="mono" style={{ fontWeight: 700 }}>{p.proposal_code} · {fmtUsd(p.sell_price)}</div>
                    <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{p.client_name} — {p.project_title}</div>
                  </div>
                  <button className="btn btn-sm" onClick={() => importProposal(p)}>Pull</button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
