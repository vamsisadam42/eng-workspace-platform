"use client";

import React, { useCallback, useEffect, useState } from "react";
import { IconPlus, IconTrash } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

interface LineItem {
  code: string;
  description: string;
  qty: string;
  unit_cost: string;
}

interface CalcResult {
  subtotal: string;
  contingency_pct: string;
  contingency_amount: string;
  computed_total: string;
  reconciled: boolean;
  reconciliation_delta: string;
}

interface SavedEstimate {
  estimate_id: string;
  title: string;
  subtotal: string;
  contingency_pct: string;
  computed_total: string;
  content_sha256: string;
  created_at: string;
}

export function CostEstimatorView() {
  const [title, setTitle] = useState("Pump Seal Retrofit BoM");
  const [contingency, setContingency] = useState("10");
  const [claimedTotal, setClaimedTotal] = useState("");
  const [items, setItems] = useState<LineItem[]>([
    { code: "SEAL-KIT-A", description: "Dual Mechanical Seal Kit", qty: "2", unit_cost: "4200.00" },
    { code: "LABOR-HRS", description: "Field Installation Labor", qty: "45", unit_cost: "143.33" },
  ]);
  const [result, setResult] = useState<CalcResult | null>(null);
  const [saved, setSaved] = useState<SavedEstimate[]>([]);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const loadSaved = useCallback(async () => {
    try {
      const res = await apiFetch<{ estimates: SavedEstimate[] }>("/tools/cost-estimator/api/saved");
      setSaved(res.estimates || []);
    } catch {
      // Ignore initial load error if unauthenticated
    }
  }, []);

  useEffect(() => { void loadSaved(); }, [loadSaved]);

  function updateRow(idx: number, key: keyof LineItem, val: string) {
    setItems((prev) => prev.map((it, i) => (i === idx ? { ...it, [key]: val } : it)));
  }

  async function calculate() {
    setError("");
    setNotice("");
    try {
      const res = await apiFetch<CalcResult>("/tools/cost-estimator/api/estimate", {
        method: "POST",
        body: JSON.stringify({ items, contingency_pct: contingency, claimed_total: claimedTotal || undefined }),
      });
      setResult(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Calculation failed.");
    }
  }

  async function saveEstimate() {
    setError("");
    setNotice("");
    try {
      const res = await apiFetch<{ estimate: SavedEstimate }>("/tools/cost-estimator/api/save", {
        method: "POST",
        body: JSON.stringify({ title, items, contingency_pct: contingency }),
      });
      setNotice(`Saved estimate “${res.estimate.title}” ($${res.estimate.computed_total}) privately to your account.`);
      await loadSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save estimate.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Cost Estimator</h1>
          <p>Build Bill of Materials estimates with server-side decimal precision and reconciliation checks.</p>
        </div>
        <button className="btn" onClick={() => setItems((p) => [...p, { code: `ITEM-${p.length + 1}`, description: "", qty: "1", unit_cost: "0.00" }])}>
          <IconPlus /> Add Line Item
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="grid grid-est" style={{ marginBottom: 18 }}>
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Bill of Materials</span><span className="badge">{items.length} items</span></div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Code</th><th>Description</th><th style={{ width: 88 }}>Qty</th><th style={{ width: 130 }}>Unit Cost ($)</th><th style={{ width: 46 }} /></tr>
              </thead>
              <tbody>
                {items.map((it, idx) => (
                  <tr key={idx}>
                    <td><input type="text" value={it.code} onChange={(e) => updateRow(idx, "code", e.target.value)} className="mono" /></td>
                    <td><input type="text" value={it.description} onChange={(e) => updateRow(idx, "description", e.target.value)} placeholder="Line description" /></td>
                    <td><input type="text" value={it.qty} onChange={(e) => updateRow(idx, "qty", e.target.value)} className="mono" /></td>
                    <td><input type="text" value={it.unit_cost} onChange={(e) => updateRow(idx, "unit_cost", e.target.value)} className="mono" /></td>
                    <td>
                      <button className="btn btn-ghost btn-sm" onClick={() => setItems((p) => p.filter((_, i) => i !== idx))} disabled={items.length === 1} aria-label="Remove item">
                        <IconTrash />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Estimate Summary</span></div>
          <div className="field"><label>Snapshot Title</label><input type="text" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
          <div className="grid grid-2" style={{ gap: 10 }}>
            <div className="field"><label>Contingency (%)</label><input type="text" value={contingency} onChange={(e) => setContingency(e.target.value)} /></div>
            <div className="field"><label>Reconcile vs ($)</label><input type="text" value={claimedTotal} onChange={(e) => setClaimedTotal(e.target.value)} placeholder="Optional" /></div>
          </div>

          {result && (
            <div style={{ background: "var(--surface-alt)", border: "1px solid var(--border)", borderRadius: 10, padding: 14, marginBottom: 14 }}>
              <div className="row between" style={{ fontSize: 13, marginBottom: 4 }}><span>Subtotal</span><span className="mono">${result.subtotal}</span></div>
              <div className="row between" style={{ fontSize: 13, marginBottom: 8 }}><span>Contingency ({result.contingency_pct}%)</span><span className="mono">${result.contingency_amount}</span></div>
              <div className="row between" style={{ fontSize: 17, fontWeight: 800, borderTop: "1px solid var(--border)", paddingTop: 8 }}>
                <span>Total</span><span>${result.computed_total}</span>
              </div>
              <div style={{ marginTop: 10 }}>
                <span className={`badge ${result.reconciled ? "badge-ok" : "badge-deny"}`}>
                  {result.reconciled ? "Reconciled" : `Delta: $${result.reconciliation_delta}`}
                </span>
              </div>
            </div>
          )}

          <div className="row" style={{ flexDirection: "column", alignItems: "stretch" }}>
            <button className="btn btn-primary" onClick={() => void calculate()}>Calculate Verified Total</button>
            <button className="btn" onClick={() => void saveEstimate()}>Save Estimate Privately</button>
          </div>
        </div>
      </div>

      <div className="card">
        <div className="card-title"><span>My Saved Estimates</span><span className="badge">{saved.length}</span></div>
        {saved.length === 0 ? (
          <p style={{ color: "var(--text-muted)", fontSize: 13, margin: 0 }}>No saved estimates yet.</p>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Subtotal</th><th>Contingency</th><th>Total</th><th>Digest</th><th>Saved</th></tr></thead>
              <tbody>
                {saved.map((e) => (
                  <tr key={e.estimate_id}>
                    <td style={{ fontWeight: 600 }}>{e.title}</td>
                    <td className="mono">${e.subtotal}</td>
                    <td className="mono">{e.contingency_pct}%</td>
                    <td className="mono" style={{ fontWeight: 700 }}>${e.computed_total}</td>
                    <td className="mono">{e.content_sha256.slice(0, 12)}…</td>
                    <td className="mono">{e.created_at.slice(0, 16).replace("T", " ")}Z</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
