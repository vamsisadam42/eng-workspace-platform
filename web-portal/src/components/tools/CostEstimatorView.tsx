"use client";

import React, { useCallback, useEffect, useState } from "react";
import { IconPlus, IconTrash } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

interface WbsPhase {
  phase_code: string;
  phase_name: string;
  role: string;
  hours: string;
  norm_units: string;
  norm_rate_hrs: string;
}

interface EquipmentItem {
  code: string;
  description: string;
  qty: string;
  unit_cost: string;
  vendor: string;
  vendor_status: string;
  lead_days: number;
  markup_pct: string;
}

interface ProposalTemplate {
  template_key: string;
  label: string;
  discipline: string;
  default_weeks: number;
  scope_summary: string;
  wbs_phases: WbsPhase[];
  equipment_items: EquipmentItem[];
  assumptions: string[];
  exclusions: string[];
}

interface CatalogPart {
  code: string;
  name: string;
  category: string;
  spec: string;
  lead_days: number;
}

interface ProposalCalc {
  pricing_method: string;
  currency: string;
  total_hours: string;
  blended_rate: string;
  labor_total: string;
  equipment_subtotal: string;
  freight_pct: string;
  freight_amount: string;
  equipment_total: string;
  contingency_pct: string;
  contingency_amount: string;
  direct_cost: string;
  target_margin_pct: string;
  gross_profit: string;
  sell_price: string;
  max_lead_days: number;
  estimated_weeks: number;
  wbs_breakdown: Array<{ phase_code: string; phase_name: string; role: string; hours: string; rate: string; cost: string }>;
  equipment_breakdown: Array<{ code: string; description: string; vendor: string; vendor_status: string; qty: string; unit_cost: string; markup_pct: string; lead_days: number; line_total: string }>;
}

interface SavedProposal {
  proposal_id: string;
  proposal_code: string;
  revision: number;
  client_name: string;
  project_title: string;
  status: string;
  sell_price: string;
  target_margin_pct: string;
  updated_at: string;
  payload_json: Record<string, unknown>;
}

type TabKey = "brief" | "wbs" | "equipment" | "commercial" | "document" | "saved";

export function CostEstimatorView() {
  const [tab, setTab] = useState<TabKey>("brief");
  const [templates, setTemplates] = useState<ProposalTemplate[]>([]);
  const [catalog, setCatalog] = useState<CatalogPart[]>([]);
  const [rateCard, setRateCard] = useState<Record<string, string>>({});
  const [savedProposals, setSavedProposals] = useState<SavedProposal[]>([]);
  const [calc, setCalc] = useState<ProposalCalc | null>(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  // Proposal state
  const [proposalCode, setProposalCode] = useState("PROP-2026-014");
  const [revision, setRevision] = useState(1);
  const [clientName, setClientName] = useState("Apex Biopharma Inc.");
  const [projectTitle, setProjectTitle] = useState("Cooling-Loop-A Dual-Seal Retrofit");
  const [facility, setFacility] = useState("Plant-North · Building B");
  const [templateKey, setTemplateKey] = useState("biopharma_cooling");
  const [pricingMethod, setPricingMethod] = useState<"staff_loading" | "wbs_norms">("staff_loading");
  const [currency, setCurrency] = useState("USD");
  const [validityDays, setValidityDays] = useState(30);
  const [freightPct, setFreightPct] = useState("4");
  const [contingencyPct, setContingencyPct] = useState("10");
  const [targetMarginPct, setTargetMarginPct] = useState("22");
  const [status, setStatus] = useState("draft");
  const [scopeSummary, setScopeSummary] = useState("Complete engineering, vendor equipment pricing, FAT/SAT verification, and commissioning support.");
  const [wbsPhases, setWbsPhases] = useState<WbsPhase[]>([]);
  const [equipmentItems, setEquipmentItems] = useState<EquipmentItem[]>([]);
  const [assumptionsText, setAssumptionsText] = useState("");
  const [exclusionsText, setExclusionsText] = useState("");

  const buildPayload = useCallback(() => ({
    proposal_code: proposalCode,
    revision,
    client_name: clientName,
    project_title: projectTitle,
    facility,
    template_key: templateKey,
    pricing_method: pricingMethod,
    currency,
    validity_days: validityDays,
    freight_pct: freightPct,
    contingency_pct: contingencyPct,
    target_margin_pct: targetMarginPct,
    status,
    scope_summary: scopeSummary,
    rate_card: rateCard,
    wbs_phases: wbsPhases,
    equipment_items: equipmentItems,
    assumptions: assumptionsText.split("\n").map((s) => s.trim()).filter(Boolean),
    exclusions: exclusionsText.split("\n").map((s) => s.trim()).filter(Boolean),
  }), [proposalCode, revision, clientName, projectTitle, facility, templateKey, pricingMethod, currency, validityDays, freightPct, contingencyPct, targetMarginPct, status, scopeSummary, rateCard, wbsPhases, equipmentItems, assumptionsText, exclusionsText]);

  const applyTemplate = useCallback((tpl: ProposalTemplate) => {
    setTemplateKey(tpl.template_key);
    setProjectTitle(tpl.label);
    setScopeSummary(tpl.scope_summary);
    setWbsPhases(tpl.wbs_phases.map((p) => ({ ...p })));
    setEquipmentItems(tpl.equipment_items.map((e) => ({ ...e })));
    setAssumptionsText(tpl.assumptions.join("\n"));
    setExclusionsText(tpl.exclusions.join("\n"));
    setNotice(`Auto-populated WBS, equipment quotes, and commercial terms from “${tpl.label}”.`);
  }, []);

  const loadSaved = useCallback(async () => {
    try {
      const r = await apiFetch<{ proposals: SavedProposal[] }>("/tools/cost-estimator/api/proposals");
      setSavedProposals(r.proposals || []);
    } catch {
      // Ignore if unauthenticated
    }
  }, []);

  useEffect(() => {
    apiFetch<{ rate_card: Record<string, string>; templates: ProposalTemplate[]; catalog_items: CatalogPart[] }>("/tools/cost-estimator/api/templates")
      .then((res) => {
        setRateCard(res.rate_card || {});
        setTemplates(res.templates || []);
        setCatalog(res.catalog_items || []);
        if (res.templates?.[0]) {
          const tpl = res.templates[0];
          setTemplateKey(tpl.template_key);
          setProjectTitle(tpl.label);
          setScopeSummary(tpl.scope_summary);
          setWbsPhases(tpl.wbs_phases.map((p) => ({ ...p })));
          setEquipmentItems(tpl.equipment_items.map((e) => ({ ...e })));
          setAssumptionsText(tpl.assumptions.join("\n"));
          setExclusionsText(tpl.exclusions.join("\n"));
        }
      })
      .catch((e: Error) => setError(e.message));
    void loadSaved();
  }, [loadSaved]);

  const recalculate = useCallback(async () => {
    if (wbsPhases.length === 0 && equipmentItems.length === 0) return;
    try {
      const res = await apiFetch<ProposalCalc>("/tools/cost-estimator/api/calculate-proposal", {
        method: "POST",
        body: JSON.stringify(buildPayload()),
      });
      setCalc(res);
      setError("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Calculation failed.");
    }
  }, [buildPayload, wbsPhases.length, equipmentItems.length]);

  useEffect(() => {
    const id = setTimeout(() => { void recalculate(); }, 220);
    return () => clearTimeout(id);
  }, [recalculate]);

  async function saveProposal() {
    setError(""); setNotice("");
    try {
      const res = await apiFetch<{ proposal: SavedProposal }>("/tools/cost-estimator/api/proposals", {
        method: "POST",
        body: JSON.stringify(buildPayload()),
      });
      setNotice(`Saved ${res.proposal.proposal_code} Rev ${res.proposal.revision} (${currency} ${res.proposal.sell_price}) privately to PostgreSQL.`);
      await loadSaved();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to save proposal.");
    }
  }

  async function downloadFile(endpoint: string, filename: string) {
    setError("");
    try {
      const resp = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify(buildPayload()),
      });
      if (!resp.ok) throw new Error(`Export failed (${resp.status})`);
      const blob = await resp.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      setNotice(`Generated and downloaded ${filename}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Export failed.");
    }
  }

  function importCatalogPart(part: CatalogPart) {
    setEquipmentItems((prev) => [
      ...prev,
      {
        code: part.code,
        description: `${part.name} (${part.spec})`,
        qty: "1",
        unit_cost: "1500.00",
        vendor: "Preferred Vendor",
        vendor_status: "RFQ Pending",
        lead_days: part.lead_days,
        markup_pct: "10",
      },
    ]);
    setNotice(`Added ${part.code} from Parts Catalog to Equipment Pricing.`);
  }

  function loadProposal(sp: SavedProposal) {
    const p = sp.payload_json;
    setProposalCode(String(p.proposal_code || sp.proposal_code));
    setRevision(Number(p.revision || sp.revision));
    setClientName(String(p.client_name || sp.client_name));
    setProjectTitle(String(p.project_title || sp.project_title));
    setFacility(String(p.facility || ""));
    setPricingMethod((p.pricing_method as "staff_loading" | "wbs_norms") || "staff_loading");
    setCurrency(String(p.currency || "USD"));
    setFreightPct(String(p.freight_pct || "4"));
    setContingencyPct(String(p.contingency_pct || "10"));
    setTargetMarginPct(String(p.target_margin_pct || "22"));
    setStatus(String(p.status || "draft"));
    setScopeSummary(String(p.scope_summary || ""));
    if (Array.isArray(p.wbs_phases)) setWbsPhases(p.wbs_phases as WbsPhase[]);
    if (Array.isArray(p.equipment_items)) setEquipmentItems(p.equipment_items as EquipmentItem[]);
    if (Array.isArray(p.assumptions)) setAssumptionsText((p.assumptions as string[]).join("\n"));
    if (Array.isArray(p.exclusions)) setExclusionsText((p.exclusions as string[]).join("\n"));
    setTab("commercial");
    setNotice(`Loaded ${sp.proposal_code} Rev ${sp.revision}.`);
  }

  const roles = Object.keys(rateCard).length > 0 ? Object.keys(rateCard) : ["Project Engineer", "Senior Process/Controls", "Principal Engineer", "CAD / Designer", "QA / CSV Specialist", "Project Manager"];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Engineering Proposal &amp; Cost Estimator</h1>
          <p>End-to-end project planning: template WBS, staff loading, equipment RFQ pricing, margin rollup, client proposal doc, and auto-generated PPTX deck.</p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => void downloadFile("/tools/cost-estimator/api/export-proposal-csv", `${proposalCode}-BoM.csv`)}>Export CSV</button>
          <button className="btn" onClick={() => void downloadFile("/tools/cost-estimator/api/export-pptx", `${proposalCode}-Rev${revision}.pptx`)}>Download PPTX Deck</button>
          <button className="btn btn-primary" onClick={() => void saveProposal()}>Save Rev {revision}</button>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {/* Top Live Commercial KPI Strip */}
      <div className="grid grid-5" style={{ marginBottom: 16 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#3b82f6" }}>
          <div className="kpi-top"><span>Engineering Labor</span><span className="mono">{calc?.total_hours || "0"} hrs</span></div>
          <div className="kpi-value" style={{ fontSize: 20 }}>{currency} {calc?.labor_total || "0.00"}</div>
          <div className="kpi-sub">Blended: {currency} {calc?.blended_rate || "0"}/hr</div>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#0ea5e9" }}>
          <div className="kpi-top"><span>Equipment &amp; Freight</span><span className="mono">{equipmentItems.length} lines</span></div>
          <div className="kpi-value" style={{ fontSize: 20 }}>{currency} {calc?.equipment_total || "0.00"}</div>
          <div className="kpi-sub">Max lead: {calc?.max_lead_days || 0} days</div>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <div className="kpi-top"><span>Contingency</span><span className="mono">{contingencyPct}%</span></div>
          <div className="kpi-value" style={{ fontSize: 20 }}>{currency} {calc?.contingency_amount || "0.00"}</div>
          <div className="kpi-sub">Direct: {currency} {calc?.direct_cost || "0.00"}</div>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <div className="kpi-top"><span>Gross Profit</span><span className="mono">{targetMarginPct}% margin</span></div>
          <div className="kpi-value" style={{ fontSize: 20, color: "var(--success-fg)" }}>{currency} {calc?.gross_profit || "0.00"}</div>
          <div className="kpi-sub">Est. delivery: {calc?.estimated_weeks || 0} wks</div>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#6366f1" }}>
          <div className="kpi-top"><span>Client Sell Price</span><span className="mono">Rev {revision}</span></div>
          <div className="kpi-value" style={{ fontSize: 21 }}>{currency} {calc?.sell_price || "0.00"}</div>
          <div className="kpi-sub">{proposalCode} · {status}</div>
        </div>
      </div>

      {/* Studio Workflow Tabs */}
      <div className="row" style={{ marginBottom: 16, gap: 6 }}>
        {([
          ["brief", "1. Brief & Template"],
          ["wbs", "2. WBS & Staff Loading"],
          ["equipment", "3. Equipment Pricing"],
          ["commercial", "4. Commercial Rollup"],
          ["document", "5. Proposal Doc & PPTX"],
          ["saved", `6. Saved (${savedProposals.length})`],
        ] as Array<[TabKey, string]>).map(([k, lbl]) => (
          <button key={k} className={`chip ${tab === k ? "active" : ""}`} onClick={() => setTab(k)}>{lbl}</button>
        ))}
      </div>

      {/* TAB 1: Brief & Template */}
      {tab === "brief" && (
        <div className="grid grid-launchpad">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Project Intake &amp; Client Brief</span><span className="route-chip">{proposalCode}</span></div>
            <div className="grid grid-3" style={{ gap: 10 }}>
              <div className="field"><label>Proposal Code</label><input type="text" value={proposalCode} onChange={(e) => setProposalCode(e.target.value)} /></div>
              <div className="field"><label>Revision</label><input type="number" min={1} value={revision} onChange={(e) => setRevision(Number(e.target.value) || 1)} /></div>
              <div className="field">
                <label>Status</label>
                <select value={status} onChange={(e) => setStatus(e.target.value)}>
                  <option value="draft">Draft</option>
                  <option value="ready_for_review">Ready for Review</option>
                  <option value="client_issued">Client Issued</option>
                  <option value="won">Won</option>
                </select>
              </div>
            </div>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field"><label>Client Organization</label><input type="text" value={clientName} onChange={(e) => setClientName(e.target.value)} /></div>
              <div className="field"><label>Facility / Site</label><input type="text" value={facility} onChange={(e) => setFacility(e.target.value)} /></div>
            </div>
            <div className="field"><label>Project Title</label><input type="text" value={projectTitle} onChange={(e) => setProjectTitle(e.target.value)} /></div>
            <div className="field"><label>Executive Scope Summary</label><textarea value={scopeSummary} onChange={(e) => setScopeSummary(e.target.value)} /></div>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field"><label>Assumptions (one per line)</label><textarea value={assumptionsText} onChange={(e) => setAssumptionsText(e.target.value)} /></div>
              <div className="field"><label>Exclusions (one per line)</label><textarea value={exclusionsText} onChange={(e) => setExclusionsText(e.target.value)} /></div>
            </div>
          </div>

          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Automated Engineering Templates</span></div>
            <p style={{ fontSize: 12.5, color: "var(--text-muted)", marginTop: 0 }}>
              Select a template to auto-populate WBS phases, role loading, equipment RFQ items, assumptions, and exclusions.
            </p>
            <div className="spoke-list">
              {templates.map((t) => (
                <div key={t.template_key} className="svc-row" style={{ flexDirection: "column", alignItems: "stretch" }}>
                  <div className="row between">
                    <strong style={{ fontSize: 13.5 }}>{t.label}</strong>
                    <span className="badge badge-info">{t.discipline}</span>
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                    {t.wbs_phases.length} WBS phases · {t.equipment_items.length} RFQ items · ~{t.default_weeks} wks
                  </div>
                  <button className={`btn btn-sm ${templateKey === t.template_key ? "btn-primary" : ""}`} onClick={() => applyTemplate(t)}>
                    {templateKey === t.template_key ? "Template Applied" : "Auto-Populate Proposal →"}
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* TAB 2: WBS & Staff Loading */}
      {tab === "wbs" && (
        <div className="card">
          <div className="card-title">
            <div>
              <div>WBS Phases &amp; Multi-Tier Staff Loading</div>
              <div className="card-subtitle">Switch between Method 1 (WBS Norms) and Method 2 (Direct Staff Loading × Rate Card)</div>
            </div>
            <div className="row">
              <button className={`chip ${pricingMethod === "wbs_norms" ? "active" : ""}`} onClick={() => setPricingMethod("wbs_norms")}>Method 1: WBS Norms</button>
              <button className={`chip ${pricingMethod === "staff_loading" ? "active" : ""}`} onClick={() => setPricingMethod("staff_loading")}>Method 2: Staff Loading</button>
              <button className="btn btn-sm" onClick={() => setWbsPhases((p) => [...p, { phase_code: `${p.length + 1}.0`, phase_name: "New Engineering Phase", role: "Project Engineer", hours: "24", norm_units: "3", norm_rate_hrs: "8" }])}>
                <IconPlus /> Add Phase
              </button>
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th style={{ width: 80 }}>WBS</th>
                  <th>Phase Deliverable</th>
                  <th style={{ width: 210 }}>Role / Rate Tier</th>
                  {pricingMethod === "wbs_norms" ? (
                    <>
                      <th style={{ width: 90 }}>Units</th>
                      <th style={{ width: 95 }}>Hrs/Unit</th>
                    </>
                  ) : (
                    <th style={{ width: 100 }}>Hours</th>
                  )}
                  <th style={{ width: 100 }}>Rate/Hr</th>
                  <th style={{ width: 120 }}>Phase Cost</th>
                  <th style={{ width: 42 }} />
                </tr>
              </thead>
              <tbody>
                {wbsPhases.map((p, idx) => {
                  const rowCalc = calc?.wbs_breakdown?.[idx];
                  return (
                    <tr key={idx}>
                      <td><input type="text" className="mono" value={p.phase_code} onChange={(e) => setWbsPhases((prev) => prev.map((x, i) => (i === idx ? { ...x, phase_code: e.target.value } : x)))} /></td>
                      <td><input type="text" value={p.phase_name} onChange={(e) => setWbsPhases((prev) => prev.map((x, i) => (i === idx ? { ...x, phase_name: e.target.value } : x)))} /></td>
                      <td>
                        <select value={p.role} onChange={(e) => setWbsPhases((prev) => prev.map((x, i) => (i === idx ? { ...x, role: e.target.value } : x)))}>
                          {roles.map((r) => <option key={r} value={r}>{r} (${rateCard[r] || "145"})</option>)}
                        </select>
                      </td>
                      {pricingMethod === "wbs_norms" ? (
                        <>
                          <td><input type="text" className="mono" value={p.norm_units} onChange={(e) => setWbsPhases((prev) => prev.map((x, i) => (i === idx ? { ...x, norm_units: e.target.value } : x)))} /></td>
                          <td><input type="text" className="mono" value={p.norm_rate_hrs} onChange={(e) => setWbsPhases((prev) => prev.map((x, i) => (i === idx ? { ...x, norm_rate_hrs: e.target.value } : x)))} /></td>
                        </>
                      ) : (
                        <td><input type="text" className="mono" value={p.hours} onChange={(e) => setWbsPhases((prev) => prev.map((x, i) => (i === idx ? { ...x, hours: e.target.value } : x)))} /></td>
                      )}
                      <td className="mono">${rowCalc?.rate || rateCard[p.role] || "145.00"}</td>
                      <td className="mono" style={{ fontWeight: 700 }}>${rowCalc?.cost || "0.00"}</td>
                      <td><button className="btn btn-ghost btn-sm" onClick={() => setWbsPhases((prev) => prev.filter((_, i) => i !== idx))}><IconTrash /></button></td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* TAB 3: Equipment Pricing & RFQ Gatherer */}
      {tab === "equipment" && (
        <div className="grid grid-launchpad">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <span>Vendor Equipment &amp; Pricing Schedule</span>
              <button className="btn btn-sm" onClick={() => setEquipmentItems((p) => [...p, { code: `EQ-${p.length + 1}`, description: "", qty: "1", unit_cost: "0.00", vendor: "TBD", vendor_status: "RFQ Pending", lead_days: 28, markup_pct: "10" }])}>
                <IconPlus /> Add Line
              </button>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr><th>Code</th><th>Item</th><th>Vendor / Status</th><th style={{ width: 70 }}>Qty</th><th style={{ width: 110 }}>Unit ($)</th><th style={{ width: 70 }}>Mkup%</th><th style={{ width: 110 }}>Total</th><th style={{ width: 40 }} /></tr>
                </thead>
                <tbody>
                  {equipmentItems.map((it, idx) => (
                    <tr key={idx}>
                      <td><input type="text" className="mono" value={it.code} onChange={(e) => setEquipmentItems((p) => p.map((x, i) => (i === idx ? { ...x, code: e.target.value } : x)))} /></td>
                      <td><input type="text" value={it.description} onChange={(e) => setEquipmentItems((p) => p.map((x, i) => (i === idx ? { ...x, description: e.target.value } : x)))} /></td>
                      <td>
                        <select value={it.vendor_status} onChange={(e) => setEquipmentItems((p) => p.map((x, i) => (i === idx ? { ...x, vendor_status: e.target.value } : x)))}>
                          <option value="RFQ Pending">RFQ Pending</option>
                          <option value="Budgetary">Budgetary</option>
                          <option value="Quoted">Quoted</option>
                          <option value="Approved">Approved</option>
                        </select>
                      </td>
                      <td><input type="text" className="mono" value={it.qty} onChange={(e) => setEquipmentItems((p) => p.map((x, i) => (i === idx ? { ...x, qty: e.target.value } : x)))} /></td>
                      <td><input type="text" className="mono" value={it.unit_cost} onChange={(e) => setEquipmentItems((p) => p.map((x, i) => (i === idx ? { ...x, unit_cost: e.target.value } : x)))} /></td>
                      <td><input type="text" className="mono" value={it.markup_pct} onChange={(e) => setEquipmentItems((p) => p.map((x, i) => (i === idx ? { ...x, markup_pct: e.target.value } : x)))} /></td>
                      <td className="mono" style={{ fontWeight: 700 }}>${calc?.equipment_breakdown?.[idx]?.line_total || "0.00"}</td>
                      <td><button className="btn btn-ghost btn-sm" onClick={() => setEquipmentItems((p) => p.filter((_, i) => i !== idx))}><IconTrash /></button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Import from Parts Catalog</span></div>
            <p style={{ fontSize: 12.5, color: "var(--text-muted)", marginTop: 0 }}>
              Pull standardized engineering hardware directly into your RFQ pricing schedule.
            </p>
            {catalog.map((part) => (
              <div key={part.code} className="svc-row">
                <div>
                  <div className="row" style={{ gap: 6 }}>
                    <span className="mono" style={{ fontWeight: 700 }}>{part.code}</span>
                    <span className="badge badge-info">{part.lead_days}d</span>
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{part.name} · {part.spec}</div>
                </div>
                <button className="btn btn-sm" onClick={() => importCatalogPart(part)}>+ Add</button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 4: Commercial Rollup */}
      {tab === "commercial" && (
        <div className="grid grid-est">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Commercial Parameters &amp; Margin Controls</span></div>
            <div className="grid grid-4" style={{ gap: 10 }}>
              <div className="field"><label>Currency</label><select value={currency} onChange={(e) => setCurrency(e.target.value)}><option value="USD">USD</option><option value="EUR">EUR</option><option value="AUD">AUD</option></select></div>
              <div className="field"><label>Freight &amp; Handling (%)</label><input type="text" value={freightPct} onChange={(e) => setFreightPct(e.target.value)} /></div>
              <div className="field"><label>Risk Contingency (%)</label><input type="text" value={contingencyPct} onChange={(e) => setContingencyPct(e.target.value)} /></div>
              <div className="field"><label>Target Gross Margin (%)</label><input type="text" value={targetMarginPct} onChange={(e) => setTargetMarginPct(e.target.value)} /></div>
            </div>
            <div className="field" style={{ maxWidth: 220 }}><label>Proposal Validity (Days)</label><input type="number" min={7} max={180} value={validityDays} onChange={(e) => setValidityDays(Number(e.target.value) || 30)} /></div>
          </div>

          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>Server-Verified Rollup</span><span className="badge badge-ok">Decimal Exact</span></div>
            {calc && (
              <div style={{ display: "flex", flexDirection: "column", gap: 8, fontSize: 13.5 }}>
                <div className="row between"><span>Engineering Labor ({calc.total_hours}h)</span><span className="mono">{currency} {calc.labor_total}</span></div>
                <div className="row between"><span>Equipment Subtotal</span><span className="mono">{currency} {calc.equipment_subtotal}</span></div>
                <div className="row between"><span>Freight &amp; Handling ({calc.freight_pct}%)</span><span className="mono">{currency} {calc.freight_amount}</span></div>
                <div className="row between"><span>Risk Contingency ({calc.contingency_pct}%)</span><span className="mono">{currency} {calc.contingency_amount}</span></div>
                <div className="row between" style={{ borderTop: "1px solid var(--border)", paddingTop: 8, fontWeight: 600 }}><span>Total Direct Cost Basis</span><span className="mono">{currency} {calc.direct_cost}</span></div>
                <div className="row between" style={{ color: "var(--success-fg)", fontWeight: 600 }}><span>Target Gross Profit ({calc.target_margin_pct}%)</span><span className="mono">{currency} {calc.gross_profit}</span></div>
                <div className="row between" style={{ borderTop: "2px solid var(--primary)", paddingTop: 10, fontSize: 19, fontWeight: 800 }}><span>Final Sell Price</span><span>{currency} {calc.sell_price}</span></div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 5: Auto-Generated Client Proposal Doc & PPTX */}
      {tab === "document" && (
        <div className="card">
          <div className="card-title">
            <span>Auto-Generated Client Proposal Package</span>
            <div className="row">
              <button className="btn btn-sm" onClick={() => window.print()}>Print / Save PDF</button>
              <button className="btn btn-primary btn-sm" onClick={() => void downloadFile("/tools/cost-estimator/api/export-pptx", `${proposalCode}-Rev${revision}.pptx`)}>Download 6-Slide PPTX Deck</button>
            </div>
          </div>
          <div style={{ background: "#ffffff", color: "#0f172a", borderRadius: 10, padding: 28, border: "1px solid #cbd5e1" }}>
            <div style={{ borderBottom: "3px solid #0b2342", paddingBottom: 14, marginBottom: 18 }}>
              <div style={{ fontSize: 11, fontWeight: 700, color: "#1d6fe8", letterSpacing: "0.08em" }}>{proposalCode} · REVISION {revision}</div>
              <h2 style={{ margin: "4px 0", fontSize: 24, color: "#0b2342" }}>{projectTitle}</h2>
              <div style={{ fontSize: 13.5, color: "#475569" }}>Prepared for <strong>{clientName}</strong> · {facility} · Valid {validityDays} days</div>
            </div>
            <h3 style={{ fontSize: 14, color: "#0b2342", marginBottom: 6 }}>1. Executive Summary &amp; Scope</h3>
            <p style={{ fontSize: 13.5, color: "#334155", marginTop: 0 }}>{scopeSummary}</p>
            <h3 style={{ fontSize: 14, color: "#0b2342", marginBottom: 6 }}>2. Commercial Summary</h3>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10, marginBottom: 16 }}>
              <div style={{ background: "#f1f5f9", padding: 10, borderRadius: 6 }}><div style={{ fontSize: 11, color: "#64748b" }}>Engineering</div><div style={{ fontWeight: 700 }}>{currency} {calc?.labor_total}</div></div>
              <div style={{ background: "#f1f5f9", padding: 10, borderRadius: 6 }}><div style={{ fontSize: 11, color: "#64748b" }}>Equipment</div><div style={{ fontWeight: 700 }}>{currency} {calc?.equipment_total}</div></div>
              <div style={{ background: "#f1f5f9", padding: 10, borderRadius: 6 }}><div style={{ fontSize: 11, color: "#64748b" }}>Contingency</div><div style={{ fontWeight: 700 }}>{currency} {calc?.contingency_amount}</div></div>
              <div style={{ background: "#0b2342", color: "#fff", padding: 10, borderRadius: 6 }}><div style={{ fontSize: 11, color: "#93c5fd" }}>Total Proposal</div><div style={{ fontWeight: 800 }}>{currency} {calc?.sell_price}</div></div>
            </div>
            <div className="grid grid-2" style={{ gap: 16, fontSize: 12.5 }}>
              <div><strong>3. Key Assumptions</strong><ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>{assumptionsText.split("\n").filter(Boolean).map((a, i) => <li key={i}>{a}</li>)}</ul></div>
              <div><strong>4. Exclusions</strong><ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>{exclusionsText.split("\n").filter(Boolean).map((x, i) => <li key={i}>{x}</li>)}</ul></div>
            </div>
          </div>
        </div>
      )}

      {/* TAB 6: Saved Proposals (PostgreSQL 16 FORCE RLS) */}
      {tab === "saved" && (
        <div className="card">
          <div className="card-title"><span>My Saved Proposals</span><span className="badge badge-ok">PostgreSQL FORCE RLS</span></div>
          {savedProposals.length === 0 ? (
            <p style={{ color: "var(--text-muted)", fontSize: 13 }}>No saved proposals yet. Click “Save Rev {revision}” in the header to persist this proposal privately.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Code</th><th>Project / Client</th><th>Status</th><th>Margin</th><th>Sell Price</th><th>Updated</th><th /></tr></thead>
                <tbody>
                  {savedProposals.map((sp) => (
                    <tr key={sp.proposal_id}>
                      <td className="mono" style={{ fontWeight: 700 }}>{sp.proposal_code} R{sp.revision}</td>
                      <td><div style={{ fontWeight: 600 }}>{sp.project_title}</div><div style={{ fontSize: 12, color: "var(--text-muted)" }}>{sp.client_name}</div></td>
                      <td><span className="badge badge-info">{sp.status}</span></td>
                      <td className="mono">{sp.target_margin_pct}%</td>
                      <td className="mono" style={{ fontWeight: 700 }}>${sp.sell_price}</td>
                      <td className="mono">{sp.updated_at.slice(0, 16).replace("T", " ")}Z</td>
                      <td>
                        <div className="row" style={{ gap: 6 }}>
                          <button className="btn btn-sm" onClick={() => loadProposal(sp)}>Open</button>
                          <button className="btn btn-sm" onClick={() => { loadProposal(sp); setRevision(sp.revision + 1); setTab("brief"); }}>Clone Rev {sp.revision + 1}</button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
