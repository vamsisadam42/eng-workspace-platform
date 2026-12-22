"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { IconPlus, IconTrash } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

const API = "/tools/workspace-suite/api";

// ---------------------------------------------------------------------------
// 1. Roles & Systems Map (PDF p. 1)
// ---------------------------------------------------------------------------
interface PurdueLevel {
  level: string;
  title: string;
  systems: string[];
  primary_role: string;
  color: string;
  hub_apps: Array<{ label: string; href: string }>;
  sop_refs: string[];
  training: string[];
}

export function SystemsMapView() {
  const [levels, setLevels] = useState<PurdueLevel[]>([]);
  const [selected, setSelected] = useState<string>("Level 3");
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<{ levels: PurdueLevel[] }>(`${API}/systems-map`)
      .then((r) => setLevels(r.levels || []))
      .catch((e: Error) => setError(e.message));
  }, []);

  const active = levels.find((l) => l.level === selected) || levels[0];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Roles &amp; Systems Map</h1>
          <p>ISA-95 / Purdue hierarchy linking enterprise layers, engineering roles, Hub applications, SOPs, and training tracks.</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="grid grid-est">
        <div className="card" style={{ marginBottom: 0, display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="card-title"><span>Architecture Stack (Click any layer)</span></div>
          {levels.map((l, idx) => (
            <button
              key={l.level}
              type="button"
              onClick={() => setSelected(l.level)}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 12,
                textAlign: "left",
                padding: "18px 20px",
                marginLeft: `${(3 - idx) * 18}px`,
                borderRadius: 12,
                border: selected === l.level ? "2px solid #fff" : "1px solid transparent",
                background: l.color,
                color: "#fff",
                cursor: "pointer",
                boxShadow: selected === l.level ? "var(--shadow-md)" : "none",
              }}
            >
              <div>
                <div style={{ fontSize: 18, fontWeight: 800 }}>{l.level} — {l.title}</div>
                <div style={{ fontSize: 13, opacity: 0.92 }}>{l.systems.join(" · ")}</div>
              </div>
              <span style={{ background: "rgba(255,255,255,0.22)", padding: "5px 12px", borderRadius: 999, fontSize: 12, fontWeight: 700, whiteSpace: "nowrap" }}>
                {l.primary_role}
              </span>
            </button>
          ))}
          <div style={{ fontSize: 12.5, color: "var(--text-muted)", textAlign: "center", marginTop: 4 }}>
            Manufacturing, QA, and support engineers work across all Purdue levels.
          </div>
        </div>

        {active && (
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <span>{active.level} Details</span>
              <span className="badge badge-info">{active.primary_role}</span>
            </div>
            <p style={{ fontSize: 13, color: "var(--text-secondary)", marginTop: 0 }}>
              <strong>Systems:</strong> {active.systems.join(", ")}
            </p>
            <div style={{ fontWeight: 700, fontSize: 12.5, marginBottom: 6 }}>Linked Hub Applications</div>
            <div style={{ display: "flex", flexDirection: "column", gap: 6, marginBottom: 14 }}>
              {active.hub_apps.map((a) => (
                <Link key={a.href} href={a.href} className="svc-row" style={{ marginBottom: 0 }}>
                  <strong style={{ fontSize: 13 }}>{a.label}</strong>
                  <span className="route-chip">Open →</span>
                </Link>
              ))}
            </div>
            <div style={{ fontWeight: 700, fontSize: 12.5, marginBottom: 6 }}>Grounded SOP &amp; Standard Docs</div>
            <div className="row" style={{ gap: 6, marginBottom: 14 }}>
              {active.sop_refs.map((s) => (
                <Link key={s} href={`/tools/assistant-ui?q=${encodeURIComponent(s)}`} className="badge badge-ok">{s} ↗</Link>
              ))}
            </div>
            <div style={{ fontWeight: 700, fontSize: 12.5, marginBottom: 6 }}>Required Training Tracks</div>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12.5, color: "var(--text-secondary)" }}>
              {active.training.map((t) => <li key={t}>{t}</li>)}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 2. Onboarding & Training (PDF p. 9)
// ---------------------------------------------------------------------------
interface OnboardingStep { step_key: string; order: number; title: string; desc: string; resource: string; completed: boolean; completed_at: string | null }
interface TrainingTrack { track_key: string; title: string; standard: string; progress_pct: number; cert_expires_on: string | null; linked_app: string }

function ProgressRing({ pct }: { pct: number }) {
  const r = 22;
  const c = 2 * Math.PI * r;
  const dash = (Math.max(0, Math.min(100, pct)) / 100) * c;
  return (
    <svg width="56" height="56" viewBox="0 0 56 56" style={{ flexShrink: 0 }}>
      <circle cx="28" cy="28" r={r} fill="none" stroke="rgba(148,163,184,0.28)" strokeWidth="7" />
      <circle cx="28" cy="28" r={r} fill="none" stroke={pct >= 100 ? "#10b981" : pct > 0 ? "#1d6fe8" : "#64748b"} strokeWidth="7" strokeDasharray={`${dash} ${c}`} strokeLinecap="round" transform="rotate(-90 28 28)" />
      <text x="28" y="32" textAnchor="middle" fontSize="11" fontWeight="700" fill="currentColor">{pct}%</text>
    </svg>
  );
}

export function OnboardingHubView() {
  const [steps, setSteps] = useState<OnboardingStep[]>([]);
  const [tracks, setTracks] = useState<TrainingTrack[]>([]);
  const [onbPct, setOnbPct] = useState(0);
  const [avgTr, setAvgTr] = useState(0);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await apiFetch<{ steps: OnboardingStep[]; tracks: TrainingTrack[]; onboarding_pct: number; avg_training_pct: number }>(`${API}/onboarding`);
      setSteps(r.steps || []);
      setTracks(r.tracks || []);
      setOnbPct(r.onboarding_pct || 0);
      setAvgTr(r.avg_training_pct || 0);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load onboarding state.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function toggleStep(s: OnboardingStep) {
    setError(""); setNotice("");
    try {
      const r = await apiFetch<{ steps: OnboardingStep[]; tracks: TrainingTrack[]; onboarding_pct: number; avg_training_pct: number }>(`${API}/onboarding/step`, {
        method: "POST",
        body: JSON.stringify({ step_key: s.step_key, completed: !s.completed }),
      });
      setSteps(r.steps); setTracks(r.tracks); setOnbPct(r.onboarding_pct); setAvgTr(r.avg_training_pct);
      setNotice(`Step "${s.title}" marked ${!s.completed ? "complete" : "pending"}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Update failed.");
    }
  }

  async function updateTrack(t: TrainingTrack, pct: number, exp: string | null) {
    setError(""); setNotice("");
    try {
      const r = await apiFetch<{ steps: OnboardingStep[]; tracks: TrainingTrack[]; onboarding_pct: number; avg_training_pct: number }>(`${API}/onboarding/training`, {
        method: "POST",
        body: JSON.stringify({ track_key: t.track_key, progress_pct: pct, cert_expires_on: exp }),
      });
      setSteps(r.steps); setTracks(r.tracks); setOnbPct(r.onboarding_pct); setAvgTr(r.avg_training_pct);
      setNotice(`Updated "${t.title}" to ${pct}%.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Update failed.");
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Onboarding &amp; Training</h1>
          <p>Day-1 engineering setup checklist and role-based competency tracking synced with PostgreSQL (owner-only RLS).</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="grid grid-3" style={{ marginBottom: 16 }}>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#1d6fe8" }}>
          <span className="kpi-label">Onboarding Progress</span>
          <div className="kpi-value">{onbPct}%</div>
          <span className="kpi-sub">{steps.filter((s) => s.completed).length} of {steps.length} steps complete</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#10b981" }}>
          <span className="kpi-label">Training Readiness</span>
          <div className="kpi-value">{avgTr}%</div>
          <span className="kpi-sub">Across {tracks.length} engineering tracks</span>
        </div>
        <div className="kpi-card" style={{ ["--kpi-accent" as string]: "#f59e0b" }}>
          <span className="kpi-label">ISA-95 Skills Link</span>
          <div className="kpi-value">Active</div>
          <span className="kpi-sub">Cert expiry dates tracked</span>
        </div>
      </div>

      {/* Horizontal 8-step stepper */}
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="row" style={{ gap: 10, justifyContent: "space-between", flexWrap: "wrap" }}>
          {steps.map((s) => (
            <button key={s.step_key} type="button" onClick={() => void toggleStep(s)} style={{ background: "none", border: "none", cursor: "pointer", display: "flex", flexDirection: "column", alignItems: "center", gap: 4, minWidth: 80, color: "var(--text)" }}>
              <span style={{ width: 32, height: 32, borderRadius: 999, display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 700, fontSize: 13, background: s.completed ? "var(--primary)" : "rgba(148,163,184,0.28)", color: s.completed ? "#fff" : "var(--text-muted)" }}>
                {s.completed ? "✓" : s.order}
              </span>
              <span style={{ fontSize: 11, fontWeight: 600 }}>{s.title.split(" ")[0]}</span>
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-est">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>8-Step Day-1 Engineering Checklist</span></div>
          <div className="spoke-list">
            {steps.map((s) => (
              <div key={s.step_key} className="spoke-row" style={{ padding: "12px 14px" }}>
                <input type="checkbox" checked={s.completed} onChange={() => void toggleStep(s)} style={{ width: 18, height: 18, cursor: "pointer" }} />
                <div className="spoke-body">
                  <div className="spoke-head">
                    <strong style={{ fontSize: 13.5 }}>{s.order}. {s.title}</strong>
                    <span className={`badge ${s.completed ? "badge-ok" : "badge-warn"}`}>{s.completed ? "Done" : "Pending"}</span>
                  </div>
                  <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{s.desc}</div>
                </div>
                {s.resource.startsWith("/") ? (
                  <Link href={s.resource} className="btn btn-sm">Open →</Link>
                ) : (
                  <span className="route-chip">{s.resource}</span>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Training Tracks</span></div>
          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {tracks.map((t) => (
              <div key={t.track_key} className="svc-row" style={{ flexDirection: "column", alignItems: "stretch", gap: 8, marginBottom: 0 }}>
                <div className="row" style={{ gap: 12 }}>
                  <ProgressRing pct={t.progress_pct} />
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 700, fontSize: 13.5 }}>{t.title}</div>
                    <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{t.standard} {t.cert_expires_on ? `· Cert exp ${t.cert_expires_on}` : ""}</div>
                  </div>
                  <Link href={t.linked_app} className="btn btn-sm">Open</Link>
                </div>
                <div className="row" style={{ gap: 8 }}>
                  <input type="range" min={0} max={100} step={20} value={t.progress_pct} onChange={(e) => void updateTrack(t, Number(e.target.value), t.cert_expires_on)} style={{ flex: 1 }} />
                  <input type="date" value={t.cert_expires_on || ""} onChange={(e) => void updateTrack(t, t.progress_pct, e.target.value)} style={{ width: 140, padding: "4px 6px", fontSize: 11.5 }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 3. VM Consoles & Manager Approval Queue (PDF p. 7 & 12)
// ---------------------------------------------------------------------------
interface VmItem { vm_id: string; system: string; host: string; region: string; power: string; spec: string }
interface VmReq { request_id: string; requester_username: string; requester_email: string; target_vm: string; system_label: string; justification: string; duration_hours: number; status: string; decided_by: string | null; expires_at: string | null; created_at: string | null }

export function VmConsolesView() {
  const [vms, setVms] = useState<VmItem[]>([]);
  const [reqs, setReqs] = useState<VmReq[]>([]);
  const [canApprove, setCanApprove] = useState(false);
  const [filter, setFilter] = useState("ALL");
  const [targetVm, setTargetVm] = useState("VM-001");
  const [email, setEmail] = useState("");
  const [duration, setDuration] = useState(8);
  const [just, setJust] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await apiFetch<{ inventory: VmItem[]; requests: VmReq[]; can_approve: boolean }>(`${API}/vms`);
      setVms(r.inventory || []);
      setReqs(r.requests || []);
      setCanApprove(Boolean(r.can_approve));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load VM consoles.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function submitReq(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      await apiFetch(`${API}/vms/request`, {
        method: "POST",
        body: JSON.stringify({ target_vm: targetVm, requester_email: email, duration_hours: duration, justification: just }),
      });
      setJust("");
      setNotice(`Access request submitted for ${targetVm} (sent to manager approval queue).`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request failed.");
    }
  }

  async function decide(rid: string, decision: "approved" | "denied") {
    setError(""); setNotice("");
    try {
      await apiFetch(`${API}/vms/decide`, {
        method: "POST",
        body: JSON.stringify({ request_id: rid, decision, decision_note: decision === "approved" ? "Approved via EWP Hub" : "Denied by manager" }),
      });
      setNotice(`Request ${decision}.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Decision failed.");
    }
  }

  const filteredVms = vms.filter((v) => {
    if (filter === "ALL") return true;
    if (filter === "ON") return v.power === "on";
    if (filter === "OFF") return v.power === "off";
    if (filter === "USA" || filter === "AUS") return v.region === filter;
    return v.system.toLowerCase().includes(filter.toLowerCase());
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>VM Consoles &amp; Access Queue</h1>
          <p>Lab VM inventory across ESXi hosts with manager-approved temporary access requests (PostgreSQL 16 FORCE RLS).</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="row" style={{ gap: 6, marginBottom: 16 }}>
        {["ALL", "ON", "OFF", "PCS 7", "Opcenter", "TIA", "USA", "AUS"].map((f) => (
          <button key={f} className={`chip ${filter === f ? "active" : ""}`} onClick={() => setFilter(f)}>{f}</button>
        ))}
      </div>

      <div className="grid grid-3" style={{ marginBottom: 18 }}>
        {filteredVms.map((v) => (
          <div key={v.vm_id} className="card" style={{ marginBottom: 0 }}>
            <div className="row between" style={{ marginBottom: 8 }}>
              <div>
                <div style={{ fontWeight: 800, fontSize: 15 }}>{v.vm_id} · {v.system}</div>
                <div className="mono" style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{v.host} · {v.region} · {v.spec}</div>
              </div>
              <span className={`badge ${v.power === "on" ? "badge-ok" : ""}`}>{v.power.toUpperCase()}</span>
            </div>
            <div className="row" style={{ gap: 8 }}>
              <button className="btn btn-primary btn-sm" onClick={() => { setTargetVm(v.vm_id); setNotice(`Selected ${v.vm_id} (${v.system}) in Request form below.`); }}>
                Request Access
              </button>
              <span className="badge badge-info">{v.power === "on" ? "Console Preview" : "Powered Off"}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-est">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Request Temporary Access</span></div>
          <form onSubmit={(e) => void submitReq(e)}>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field">
                <label>Target Lab VM</label>
                <select value={targetVm} onChange={(e) => setTargetVm(e.target.value)}>
                  {vms.map((v) => <option key={v.vm_id} value={v.vm_id}>{v.vm_id} — {v.system} ({v.region})</option>)}
                </select>
              </div>
              <div className="field">
                <label>Duration (Hours)</label>
                <input type="number" min={1} max={168} value={duration} onChange={(e) => setDuration(Number(e.target.value) || 8)} />
              </div>
            </div>
            <div className="field"><label>Company Email</label><input type="text" placeholder="engineer@company.com" value={email} onChange={(e) => setEmail(e.target.value)} /></div>
            <div className="field"><label>Justification</label><input type="text" placeholder="e.g., FAT checksheet run for Line 2" value={just} onChange={(e) => setJust(e.target.value)} required /></div>
            <button type="submit" className="btn btn-primary">Send to Manager Queue</button>
          </form>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>{canApprove ? "Manager Approval Queue" : "My Access Requests"}</span><span className="badge badge-info">{reqs.length}</span></div>
          {reqs.length === 0 ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)", margin: 0 }}>No access requests submitted yet.</p>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>User</th><th>VM</th><th>Status</th><th>Expires / Action</th></tr></thead>
                <tbody>
                  {reqs.map((r) => (
                    <tr key={r.request_id}>
                      <td><div style={{ fontWeight: 600 }}>{r.requester_username}</div><div style={{ fontSize: 11, color: "var(--text-muted)" }}>{r.justification}</div></td>
                      <td className="mono">{r.target_vm}<div style={{ fontSize: 11 }}>{r.duration_hours}h</div></td>
                      <td><span className={`badge ${r.status === "approved" ? "badge-ok" : r.status === "denied" ? "badge-deny" : "badge-warn"}`}>{r.status}</span></td>
                      <td>
                        {r.status === "pending" && canApprove ? (
                          <div className="row" style={{ gap: 6 }}>
                            <button className="btn btn-primary btn-sm" onClick={() => void decide(r.request_id, "approved")}>Approve</button>
                            <button className="btn btn-danger btn-sm" onClick={() => void decide(r.request_id, "denied")}>Deny</button>
                          </div>
                        ) : (
                          <span className="mono" style={{ fontSize: 11 }}>{r.expires_at ? r.expires_at.slice(0, 16).replace("T", " ") + "Z" : (r.decided_by || "Awaiting manager")}</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 4. Shared Drive (PDF p. 11)
// ---------------------------------------------------------------------------
interface DriveFile { file_id: string; folder: string; filename: string; content_type: string; size_bytes: number; sha256: string; allowed_roles: string[]; uploaded_by: string; created_at: string | null }

export function SharedDriveView() {
  const [folders, setFolders] = useState<string[]>([]);
  const [files, setFiles] = useState<DriveFile[]>([]);
  const [activeFolder, setActiveFolder] = useState("ALL");
  const [uploadFolder, setUploadFolder] = useState("FAT_evidence");
  const [filename, setFilename] = useState("site_notes.md");
  const [access, setAccess] = useState("team");
  const [content, setContent] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async (f = activeFolder) => {
    try {
      const r = await apiFetch<{ folders: string[]; files: DriveFile[] }>(`${API}/drive/files?folder=${encodeURIComponent(f)}`);
      setFolders(r.folders || []);
      setFiles(r.files || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load shared drive.");
    }
  }, [activeFolder]);

  useEffect(() => { void load(); }, [load]);

  async function upload(e: React.FormEvent) {
    e.preventDefault();
    setError(""); setNotice("");
    try {
      await apiFetch(`${API}/drive/upload`, {
        method: "POST",
        body: JSON.stringify({ folder: uploadFolder, filename, access, content_text: content }),
      });
      setContent("");
      setNotice(`Shared "${filename}" to ${uploadFolder} with SHA-256 checksum.`);
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
    }
  }

  function onFilePick(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setFilename(file.name);
    const reader = new FileReader();
    reader.onload = () => setContent(String(reader.result || ""));
    reader.readAsText(file);
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Shared Drive</h1>
          <p>Team document exchange with folder organization, role-based ACLs, and SHA-256 integrity checksums (inline text/CSV/JSON/MD up to 256 KB).</p>
        </div>
      </div>
      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="grid grid-est">
        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Share a File</span></div>
          <form onSubmit={(e) => void upload(e)}>
            <div className="grid grid-2" style={{ gap: 10 }}>
              <div className="field">
                <label>Destination Folder</label>
                <select value={uploadFolder} onChange={(e) => setUploadFolder(e.target.value)}>
                  {folders.map((f) => <option key={f} value={f}>{f}</option>)}
                </select>
              </div>
              <div className="field">
                <label>Team Access</label>
                <select value={access} onChange={(e) => setAccess(e.target.value)}>
                  <option value="team">Project Team (All Roles)</option>
                  <option value="restricted">Restricted (Owners &amp; Admins)</option>
                </select>
              </div>
            </div>
            <div className="field"><label>Pick Text / CSV / MD / JSON File (optional)</label><input type="file" accept=".txt,.md,.csv,.json" onChange={onFilePick} /></div>
            <div className="field"><label>Filename</label><input type="text" value={filename} onChange={(e) => setFilename(e.target.value)} required /></div>
            <div className="field"><label>File Contents</label><textarea rows={5} value={content} onChange={(e) => setContent(e.target.value)} placeholder="Paste checklist, alarm map, notes, or pick a file above…" required /></div>
            <button type="submit" className="btn btn-primary">Share File</button>
          </form>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title"><span>Shared Folders</span><span className="badge badge-info">{files.length}</span></div>
          <div className="row" style={{ gap: 6, marginBottom: 12 }}>
            {["ALL", ...folders].map((f) => (
              <button key={f} className={`chip ${activeFolder === f ? "active" : ""}`} onClick={() => setActiveFolder(f)}>{f}</button>
            ))}
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>File</th><th>Folder</th><th>ACL</th><th>SHA-256</th><th></th></tr></thead>
              <tbody>
                {files.map((f) => (
                  <tr key={f.file_id}>
                    <td><div style={{ fontWeight: 600 }}>{f.filename}</div><div style={{ fontSize: 11, color: "var(--text-muted)" }}>{f.size_bytes} B · {f.uploaded_by}</div></td>
                    <td><span className="route-chip">{f.folder}</span></td>
                    <td><span className={`badge ${f.allowed_roles.includes("employee") ? "badge-ok" : "badge-warn"}`}>{f.allowed_roles.includes("employee") ? "Team" : "Restricted"}</span></td>
                    <td className="mono">{f.sha256.slice(0, 10)}…</td>
                    <td><a className="btn btn-sm" href={`${API}/drive/download?file_id=${f.file_id}`}>Download</a></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// 5. My Sandbox (PDF p. 10 — strictly owner-only)
// ---------------------------------------------------------------------------
interface SandboxItem { item_id: string; item_type: "reminder" | "note" | "git_entry" | "vault_label"; title: string; body: string; done: boolean; created_at: string | null }

export function MySandboxView() {
  const [items, setItems] = useState<SandboxItem[]>([]);
  const [type, setType] = useState<SandboxItem["item_type"]>("reminder");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      const r = await apiFetch<{ items: SandboxItem[] }>(`${API}/sandbox`);
      setItems(r.items || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load sandbox.");
    }
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function add(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    setError("");
    try {
      await apiFetch(`${API}/sandbox/add`, { method: "POST", body: JSON.stringify({ item_type: type, title, body }) });
      setTitle(""); setBody("");
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    }
  }

  async function toggle(item: SandboxItem) {
    await apiFetch(`${API}/sandbox/toggle`, { method: "POST", body: JSON.stringify({ item_id: item.item_id, done: !item.done }) });
    await load();
  }

  async function remove(id: string) {
    await apiFetch(`${API}/sandbox/delete`, { method: "POST", body: JSON.stringify({ item_id: id }) });
    await load();
  }

  const byType = (t: SandboxItem["item_type"]) => items.filter((i) => i.item_type === t);

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>My Sandbox (Only Visible to You)</h1>
          <p>Private tasks, engineering notes, Git scratch log, and credential vault pointers enforced by PostgreSQL 16 FORCE RLS.</p>
        </div>
        <span className="badge badge-ok">Owner-Only Privacy</span>
      </div>
      {error && <div className="alert alert-error">{error}</div>}

      <div className="card" style={{ marginBottom: 16 }}>
        <form className="row" style={{ gap: 10 }} onSubmit={(e) => void add(e)}>
          <select style={{ width: 170 }} value={type} onChange={(e) => setType(e.target.value as SandboxItem["item_type"])}>
            <option value="reminder">Task / Reminder</option>
            <option value="note">Private Note</option>
            <option value="git_entry">My Git Entry</option>
            <option value="vault_label">Vault Label (Pointer)</option>
          </select>
          <input type="text" style={{ flex: 1 }} placeholder={type === "vault_label" ? "Label only (e.g., VM Login in Bitwarden — never paste password!)" : "Add private item…"} value={title} onChange={(e) => setTitle(e.target.value)} required />
          <input type="text" style={{ flex: 1 }} placeholder="Optional details / reference URL…" value={body} onChange={(e) => setBody(e.target.value)} />
          <button type="submit" className="btn btn-primary"><IconPlus size={14} /> Add</button>
        </form>
      </div>

      <div className="grid grid-2">
        {([
          ["reminder", "Tasks & Reminders", "Check off personal follow-ups."],
          ["vault_label", "Password Vault Pointers", "Metadata labels only — real secrets stay in your corporate vault."],
          ["note", "Private Engineering Notes", "Draft observations hidden from admins and peers."],
          ["git_entry", "My Git Activity Log", "Quick bookmarks to branches, commits, or PRs."],
        ] as const).map(([key, heading, sub]) => (
          <div key={key} className="card" style={{ marginBottom: 0 }}>
            <div className="card-title"><span>{heading}</span><span className="badge badge-info">{byType(key).length}</span></div>
            <p style={{ fontSize: 12, color: "var(--text-muted)", marginTop: -8 }}>{sub}</p>
            {byType(key).length === 0 ? (
              <p style={{ fontSize: 12.5, color: "var(--text-muted)", margin: 0 }}>Empty — add an item above.</p>
            ) : (
              <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {byType(key).map((it) => (
                  <div key={it.item_id} className="row between" style={{ padding: "8px 10px", borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                    <div className="row" style={{ gap: 8, flex: 1, minWidth: 0 }}>
                      {key === "reminder" && <input type="checkbox" checked={it.done} onChange={() => void toggle(it)} style={{ width: 16, height: 16 }} />}
                      <div style={{ minWidth: 0 }}>
                        <div style={{ fontWeight: 600, fontSize: 13, textDecoration: it.done ? "line-through" : "none" }}>{it.title}</div>
                        {it.body && <div style={{ fontSize: 11.5, color: "var(--text-muted)" }}>{it.body}</div>}
                      </div>
                    </div>
                    <button type="button" className="btn btn-ghost btn-sm" onClick={() => void remove(it.item_id)}><IconTrash /></button>
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
