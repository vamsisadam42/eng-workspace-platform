"use client";

import Link from "next/link";
import React, { useCallback, useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch, PlatformUser, PrivateDraft, ReviewSnapshot } from "@/lib/api";

export default function ReviewsPage() {
  const { user, loading } = useAuth();
  const [drafts, setDrafts] = useState<PrivateDraft[]>([]);
  const [reviews, setReviews] = useState<ReviewSnapshot[]>([]);
  const [reviewers, setReviewers] = useState<PlatformUser[]>([]);
  const [selectedReviewer, setSelectedReviewer] = useState<Record<string, string>>({});
  const [decisionComment, setDecisionComment] = useState<Record<string, string>>({});
  const [decisionDisp, setDecisionDisp] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [draftTitle, setDraftTitle] = useState("");
  const [draftKind, setDraftKind] = useState<PrivateDraft["kind"]>("general");
  const [draftJson, setDraftJson] = useState('{"summary":"Synthetic proposal","version":1}');

  const loadAll = useCallback(async () => {
    try {
      const [dRes, rRes, uRes] = await Promise.all([
        apiFetch<{ drafts: PrivateDraft[] }>("/api/v1/drafts"),
        apiFetch<{ reviews: ReviewSnapshot[] }>("/api/v1/reviews"),
        apiFetch<{ reviewers: PlatformUser[] }>("/api/v1/users/reviewers"),
      ]);
      setDrafts(dRes.drafts);
      setReviews(rRes.reviews);
      setReviewers(uRes.reviewers);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load drafts and reviews.");
    }
  }, []);

  useEffect(() => {
    if (user) void loadAll();
  }, [user, loadAll]);

  async function onCreateDraft(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setNotice("");
    let parsed: Record<string, unknown>;
    try {
      parsed = JSON.parse(draftJson) as Record<string, unknown>;
    } catch {
      setError("Draft body must be valid JSON.");
      return;
    }
    try {
      await apiFetch("/api/v1/drafts", {
        method: "POST",
        body: JSON.stringify({ title: draftTitle, kind: draftKind, body_json: parsed }),
      });
      setDraftTitle("");
      setNotice("Private draft created.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create draft.");
    }
  }

  async function onSubmitReview(draftId: string) {
    setError("");
    setNotice("");
    const reviewerId = selectedReviewer[draftId] || reviewers[0]?.user_id || "";
    if (!reviewerId) {
      setError("Select a designated reviewer.");
      return;
    }
    try {
      await apiFetch(`/api/v1/drafts/${draftId}/submit-review`, {
        method: "POST",
        body: JSON.stringify({ designated_reviewer_id: reviewerId }),
      });
      setNotice("Immutable SHA-256 review snapshot created and shared with designated reviewer.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit review snapshot.");
    }
  }

  async function onRevoke(snapshotId: string) {
    setError("");
    setNotice("");
    try {
      await apiFetch(`/api/v1/reviews/${snapshotId}/revoke`, { method: "POST" });
      setNotice("Snapshot revoked immediately. Reviewer access has been removed.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to revoke snapshot.");
    }
  }

  async function onDecide(snapshotId: string) {
    setError("");
    setNotice("");
    const disposition = decisionDisp[snapshotId] || "accepted";
    const comment = decisionComment[snapshotId] || "";
    try {
      await apiFetch(`/api/v1/reviews/${snapshotId}/decisions`, {
        method: "POST",
        body: JSON.stringify({ disposition, comment }),
      });
      setNotice("Review disposition recorded.");
      setDecisionComment((prev) => ({ ...prev, [snapshotId]: "" }));
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record decision.");
    }
  }

  if (loading) return <div className="card">Loading...</div>;
  if (!user) {
    return (
      <div className="card">
        <p>Please sign in to access drafts and review snapshots.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  return (
    <div>
      <div className="page-header">
        <h1>Drafts &amp; Immutable Review Snapshots</h1>
        <p>Drafts stay private to you. Submitting freezes a SHA-256 snapshot for one designated reviewer (self-review rejected).</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {notice && <div className="alert alert-success">{notice}</div>}

      <div className="card">
        <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Create Private Draft</h2>
        <form onSubmit={(e) => void onCreateDraft(e)}>
          <div className="grid grid-2">
            <div className="field">
              <label htmlFor="d-title">Title</label>
              <input id="d-title" type="text" value={draftTitle} onChange={(e) => setDraftTitle(e.target.value)} required />
            </div>
            <div className="field">
              <label htmlFor="d-kind">Kind</label>
              <select id="d-kind" value={draftKind} onChange={(e) => setDraftKind(e.target.value as PrivateDraft["kind"])}>
                <option value="estimate">estimate</option>
                <option value="schedule">schedule</option>
                <option value="compliance_note">compliance_note</option>
                <option value="general">general</option>
              </select>
            </div>
          </div>
          <div className="field">
            <label htmlFor="d-json">JSON Body</label>
            <textarea id="d-json" className="mono" value={draftJson} onChange={(e) => setDraftJson(e.target.value)} required />
          </div>
          <button type="submit" className="btn btn-primary">Save Private Draft</button>
        </form>
      </div>

      <div className="card">
        <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>My Private Drafts ({drafts.length})</h2>
        {drafts.length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No private drafts yet.</p>
        ) : (
          <div className="grid grid-2">
            {drafts.map((d) => (
              <div key={d.draft_id} className="card" style={{ marginBottom: 0, background: "var(--surface-alt)" }}>
                <div className="row" style={{ justifyContent: "space-between" }}>
                  <strong>{d.title}</strong>
                  <span className="badge badge-info">{d.kind} · rev {d.revision}</span>
                </div>
                <pre className="mono" style={{ background: "#fff", padding: 10, borderRadius: 6, overflowX: "auto", fontSize: 11.5 }}>
                  {JSON.stringify(d.body_json, null, 2)}
                </pre>
                <div className="row">
                  <select
                    value={selectedReviewer[d.draft_id] || reviewers[0]?.user_id || ""}
                    onChange={(e) => setSelectedReviewer((p) => ({ ...p, [d.draft_id]: e.target.value }))}
                    style={{ maxWidth: 220 }}
                  >
                    {reviewers.map((r) => (
                      <option key={r.user_id} value={r.user_id}>
                        {r.display_name} ({r.platform_role})
                      </option>
                    ))}
                  </select>
                  <button className="btn btn-primary btn-sm" onClick={() => void onSubmitReview(d.draft_id)}>
                    Submit Frozen Snapshot
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="card">
        <h2 style={{ margin: "0 0 12px", fontSize: 16 }}>Visible Review Snapshots ({reviews.length})</h2>
        {reviews.length === 0 ? (
          <p style={{ color: "var(--text-muted)" }}>No review snapshots owned by or assigned to you.</p>
        ) : (
          reviews.map((s) => {
            const isOwner = s.owner_user_id === user.user_id;
            const isReviewer = s.designated_reviewer_id === user.user_id;
            return (
              <div key={s.snapshot_id} className="card" style={{ background: "var(--surface-alt)" }}>
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                  <div>
                    <strong>{s.title}</strong>{" "}
                    <span className={`badge ${s.revoked_at ? "badge-deny" : "badge-ok"}`}>
                      {s.revoked_at ? "revoked" : "active"}
                    </span>
                  </div>
                  {isOwner && !s.revoked_at && (
                    <button className="btn btn-danger btn-sm" onClick={() => void onRevoke(s.snapshot_id)}>
                      Revoke Immediately
                    </button>
                  )}
                </div>
                <div style={{ fontSize: 12.5, color: "var(--text-muted)", marginBottom: 6 }}>
                  Owner: {s.owner_name || s.owner_user_id} · Reviewer: {s.reviewer_name || s.designated_reviewer_id}
                </div>
                <div className="mono" style={{ fontSize: 11.5, marginBottom: 8, wordBreak: "break-all" }}>
                  SHA-256: {s.content_sha256}
                </div>
                <pre className="mono" style={{ background: "#fff", padding: 10, borderRadius: 6, overflowX: "auto", fontSize: 11.5 }}>
                  {JSON.stringify(s.frozen_body_json, null, 2)}
                </pre>

                {s.decisions.length > 0 && (
                  <div style={{ marginTop: 10 }}>
                    <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 4 }}>Decisions</div>
                    {s.decisions.map((dec) => (
                      <div key={dec.decision_id} style={{ background: "#fff", padding: "6px 10px", borderRadius: 6, marginBottom: 4, fontSize: 12.5 }}>
                        <span className="badge badge-info">{dec.disposition}</span>{" "}
                        <strong>{dec.reviewer_name || dec.reviewer_user_id}</strong>: {dec.comment || "—"}
                      </div>
                    ))}
                  </div>
                )}

                {isReviewer && !s.revoked_at && (
                  <div className="row" style={{ marginTop: 10 }}>
                    <select
                      value={decisionDisp[s.snapshot_id] || "accepted"}
                      onChange={(e) => setDecisionDisp((p) => ({ ...p, [s.snapshot_id]: e.target.value }))}
                      style={{ maxWidth: 180 }}
                    >
                      <option value="accepted">accepted</option>
                      <option value="changes_requested">changes_requested</option>
                      <option value="rejected">rejected</option>
                      <option value="comment">comment</option>
                    </select>
                    <input
                      type="text"
                      placeholder="Review comment..."
                      value={decisionComment[s.snapshot_id] || ""}
                      onChange={(e) => setDecisionComment((p) => ({ ...p, [s.snapshot_id]: e.target.value }))}
                      style={{ maxWidth: 320 }}
                    />
                    <button className="btn btn-primary btn-sm" onClick={() => void onDecide(s.snapshot_id)}>
                      Record Decision
                    </button>
                  </div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
