"use client";

import React, { useCallback, useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";

type TabKey = "gmp" | "gamp5" | "isa95" | "isa88" | "traceability" | "sources";

interface SourceItem {
  id: string;
  standard: string;
  title: string;
  source_type: "uploaded_pdf" | "web_standard";
  origin_label: string;
  scope: string;
}

interface IsoRow {
  iso_class: string;
  legacy_class: string;
  particles_05um_m3: number;
  particles_50um_m3: number;
  typical_use: string;
  surrounding_min: string;
  monitoring_notes: string;
}

interface BudResult {
  table_reference: string;
  release_table: string;
  default_bud_days: number;
  bud_basis: string;
  storage_temp: string;
  release_tests: string[];
  in_use_limit: string;
  reserve_sample_required: boolean;
  reserve_samples_per_6mo: number;
  reserve_hold_rule: string;
  bracketing_plan: { concentrations: number; levels_to_test: number; strategy: string };
  coa_in_lieu_rule: { api_full_test_interval: string; other_components_interval: string; requirement: string };
  warnings: string[];
}

interface SamplingResult {
  sampling_table: string;
  container_count: number;
  samples_to_pull: number;
  sampling_instruction: string;
  label_allowance: { required_qty: number; extra_allowance: number; total_to_issue: number; rule: string };
  reconciliation: { issued: number; used: number; damaged_destroyed: number; returned: number; accounted: number; variance: number; balanced: boolean; status: string };
}

interface DeviationResult {
  deviation_id: string;
  level: string;
  impact: string;
  notify: string[];
  response_sla: string;
  audit_equivalent: string;
  capa_required: boolean;
  gdp_reminder: string;
}

interface SopResult {
  header: { sop_number: string; revision: string; title: string; facility: string; iso_class: string; effective_date: string; author: string; approver: string };
  sop_sections: Array<{ section: string; content?: string; items?: string[] }>;
  data_record_form: { form_id: string; title: string; gdp_rule: string; fields: Array<{ label: string; value_type: string }> };
  master_formula_stages: Array<{ stage: string; daily_blocks: string[]; notes: string }>;
  markdown: string;
}

interface Gamp5Result {
  system_name: string;
  category: string;
  label: string;
  examples: string;
  validation_approach: string;
  csa_strategy: string;
  risk_level: string;
  testing_mode: string;
  note: string;
  lifecycle: Array<{ phase: string; deliverables: string }>;
  rtm: Array<{ urs_id: string; requirement: string; fs_cs_id: string; ds_id: string; iq_id: string; oq_id: string; pq_id: string; risk: string; csa_test_type: string; status: string }>;
}

interface Isa95Result {
  hierarchy: Array<{ level: string; node: string; function: string }>;
  b2m_payload: Record<string, unknown>;
  readiness_checklist: Array<{ id: string; domain: string; check: string; complete: boolean }>;
  readiness_pct: number;
  completed_checks: number;
  total_checks: number;
  certification_note: string;
}

interface PackmlStateMeta {
  state: string;
  kind: string;
  transitions: Record<string, string>;
}

interface Isa88Result {
  physical_model: Array<{ level: number; name: string; instance: string }>;
  procedural_model: Array<{ level: string; id: string; description: string }>;
  master_recipe: Record<string, unknown>;
  packml_states: PackmlStateMeta[];
}

interface SavedArtifact {
  artifact_id: string;
  standard_key: string;
  artifact_type: string;
  title: string;
  facility: string;
  summary: string;
  content_sha256: string;
  created_at: string;
}

interface IntakeRecord {
  intake_id: string;
  project_code: string;
  requirement_id: string;
  control_family: string;
  summary: string;
  status: string;
  submitted_by: string;
  receipt_sha256: string;
}

const API_BASE = "/tools/compliance-assist";

function triggerDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function ComplianceStudioView() {
  const [tab, setTab] = useState<TabKey>("gmp");
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [isoTable, setIsoTable] = useState<IsoRow[]>([]);
  const [statusLabels, setStatusLabels] = useState<Record<string, { status: string; meaning: string }>>({});
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  // --- Tab 1: GMP State ---
  const [budForm, setBudForm] = useState({
    sterile: true,
    batch_units_6mo: 500,
    form_type: "aqueous",
    water_activity: 0.9,
    preserved: false,
    terminally_sterilized: false,
    sterility_test_completed: false,
    storage_temp: "refrigerated",
    num_concentrations: 6,
    multi_dose: false,
    beta_lactam: false,
  });
  const [budRes, setBudRes] = useState<BudResult | null>(null);

  const [sampForm, setSampForm] = useState({
    material_type: "active",
    container_count: 30,
    label_required: 1000,
    labels_used: 995,
    labels_damaged: 12,
    labels_returned: 8,
  });
  const [sampRes, setSampRes] = useState<SamplingResult | null>(null);

  const [devForm, setDevForm] = useState({
    severity: "deviation",
    batch_id: "BATCH-2026-104",
    description: "Differential pressure dipped below ISO 7 setpoint for 12 minutes during setup.",
  });
  const [devRes, setDevRes] = useState<DeviationResult | null>(null);

  const [sopForm, setSopForm] = useState({
    sop_number: "SOP-GMP-042",
    revision: "01",
    title: "Aseptic Line Clearance & Batch Release",
    facility: "Plant-North · Suite B",
    department: "Compounding & QA",
    author: "Project Engineer",
    approver: "Head of QA",
    iso_class: "ISO 7",
  });
  const [sopRes, setSopRes] = useState<SopResult | null>(null);

  // --- Tab 2: GAMP 5 State ---
  const [gampForm, setGampForm] = useState({
    system_name: "Cooling-Loop-A PLC & SCADA",
    gxp_impact: "high",
    is_infrastructure: false,
    custom_code: true,
    configured: true,
    electronic_records: true,
    requirements: [
      "Verify unique user authentication and role-based access control",
      "Record tamper-evident audit trail for setpoint and alarm changes",
      "Trigger safe hold alarm if temperature exceeds validated band",
      "Bind electronic signature to QA batch release report",
    ].join("\n"),
  });
  const [gampRes, setGampRes] = useState<Gamp5Result | null>(null);

  // --- Tab 3: ISA-95 State ---
  const [isa95Form, setIsa95Form] = useState({
    enterprise: "ApexBio Corp",
    site: "Plant-North",
    area: "Sterile-Compounding",
    work_center: "Process-Cell-01",
    work_unit: "Reactor-Unit-A",
    product_code: "BIO-BUF-2026",
    order_qty: 500,
    uom: "units",
  });
  const [isa95Checked, setIsa95Checked] = useState<string[]>(["I95-01", "I95-02", "I95-03", "I95-05"]);
  const [isa95Res, setIsa95Res] = useState<Isa95Result | null>(null);

  // --- Tab 4: ISA-88 / PackML State ---
  const [isa88Form, setIsa88Form] = useState({
    process_cell: "PC-01-COMPOUNDING",
    unit: "UNIT-REACTOR-A",
    recipe_id: "MR-SALINE-001",
    product_name: "Sterile Buffer Solution",
    batch_size_l: 1000,
    target_temp_c: 22.0,
    mix_rpm: 180,
    mix_minutes: 45,
  });
  const [isa88Res, setIsa88Res] = useState<Isa88Result | null>(null);
  const [packmlState, setPackmlState] = useState("Stopped");
  const [packmlLog, setPackmlLog] = useState<string[]>(["Initialized in Stopped (wait)"]);

  // --- Tab 5: Traceability & Saved Artifacts ---
  const [records, setRecords] = useState<IntakeRecord[]>([]);
  const [artifacts, setArtifacts] = useState<SavedArtifact[]>([]);
  const [intakeForm, setIntakeForm] = useState({
    project_code: "SYN-GMP-VAL-01",
    requirement_id: "REQ-GAMP-01",
    control_family: "GAMP 5 / CSA",
    owner_team: "qa-compliance",
    summary: "",
  });

  const flash = (msg: string) => {
    setError("");
    setNotice(msg);
  };

  const loadCatalogAndRecords = useCallback(async () => {
    try {
      const [cat, mat, art] = await Promise.all([
        apiFetch<{ sources: SourceItem[]; iso_cleanrooms: IsoRow[]; status_labels: typeof statusLabels }>(`${API_BASE}/api/standards/catalog`),
        apiFetch<{ records: IntakeRecord[] }>(`${API_BASE}/api/matrix`),
        apiFetch<{ artifacts: SavedArtifact[] }>(`${API_BASE}/api/standards/artifacts`),
      ]);
      setSources(cat.sources || []);
      setIsoTable(cat.iso_cleanrooms || []);
      setStatusLabels(cat.status_labels || {});
      setRecords(mat.records || []);
      setArtifacts(art.artifacts || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load compliance catalog.");
    }
  }, []);

  const runBud = useCallback(async () => {
    try {
      const r = await apiFetch<BudResult>(`${API_BASE}/api/standards/gmp/bud`, {
        method: "POST",
        body: JSON.stringify(budForm),
      });
      setBudRes(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "BUD calculation failed.");
    }
  }, [budForm]);

  const runSampling = useCallback(async () => {
    try {
      const r = await apiFetch<SamplingResult>(`${API_BASE}/api/standards/gmp/sampling`, {
        method: "POST",
        body: JSON.stringify(sampForm),
      });
      setSampRes(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Sampling calculation failed.");
    }
  }, [sampForm]);

  const runDeviation = useCallback(async () => {
    try {
      const r = await apiFetch<DeviationResult>(`${API_BASE}/api/standards/gmp/deviation`, {
        method: "POST",
        body: JSON.stringify(devForm),
      });
      setDevRes(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Deviation classification failed.");
    }
  }, [devForm]);

  const runSop = useCallback(async () => {
    try {
      const r = await apiFetch<SopResult>(`${API_BASE}/api/standards/gmp/generate-sop`, {
        method: "POST",
        body: JSON.stringify(sopForm),
      });
      setSopRes(r);
      flash(`Generated WHO 7-section SOP ${r.header.sop_number} + companion Data Record Form + 5-part Master Formula.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "SOP generation failed.");
    }
  }, [sopForm]);

  const runGamp5 = useCallback(async () => {
    try {
      const r = await apiFetch<Gamp5Result>(`${API_BASE}/api/standards/gamp5/assess`, {
        method: "POST",
        body: JSON.stringify(gampForm),
      });
      setGampRes(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "GAMP 5 assessment failed.");
    }
  }, [gampForm]);

  const runIsa95 = useCallback(async (overrideChecked?: string[]) => {
    try {
      const r = await apiFetch<Isa95Result>(`${API_BASE}/api/standards/isa95/generate`, {
        method: "POST",
        body: JSON.stringify({ ...isa95Form, checked_ids: overrideChecked ?? isa95Checked }),
      });
      setIsa95Res(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "ISA-95 generation failed.");
    }
  }, [isa95Form, isa95Checked]);

  const runIsa88 = useCallback(async () => {
    try {
      const r = await apiFetch<Isa88Result>(`${API_BASE}/api/standards/isa88/generate`, {
        method: "POST",
        body: JSON.stringify(isa88Form),
      });
      setIsa88Res(r);
    } catch (e) {
      setError(e instanceof Error ? e.message : "ISA-88 generation failed.");
    }
  }, [isa88Form]);

  useEffect(() => {
    void loadCatalogAndRecords();
    void runBud();
    void runSampling();
    void runDeviation();
    void runGamp5();
    void runIsa95();
    void runIsa88();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function saveArtifact(standard_key: "gmp" | "gamp5" | "isa95" | "isa88", artifact_type: string, title: string, summary: string, payload_json: Record<string, unknown>) {
    try {
      await apiFetch(`${API_BASE}/api/standards/artifacts`, {
        method: "POST",
        body: JSON.stringify({ standard_key, artifact_type, title, facility: sopForm.facility, summary, payload_json }),
      });
      flash(`Saved "${title}" privately to PostgreSQL (FORCE RLS).`);
      const art = await apiFetch<{ artifacts: SavedArtifact[] }>(`${API_BASE}/api/standards/artifacts`);
      setArtifacts(art.artifacts || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Save failed.");
    }
  }

  async function submitIntake(e: React.FormEvent) {
    e.preventDefault();
    try {
      await apiFetch(`${API_BASE}/api/intake`, { method: "POST", body: JSON.stringify(intakeForm) });
      setIntakeForm((p) => ({ ...p, summary: "" }));
      flash("Compliance evidence recorded with SHA-256 receipt.");
      const mat = await apiFetch<{ records: IntakeRecord[] }>(`${API_BASE}/api/matrix`);
      setRecords(mat.records || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record intake.");
    }
  }

  async function stepPackml(cmd: string) {
    try {
      const r = await apiFetch<{ previous: string; command: string; current: string; kind: string }>(`${API_BASE}/api/standards/isa88/packml-step`, {
        method: "POST",
        body: JSON.stringify({ current_state: packmlState, command: cmd }),
      });
      setPackmlState(r.current);
      setPackmlLog((prev) => [`${r.previous} --[${r.command}]--> ${r.current} (${r.kind})`, ...prev].slice(0, 8));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Invalid transition.");
    }
  }

  async function downloadStandardsZip() {
    try {
      const resp = await fetch(`${API_BASE}/api/standards/export-pack`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify({
          gmp_bud: budForm,
          gmp_sampling: sampForm,
          gmp_sop: sopForm,
          gamp5: gampForm,
          isa95: { ...isa95Form, checked_ids: isa95Checked },
          isa88: isa88Form,
        }),
      });
      if (!resp.ok) throw new Error(`Export failed (${resp.status})`);
      triggerDownload(await resp.blob(), "EWP-Standards-Automation-Pack.zip");
      flash("Downloaded complete GMP / GAMP 5 / ISA-95 / ISA-88 automation pack (.zip).");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Pack download failed.");
    }
  }

  async function downloadGampCsv() {
    try {
      const resp = await fetch(`${API_BASE}/api/standards/gamp5/export-csv`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "same-origin",
        body: JSON.stringify(gampForm),
      });
      if (!resp.ok) throw new Error(`CSV export failed (${resp.status})`);
      triggerDownload(await resp.blob(), "GAMP5-VModel-RTM.csv");
      flash("Downloaded GAMP 5 V-Model Traceability Matrix (.csv).");
    } catch (e) {
      setError(e instanceof Error ? e.message : "CSV export failed.");
    }
  }

  const currentPackmlMeta = isa88Res?.packml_states.find((s) => s.state === packmlState);

  const tabs: Array<{ key: TabKey; label: string }> = [
    { key: "gmp", label: "1. GMP (503B + WHO)" },
    { key: "gamp5", label: "2. GAMP 5 & CSA" },
    { key: "isa95", label: "3. ISA-95 (ERP-MES)" },
    { key: "isa88", label: "4. ISA-88 / PackML" },
    { key: "traceability", label: `5. Traceability (${records.length + artifacts.length})` },
    { key: "sources", label: "6. Sources & Pack" },
  ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Compliance &amp; Standards Automation Studio</h1>
          <p>Automated calculators, SOP &amp; recipe generators, V-Model traceability, and PackML simulation grounded in your uploaded PDFs and public standards.</p>
        </div>
        <div className="row" style={{ gap: 8 }}>
          <button className="btn btn-primary" onClick={() => void downloadStandardsZip()}>Download Full Pack (.zip)</button>
        </div>
      </div>

      {/* Top KPI Summary */}
      <div className="grid grid-4" style={{ marginBottom: 16 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <span className="kpi-label">GMP Default BUD</span>
          <div className="kpi-value">{budRes ? `${budRes.default_bud_days} days` : "—"}</div>
          <span className="kpi-sub">{budRes ? budRes.table_reference.split("(")[0].trim() : "FDA 503B Rev 2"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#1d6fe8" }}>
          <span className="kpi-label">GAMP 5 Classification</span>
          <div className="kpi-value">{gampRes ? gampRes.category.replace("Category ", "Cat ") : "—"}</div>
          <span className="kpi-sub">{gampRes ? `${gampRes.risk_level} Risk · ${gampRes.rtm.length} RTM rows` : "ISPE 2nd Ed."}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <span className="kpi-label">ISA-95 Readiness</span>
          <div className="kpi-value">{isa95Res ? `${isa95Res.readiness_pct}%` : "—"}</div>
          <span className="kpi-sub">{isa95Res ? `${isa95Res.completed_checks}/${isa95Res.total_checks} checks complete` : "ERP ↔ MES"}</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#0ea5e9" }}>
          <span className="kpi-label">PackML Live State</span>
          <div className="kpi-value" style={{ fontSize: 20 }}>{packmlState}</div>
          <span className="kpi-sub">{currentPackmlMeta ? `${currentPackmlMeta.kind.toUpperCase()} state (17 total)` : "ISA-TR88.00.02"}</span>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      {/* Studio Tabs */}
      <div className="row" style={{ gap: 6, marginBottom: 16 }}>
        {tabs.map((t) => (
          <button key={t.key} className={`chip ${tab === t.key ? "active" : ""}`} onClick={() => setTab(t.key)}>
            {t.label}
          </button>
        ))}
      </div>

      {/* ==================== TAB 1: GMP ==================== */}
      {tab === "gmp" && (
        <div>
          <div className="grid grid-2" style={{ marginBottom: 16 }}>
            {/* BUD & Release Test Calculator */}
            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title">
                <span>Default BUD &amp; Release Tests (FDA 503B Rev 2)</span>
                <span className="badge badge-info">Uploaded PDF</span>
              </div>
              <div className="grid grid-2" style={{ gap: 10 }}>
                <div className="field">
                  <label>Product Type</label>
                  <select value={budForm.sterile ? "sterile" : "nonsterile"} onChange={(e) => setBudForm((p) => ({ ...p, sterile: e.target.value === "sterile" }))}>
                    <option value="sterile">Sterile (Table B / D)</option>
                    <option value="nonsterile">Non-Sterile (Table A / C)</option>
                  </select>
                </div>
                <div className="field">
                  <label>Storage Temperature</label>
                  <select value={budForm.storage_temp} onChange={(e) => setBudForm((p) => ({ ...p, storage_temp: e.target.value }))}>
                    <option value="rt">Room Temp (20–25°C)</option>
                    <option value="refrigerated">Refrigerated (2–8°C)</option>
                    <option value="frozen">Frozen (-20°C)</option>
                  </select>
                </div>
                <div className="field">
                  <label>6-Month Batch Volume (Units)</label>
                  <input type="number" min={1} value={budForm.batch_units_6mo} onChange={(e) => setBudForm((p) => ({ ...p, batch_units_6mo: Number(e.target.value) || 0 }))} />
                </div>
                <div className="field">
                  <label># Concentrations (Bracketing)</label>
                  <input type="number" min={1} value={budForm.num_concentrations} onChange={(e) => setBudForm((p) => ({ ...p, num_concentrations: Number(e.target.value) || 1 }))} />
                </div>
                {!budForm.sterile && (
                  <>
                    <div className="field">
                      <label>Dosage Form</label>
                      <select value={budForm.form_type} onChange={(e) => setBudForm((p) => ({ ...p, form_type: e.target.value }))}>
                        <option value="aqueous">Aqueous Liquid</option>
                        <option value="non_aqueous">Non-Aqueous Liquid</option>
                        <option value="solid">Solid Oral</option>
                      </select>
                    </div>
                    <div className="field">
                      <label>Water Activity (aw)</label>
                      <input type="number" step="0.05" min={0} max={1} value={budForm.water_activity} onChange={(e) => setBudForm((p) => ({ ...p, water_activity: Number(e.target.value) || 0 }))} />
                    </div>
                  </>
                )}
              </div>
              <div className="row" style={{ gap: 14, marginBottom: 12, fontSize: 12.5 }}>
                <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={budForm.preserved} onChange={(e) => setBudForm((p) => ({ ...p, preserved: e.target.checked }))} /> Preserved</label>
                {budForm.sterile && (
                  <>
                    <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={budForm.terminally_sterilized} onChange={(e) => setBudForm((p) => ({ ...p, terminally_sterilized: e.target.checked }))} /> Term. Sterilized</label>
                    <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={budForm.sterility_test_completed} onChange={(e) => setBudForm((p) => ({ ...p, sterility_test_completed: e.target.checked }))} /> Sterility Test Done</label>
                    <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={budForm.multi_dose} onChange={(e) => setBudForm((p) => ({ ...p, multi_dose: e.target.checked }))} /> Multi-Dose</label>
                  </>
                )}
                <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={budForm.beta_lactam} onChange={(e) => setBudForm((p) => ({ ...p, beta_lactam: e.target.checked }))} /> Beta-Lactam</label>
              </div>
              <button className="btn btn-primary btn-sm" onClick={() => void runBud()}>Calculate BUD &amp; Release Rules</button>

              {budRes && (
                <div style={{ marginTop: 14, padding: 12, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                  <div className="row between" style={{ marginBottom: 6 }}>
                    <strong style={{ fontSize: 15 }}>Default BUD: {budRes.default_bud_days} Days</strong>
                    <span className="badge badge-ok">{budRes.bracketing_plan.strategy}</span>
                  </div>
                  <div style={{ fontSize: 12.5, color: "var(--text-secondary)", marginBottom: 6 }}>{budRes.bud_basis} · {budRes.table_reference}</div>
                  <div style={{ fontSize: 12, marginBottom: 6 }}><strong>In-Use:</strong> {budRes.in_use_limit}</div>
                  <div style={{ fontSize: 12, marginBottom: 6 }}><strong>Reserve Samples:</strong> {budRes.reserve_sample_required ? `Required (${budRes.reserve_samples_per_6mo} samples/6mo, hold 30d post-expiry)` : budRes.reserve_hold_rule}</div>
                  <div style={{ fontSize: 12, fontWeight: 600, marginTop: 6 }}>Required Release Tests ({budRes.release_table}):</div>
                  <ul style={{ margin: "4px 0 6px 18px", fontSize: 12, color: "var(--text-secondary)" }}>
                    {budRes.release_tests.map((rt) => <li key={rt}>{rt}</li>)}
                  </ul>
                  {budRes.warnings.map((w) => <div key={w} className="alert alert-error" style={{ marginTop: 8, marginBottom: 0, fontSize: 12 }}>{w}</div>)}
                </div>
              )}
            </div>

            {/* WHO Sampling + Label Allowance + Reconciliation */}
            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title">
                <span>WHO Annex 1 Sampling &amp; Label Reconciliation</span>
                <span className="badge badge-info">Uploaded PDF</span>
              </div>
              <div className="grid grid-2" style={{ gap: 10 }}>
                <div className="field">
                  <label>Material Type</label>
                  <select value={sampForm.material_type} onChange={(e) => setSampForm((p) => ({ ...p, material_type: e.target.value }))}>
                    <option value="active">Active Ingredient (API)</option>
                    <option value="inactive">Inactive / Primary Packaging</option>
                  </select>
                </div>
                <div className="field">
                  <label>Received Containers</label>
                  <input type="number" min={1} value={sampForm.container_count} onChange={(e) => setSampForm((p) => ({ ...p, container_count: Number(e.target.value) || 1 }))} />
                </div>
                <div className="field">
                  <label>Batch Labels Required</label>
                  <input type="number" min={0} value={sampForm.label_required} onChange={(e) => setSampForm((p) => ({ ...p, label_required: Number(e.target.value) || 0 }))} />
                </div>
                <div className="field">
                  <label>Labels Used (Actual)</label>
                  <input type="number" min={0} value={sampForm.labels_used} onChange={(e) => setSampForm((p) => ({ ...p, labels_used: Number(e.target.value) || 0 }))} />
                </div>
                <div className="field">
                  <label>Labels Damaged / Destroyed</label>
                  <input type="number" min={0} value={sampForm.labels_damaged} onChange={(e) => setSampForm((p) => ({ ...p, labels_damaged: Number(e.target.value) || 0 }))} />
                </div>
                <div className="field">
                  <label>Unused Labels Returned</label>
                  <input type="number" min={0} value={sampForm.labels_returned} onChange={(e) => setSampForm((p) => ({ ...p, labels_returned: Number(e.target.value) || 0 }))} />
                </div>
              </div>
              <button className="btn btn-primary btn-sm" onClick={() => void runSampling()}>Run Sampling &amp; Balance Check</button>

              {sampRes && (
                <div style={{ marginTop: 14, padding: 12, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                  <div className="row between" style={{ marginBottom: 6 }}>
                    <strong>Pull {sampRes.samples_to_pull} Sample Container(s)</strong>
                    <span className={`badge ${sampRes.reconciliation.balanced ? "badge-ok" : "badge-deny"}`}>{sampRes.reconciliation.status}</span>
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-secondary)", marginBottom: 8 }}>{sampRes.sampling_table}</div>
                  <div className="grid grid-3" style={{ gap: 8, fontSize: 12 }}>
                    <div><strong>Extra Allowance:</strong> +{sampRes.label_allowance.extra_allowance}</div>
                    <div><strong>Total Issue:</strong> {sampRes.label_allowance.total_to_issue}</div>
                    <div><strong>Variance:</strong> {sampRes.reconciliation.variance}</div>
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 6 }}>Rule: {sampRes.label_allowance.rule}</div>
                </div>
              )}

              {/* Status Label Legend */}
              <div className="grid grid-3" style={{ gap: 8, marginTop: 12 }}>
                {Object.entries(statusLabels).map(([color, meta]) => (
                  <div key={color} style={{ padding: 8, borderRadius: 6, border: "1px solid var(--border)", fontSize: 11.5 }}>
                    <span className={`badge ${color === "green" ? "badge-ok" : color === "yellow" ? "badge-warn" : "badge-deny"}`}>{meta.status}</span>
                    <div style={{ marginTop: 4, color: "var(--text-muted)" }}>{meta.meaning}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* ISO Cleanroom Table 1 + Deviation Classifier */}
          <div className="grid grid-2" style={{ marginBottom: 16 }}>
            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title"><span>ISO 14644-1:2015 Cleanroom Limits (Table 1)</span><span className="badge badge-info">FDA 503B</span></div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Class</th><th>≥0.5 µm / m³</th><th>≥5.0 µm / m³</th><th>Surrounding</th></tr></thead>
                  <tbody>
                    {isoTable.map((row) => (
                      <tr key={row.iso_class}>
                        <td><strong>{row.iso_class}</strong><div style={{ fontSize: 11, color: "var(--text-muted)" }}>{row.legacy_class}</div></td>
                        <td className="mono">{row.particles_05um_m3.toLocaleString()}</td>
                        <td className="mono">{row.particles_50um_m3.toLocaleString()}</td>
                        <td style={{ fontSize: 12 }}>{row.surrounding_min}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title"><span>WHO Deviation Severity &amp; Escalation</span><span className="badge badge-info">WHO/VSQ/97.01</span></div>
              <div className="grid grid-2" style={{ gap: 10 }}>
                <div className="field">
                  <label>Severity</label>
                  <select value={devForm.severity} onChange={(e) => setDevForm((p) => ({ ...p, severity: e.target.value }))}>
                    <option value="incident">Incident (Minor)</option>
                    <option value="deviation">Deviation (Major)</option>
                    <option value="critical">Critical Deviation</option>
                  </select>
                </div>
                <div className="field">
                  <label>Batch ID</label>
                  <input type="text" value={devForm.batch_id} onChange={(e) => setDevForm((p) => ({ ...p, batch_id: e.target.value }))} />
                </div>
              </div>
              <div className="field"><label>Event Summary</label><input type="text" value={devForm.description} onChange={(e) => setDevForm((p) => ({ ...p, description: e.target.value }))} /></div>
              <button className="btn btn-primary btn-sm" onClick={() => void runDeviation()}>Classify &amp; Build Notification Plan</button>
              {devRes && (
                <div style={{ marginTop: 12, padding: 12, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", fontSize: 12 }}>
                  <div className="row between" style={{ marginBottom: 4 }}>
                    <strong className="mono">{devRes.deviation_id} — {devRes.level}</strong>
                    <span className={`badge ${devRes.capa_required ? "badge-warn" : "badge-ok"}`}>{devRes.capa_required ? "CAPA Required" : "Log Only"}</span>
                  </div>
                  <div style={{ marginBottom: 4 }}><strong>Notify:</strong> {devRes.notify.join(" → ")}</div>
                  <div style={{ marginBottom: 4 }}><strong>SLA:</strong> {devRes.response_sla}</div>
                  <div style={{ color: "var(--text-muted)" }}><strong>GDP:</strong> {devRes.gdp_reminder}</div>
                </div>
              )}
            </div>
          </div>

          {/* WHO 7-Section SOP + Master Formula Generator */}
          <div className="card">
            <div className="card-title">
              <span>Auto-Generate WHO 7-Section SOP, Data Record Form &amp; 5-Part Master Formula</span>
              <div className="row" style={{ gap: 8 }}>
                <button className="btn btn-primary btn-sm" onClick={() => void runSop()}>Generate SOP Pack</button>
                {sopRes && (
                  <>
                    <button className="btn btn-sm" onClick={() => triggerDownload(new Blob([sopRes.markdown], { type: "text/markdown" }), `${sopRes.header.sop_number}.md`)}>Download .md</button>
                    <button className="btn btn-sm" onClick={() => void saveArtifact("gmp", "who_sop", `${sopRes.header.sop_number} — ${sopRes.header.title}`, `WHO 7-section SOP (${sopRes.header.iso_class})`, sopRes as unknown as Record<string, unknown>)}>Save to DB</button>
                  </>
                )}
              </div>
            </div>
            <div className="grid grid-4" style={{ gap: 10, marginBottom: 12 }}>
              <div className="field"><label>SOP Number</label><input type="text" value={sopForm.sop_number} onChange={(e) => setSopForm((p) => ({ ...p, sop_number: e.target.value }))} /></div>
              <div className="field"><label>Revision</label><input type="text" value={sopForm.revision} onChange={(e) => setSopForm((p) => ({ ...p, revision: e.target.value }))} /></div>
              <div className="field"><label>Facility</label><input type="text" value={sopForm.facility} onChange={(e) => setSopForm((p) => ({ ...p, facility: e.target.value }))} /></div>
              <div className="field">
                <label>ISO Cleanroom</label>
                <select value={sopForm.iso_class} onChange={(e) => setSopForm((p) => ({ ...p, iso_class: e.target.value }))}>
                  <option value="ISO 5">ISO 5</option>
                  <option value="ISO 6">ISO 6</option>
                  <option value="ISO 7">ISO 7</option>
                  <option value="ISO 8">ISO 8</option>
                </select>
              </div>
            </div>
            <div className="field"><label>SOP Title</label><input type="text" value={sopForm.title} onChange={(e) => setSopForm((p) => ({ ...p, title: e.target.value }))} /></div>

            {sopRes && (
              <div className="grid grid-2" style={{ gap: 14, marginTop: 12 }}>
                <div style={{ padding: 14, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                  <div style={{ fontWeight: 700, marginBottom: 8 }}>{sopRes.header.sop_number} (Rev {sopRes.header.revision}) — {sopRes.header.title}</div>
                  {sopRes.sop_sections.map((s) => (
                    <div key={s.section} style={{ marginBottom: 8, fontSize: 12 }}>
                      <strong>{s.section}</strong>
                      {s.content && <div style={{ color: "var(--text-secondary)" }}>{s.content}</div>}
                      {s.items && (
                        <ul style={{ margin: "2px 0 0 18px", color: "var(--text-secondary)" }}>
                          {s.items.map((it) => <li key={it}>{it}</li>)}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
                <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  <div style={{ padding: 14, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", fontSize: 12 }}>
                    <div style={{ fontWeight: 700, marginBottom: 6 }}>Companion Form: {sopRes.data_record_form.form_id}</div>
                    <div className="badge badge-warn" style={{ marginBottom: 8 }}>{sopRes.data_record_form.gdp_rule}</div>
                    <ul style={{ margin: "4px 0 0 18px", color: "var(--text-secondary)" }}>
                      {sopRes.data_record_form.fields.map((f) => <li key={f.label}>{f.label} <span className="mono">({f.value_type})</span></li>)}
                    </ul>
                  </div>
                  <div style={{ padding: 14, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", fontSize: 12 }}>
                    <div style={{ fontWeight: 700, marginBottom: 6 }}>5-Part WHO Master Formula Skeleton</div>
                    {sopRes.master_formula_stages.map((st) => (
                      <div key={st.stage} style={{ marginBottom: 6 }}>
                        <strong>{st.stage}</strong>
                        <div style={{ color: "var(--text-secondary)" }}>{st.notes}</div>
                        <div className="mono" style={{ fontSize: 11, color: "var(--text-muted)" }}>Daily blocks: {st.daily_blocks.join(" · ")}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ==================== TAB 2: GAMP 5 ==================== */}
      {tab === "gamp5" && (
        <div>
          <div className="grid grid-est" style={{ marginBottom: 16 }}>
            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title"><span>GAMP 5 (2nd Ed.) &amp; CSA Classifier</span><span className="badge">Public Web Standard</span></div>
              <div className="grid grid-2" style={{ gap: 10 }}>
                <div className="field"><label>System / Application Name</label><input type="text" value={gampForm.system_name} onChange={(e) => setGampForm((p) => ({ ...p, system_name: e.target.value }))} /></div>
                <div className="field">
                  <label>GxP Impact Level</label>
                  <select value={gampForm.gxp_impact} onChange={(e) => setGampForm((p) => ({ ...p, gxp_impact: e.target.value }))}>
                    <option value="none">None (Non-GxP)</option>
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High (Patient Safety / Batch Release)</option>
                  </select>
                </div>
              </div>
              <div className="row" style={{ gap: 16, marginBottom: 12, fontSize: 12.5 }}>
                <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={gampForm.is_infrastructure} onChange={(e) => setGampForm((p) => ({ ...p, is_infrastructure: e.target.checked }))} /> Infrastructure (Cat 1)</label>
                <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={gampForm.configured} onChange={(e) => setGampForm((p) => ({ ...p, configured: e.target.checked }))} /> Configured (Cat 4)</label>
                <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={gampForm.custom_code} onChange={(e) => setGampForm((p) => ({ ...p, custom_code: e.target.checked }))} /> Custom Code (Cat 5)</label>
                <label className="row" style={{ gap: 5, cursor: "pointer" }}><input type="checkbox" checked={gampForm.electronic_records} onChange={(e) => setGampForm((p) => ({ ...p, electronic_records: e.target.checked }))} /> 21 CFR Part 11 E-Records</label>
              </div>
              <div className="field">
                <label>User Requirements (one per line — auto-mapped to V-Model RTM)</label>
                <textarea rows={4} value={gampForm.requirements} onChange={(e) => setGampForm((p) => ({ ...p, requirements: e.target.value }))} />
              </div>
              <div className="row" style={{ gap: 8 }}>
                <button className="btn btn-primary btn-sm" onClick={() => void runGamp5()}>Generate Assessment &amp; RTM</button>
                <button className="btn btn-sm" onClick={() => void downloadGampCsv()}>Download RTM (.csv)</button>
                {gampRes && (
                  <button className="btn btn-sm" onClick={() => void saveArtifact("gamp5", "gamp5_vmodel", `${gampRes.system_name} (${gampRes.category})`, `${gampRes.risk_level} risk · ${gampRes.rtm.length} RTM rows`, gampRes as unknown as Record<string, unknown>)}>Save to DB</button>
                )}
              </div>
            </div>

            {gampRes && (
              <div className="card" style={{ marginBottom: 0 }}>
                <div className="card-title"><span>{gampRes.category}: {gampRes.label}</span><span className={`badge ${gampRes.risk_level === "High" ? "badge-deny" : gampRes.risk_level === "Medium" ? "badge-warn" : "badge-ok"}`}>{gampRes.risk_level} Risk</span></div>
                <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 0 }}><strong>Examples:</strong> {gampRes.examples}</p>
                <p style={{ fontSize: 12.5 }}><strong>Validation Approach:</strong> {gampRes.validation_approach}</p>
                <p style={{ fontSize: 12.5 }}><strong>CSA Strategy:</strong> {gampRes.testing_mode}</p>
                <div className="alert alert-info" style={{ fontSize: 12 }}>{gampRes.note}</div>
                <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 6 }}>Lifecycle Deliverables</div>
                {gampRes.lifecycle.map((l) => (
                  <div key={l.phase} style={{ fontSize: 12, marginBottom: 5 }}><strong>{l.phase}:</strong> <span style={{ color: "var(--text-secondary)" }}>{l.deliverables}</span></div>
                ))}
              </div>
            )}
          </div>

          {gampRes && (
            <div className="card">
              <div className="card-title"><span>Auto-Generated V-Model Traceability Matrix</span><span className="badge badge-info">{gampRes.rtm.length} Requirements</span></div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>URS</th><th>Requirement</th><th>FS/CS</th><th>DS</th><th>IQ / OQ / PQ</th><th>Risk</th><th>CSA Testing</th></tr></thead>
                  <tbody>
                    {gampRes.rtm.map((r) => (
                      <tr key={r.urs_id}>
                        <td className="mono" style={{ fontWeight: 700 }}>{r.urs_id}</td>
                        <td style={{ fontSize: 12.5 }}>{r.requirement}</td>
                        <td className="mono">{r.fs_cs_id}</td>
                        <td className="mono">{r.ds_id}</td>
                        <td className="mono">{r.iq_id} / {r.oq_id} / {r.pq_id}</td>
                        <td><span className={`badge ${r.risk === "High" ? "badge-deny" : r.risk === "Medium" ? "badge-warn" : "badge-ok"}`}>{r.risk}</span></td>
                        <td><span className="badge badge-info">{r.csa_test_type}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ==================== TAB 3: ISA-95 ==================== */}
      {tab === "isa95" && (
        <div className="grid grid-2">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>ISA-95 Hierarchy &amp; B2M Builder</span><span className="badge badge-info">Uploaded PDF (AG5)</span></div>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field"><label>Enterprise (L4)</label><input type="text" value={isa95Form.enterprise} onChange={(e) => setIsa95Form((p) => ({ ...p, enterprise: e.target.value }))} /></div>
              <div className="field"><label>Site (L3)</label><input type="text" value={isa95Form.site} onChange={(e) => setIsa95Form((p) => ({ ...p, site: e.target.value }))} /></div>
              <div className="field"><label>Area (L3)</label><input type="text" value={isa95Form.area} onChange={(e) => setIsa95Form((p) => ({ ...p, area: e.target.value }))} /></div>
              <div className="field"><label>Work Center (L2)</label><input type="text" value={isa95Form.work_center} onChange={(e) => setIsa95Form((p) => ({ ...p, work_center: e.target.value }))} /></div>
              <div className="field"><label>Work Unit (L1)</label><input type="text" value={isa95Form.work_unit} onChange={(e) => setIsa95Form((p) => ({ ...p, work_unit: e.target.value }))} /></div>
              <div className="field"><label>Product Code</label><input type="text" value={isa95Form.product_code} onChange={(e) => setIsa95Form((p) => ({ ...p, product_code: e.target.value }))} /></div>
              <div className="field"><label>Order Quantity</label><input type="number" min={1} value={isa95Form.order_qty} onChange={(e) => setIsa95Form((p) => ({ ...p, order_qty: Number(e.target.value) || 1 }))} /></div>
              <div className="field"><label>UoM</label><input type="text" value={isa95Form.uom} onChange={(e) => setIsa95Form((p) => ({ ...p, uom: e.target.value }))} /></div>
            </div>
            <div className="row" style={{ gap: 8, marginBottom: 14 }}>
              <button className="btn btn-primary btn-sm" onClick={() => void runIsa95()}>Generate B2M Payload</button>
              {isa95Res && (
                <>
                  <button className="btn btn-sm" onClick={() => triggerDownload(new Blob([JSON.stringify(isa95Res.b2m_payload, null, 2)], { type: "application/json" }), `ISA95-B2M-${isa95Form.product_code}.json`)}>Download JSON</button>
                  <button className="btn btn-sm" onClick={() => void saveArtifact("isa95", "isa95_b2m", `ISA-95 B2M — ${isa95Form.product_code}`, `Readiness ${isa95Res.readiness_pct}%`, isa95Res as unknown as Record<string, unknown>)}>Save to DB</button>
                </>
              )}
            </div>
            {isa95Res && (
              <>
                <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 8 }}>Readiness &amp; Skills Matrix ({isa95Res.readiness_pct}%)</div>
                <div className="bar-track" style={{ marginBottom: 10 }}><div className={`bar-fill ${isa95Res.readiness_pct >= 80 ? "bar-ok" : "bar-warn"}`} style={{ width: `${isa95Res.readiness_pct}%` }} /></div>
                {isa95Res.readiness_checklist.map((c) => (
                  <label key={c.id} className="row" style={{ gap: 8, marginBottom: 6, fontSize: 12.5, cursor: "pointer", alignItems: "flex-start" }}>
                    <input
                      type="checkbox"
                      checked={isa95Checked.includes(c.id)}
                      onChange={(e) => {
                        const next = e.target.checked ? [...isa95Checked, c.id] : isa95Checked.filter((x) => x !== c.id);
                        setIsa95Checked(next);
                        void runIsa95(next);
                      }}
                    />
                    <span><strong>{c.domain}:</strong> {c.check}</span>
                  </label>
                ))}
                <div style={{ fontSize: 11.5, color: "var(--text-muted)", marginTop: 8 }}>{isa95Res.certification_note}</div>
              </>
            )}
          </div>

          {isa95Res && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div className="card" style={{ marginBottom: 0 }}>
                <div className="card-title"><span>Purdue / ISA-95 Functional Hierarchy</span></div>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Level</th><th>Instance</th><th>Responsibility</th></tr></thead>
                    <tbody>
                      {isa95Res.hierarchy.map((h) => (
                        <tr key={h.level}>
                          <td style={{ fontWeight: 600, whiteSpace: "nowrap" }}>{h.level}</td>
                          <td className="mono">{h.node}</td>
                          <td style={{ fontSize: 12 }}>{h.function}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
              <div className="card" style={{ marginBottom: 0 }}>
                <div className="card-title"><span>Generated B2M Exchange JSON (L4 ERP → L3 MES)</span></div>
                <pre className="mono" style={{ margin: 0, padding: 12, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", overflowX: "auto", fontSize: 11.5 }}>
                  {JSON.stringify(isa95Res.b2m_payload, null, 2)}
                </pre>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ==================== TAB 4: ISA-88 / PACKML ==================== */}
      {tab === "isa88" && (
        <div className="grid grid-2">
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>ISA-88 Batch Recipe Generator</span><span className="badge">Public Web Standard</span></div>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field"><label>Process Cell</label><input type="text" value={isa88Form.process_cell} onChange={(e) => setIsa88Form((p) => ({ ...p, process_cell: e.target.value }))} /></div>
              <div className="field"><label>Unit (Mandatory Boundary)</label><input type="text" value={isa88Form.unit} onChange={(e) => setIsa88Form((p) => ({ ...p, unit: e.target.value }))} /></div>
              <div className="field"><label>Recipe ID</label><input type="text" value={isa88Form.recipe_id} onChange={(e) => setIsa88Form((p) => ({ ...p, recipe_id: e.target.value }))} /></div>
              <div className="field"><label>Product Name</label><input type="text" value={isa88Form.product_name} onChange={(e) => setIsa88Form((p) => ({ ...p, product_name: e.target.value }))} /></div>
              <div className="field"><label>Batch Size (L)</label><input type="number" min={1} value={isa88Form.batch_size_l} onChange={(e) => setIsa88Form((p) => ({ ...p, batch_size_l: Number(e.target.value) || 100 }))} /></div>
              <div className="field"><label>Target Temp (°C)</label><input type="number" step="0.5" value={isa88Form.target_temp_c} onChange={(e) => setIsa88Form((p) => ({ ...p, target_temp_c: Number(e.target.value) || 20 }))} /></div>
              <div className="field"><label>Agitator Speed (RPM)</label><input type="number" min={1} value={isa88Form.mix_rpm} onChange={(e) => setIsa88Form((p) => ({ ...p, mix_rpm: Number(e.target.value) || 100 }))} /></div>
              <div className="field"><label>Mix Duration (min)</label><input type="number" min={1} value={isa88Form.mix_minutes} onChange={(e) => setIsa88Form((p) => ({ ...p, mix_minutes: Number(e.target.value) || 30 }))} /></div>
            </div>
            <div className="row" style={{ gap: 8, marginBottom: 14 }}>
              <button className="btn btn-primary btn-sm" onClick={() => void runIsa88()}>Generate Master Recipe</button>
              {isa88Res && (
                <>
                  <button className="btn btn-sm" onClick={() => triggerDownload(new Blob([JSON.stringify(isa88Res.master_recipe, null, 2)], { type: "application/json" }), `${isa88Form.recipe_id}.json`)}>Download Recipe JSON</button>
                  <button className="btn btn-sm" onClick={() => void saveArtifact("isa88", "isa88_recipe", `${isa88Form.recipe_id} — ${isa88Form.product_name}`, `${isa88Form.batch_size_l} L on ${isa88Form.unit}`, isa88Res as unknown as Record<string, unknown>)}>Save to DB</button>
                </>
              )}
            </div>
            {isa88Res && (
              <>
                <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 6 }}>Generated Master Recipe JSON (5 Mandatory Elements)</div>
                <pre className="mono" style={{ margin: 0, padding: 12, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", overflowX: "auto", maxHeight: 340, fontSize: 11.5 }}>
                  {JSON.stringify(isa88Res.master_recipe, null, 2)}
                </pre>
              </>
            )}
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
            {/* Live PackML 17-State Simulator */}
            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title"><span>Live PackML 17-State Simulator</span><span className="badge badge-ok">{packmlState}</span></div>
              <p style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 0 }}>
                Click any valid command below to step the ISA-TR88.00.02 state machine (<code>sc</code> = state complete).
              </p>
              <div className="row" style={{ gap: 8, marginBottom: 14 }}>
                {currentPackmlMeta ? (
                  Object.entries(currentPackmlMeta.transitions).map(([cmd, target]) => (
                    <button key={cmd} className={`btn btn-sm ${cmd === "abort" ? "btn-danger" : cmd === "start" || cmd === "sc" ? "btn-primary" : ""}`} onClick={() => void stepPackml(cmd)}>
                      {cmd.toUpperCase()} → {target}
                    </button>
                  ))
                ) : null}
              </div>
              <div style={{ fontSize: 12, fontWeight: 700, marginBottom: 6 }}>Transition Log</div>
              <div style={{ padding: 10, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)", fontSize: 11.5 }} className="mono">
                {packmlLog.map((line, i) => <div key={`${i}-${line}`}>{line}</div>)}
              </div>
            </div>

            {isa88Res && (
              <div className="card" style={{ marginBottom: 0 }}>
                <div className="card-title"><span>7-Level Physical &amp; 4-Level Procedural Model</span></div>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Level</th><th>Model Node</th><th>Instance</th></tr></thead>
                    <tbody>
                      {isa88Res.physical_model.map((p) => (
                        <tr key={p.level}>
                          <td className="mono">L{p.level}</td>
                          <td style={{ fontWeight: 600 }}>{p.name}</td>
                          <td className="mono">{p.instance}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ==================== TAB 5: TRACEABILITY & SAVED ==================== */}
      {tab === "traceability" && (
        <div>
          <div className="grid grid-est" style={{ marginBottom: 16 }}>
            <div className="card" style={{ marginBottom: 0 }}>
              <div className="card-title"><span>Compliance Evidence Records</span><span className="badge badge-info">{records.length}</span></div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>ID</th><th>Requirement</th><th>Control Family</th><th>Status</th><th>Receipt</th></tr></thead>
                  <tbody>
                    {records.map((r) => (
                      <tr key={r.intake_id}>
                        <td className="mono" style={{ fontWeight: 700 }}>{r.intake_id}</td>
                        <td><div style={{ fontWeight: 600 }}>{r.requirement_id}</div><div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{r.project_code}</div></td>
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
              <form onSubmit={(e) => void submitIntake(e)}>
                <div className="field"><label>Project Code</label><input type="text" value={intakeForm.project_code} onChange={(e) => setIntakeForm((p) => ({ ...p, project_code: e.target.value }))} required /></div>
                <div className="field"><label>Requirement ID</label><input type="text" value={intakeForm.requirement_id} onChange={(e) => setIntakeForm((p) => ({ ...p, requirement_id: e.target.value }))} required /></div>
                <div className="field"><label>Control Family</label><input type="text" value={intakeForm.control_family} onChange={(e) => setIntakeForm((p) => ({ ...p, control_family: e.target.value }))} required /></div>
                <div className="field"><label>Owner Team</label><input type="text" value={intakeForm.owner_team} onChange={(e) => setIntakeForm((p) => ({ ...p, owner_team: e.target.value }))} required /></div>
                <div className="field"><label>Evidence Summary</label><textarea value={intakeForm.summary} onChange={(e) => setIntakeForm((p) => ({ ...p, summary: e.target.value }))} placeholder="Describe verification evidence…" required /></div>
                <button type="submit" className="btn btn-primary" style={{ width: "100%" }}>Submit Intake</button>
              </form>
            </div>
          </div>

          <div className="card">
            <div className="card-title"><span>Saved Standards Artifacts (Owner-Only FORCE RLS)</span><span className="badge badge-ok">{artifacts.length}</span></div>
            {artifacts.length === 0 ? (
              <p style={{ color: "var(--text-muted)", fontSize: 13, margin: 0 }}>No saved artifacts yet. Click “Save to DB” inside any GMP, GAMP 5, ISA-95, or ISA-88 tab.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Standard</th><th>Title</th><th>Summary</th><th>SHA-256</th><th>Saved</th></tr></thead>
                  <tbody>
                    {artifacts.map((a) => (
                      <tr key={a.artifact_id}>
                        <td><span className="badge badge-info">{a.standard_key.toUpperCase()}</span></td>
                        <td style={{ fontWeight: 600 }}>{a.title}</td>
                        <td style={{ fontSize: 12, color: "var(--text-secondary)" }}>{a.summary}</td>
                        <td className="mono">{a.content_sha256.slice(0, 12)}…</td>
                        <td className="mono">{a.created_at.slice(0, 16).replace("T", " ")}Z</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* ==================== TAB 6: SOURCES & EXPORT PACK ==================== */}
      {tab === "sources" && (
        <div className="card">
          <div className="card-title">
            <span>Reference Attribution &amp; One-Click Export Pack</span>
            <button className="btn btn-primary btn-sm" onClick={() => void downloadStandardsZip()}>Download All-in-One ZIP Pack</button>
          </div>
          <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
            Every rule and calculator clearly separates data extracted from your <strong>uploaded PDFs</strong> from <strong>public web standards summaries</strong>.
          </p>
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Standard</th><th>Source Origin</th><th>Reference Title</th><th>Automated Scope</th></tr></thead>
              <tbody>
                {sources.map((s) => (
                  <tr key={s.id}>
                    <td className="mono" style={{ fontWeight: 700 }}>{s.id}</td>
                    <td><strong>{s.standard}</strong></td>
                    <td><span className={`badge ${s.source_type === "uploaded_pdf" ? "badge-ok" : "badge-info"}`}>{s.origin_label}</span></td>
                    <td style={{ fontWeight: 500 }}>{s.title}</td>
                    <td style={{ fontSize: 12, color: "var(--text-secondary)" }}>{s.scope}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
