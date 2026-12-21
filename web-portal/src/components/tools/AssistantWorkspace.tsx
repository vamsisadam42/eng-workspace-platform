"use client";

import React, { useState } from "react";
import { IconSend, IconShield, IconSpark } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

interface Citation {
  doc_id: string;
  title: string;
  quote: string;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  citations?: Citation[];
}

const SUGGESTIONS = [
  "What is the synthetic torque value for bolts?",
  "What is the lockout procedure for Cooling-Loop-A?",
  "How does review snapshot revocation work?",
  "What jobs are allowed in the job runner?",
];

export function AssistantWorkspace() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Hello! I search approved engineering SOPs and operational policies authorized for your role. Ask a question below or pick a quick prompt.",
      citations: [],
    },
  ]);
  const [activeCitations, setActiveCitations] = useState<Citation[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function ask(text: string) {
    const q = text.trim();
    if (!q || busy) return;
    setError("");
    setInput("");
    const userMsg: ChatMessage = { id: `u-${Date.now()}`, role: "user", text: q };
    setMessages((prev) => [...prev, userMsg]);
    setBusy(true);
    try {
      const res = await apiFetch<{ answer: string; citations: Citation[] }>("/tools/assistant-ui/api/ask", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      const cites = res.citations || [];
      setActiveCitations(cites);
      setMessages((prev) => [
        ...prev,
        { id: `a-${Date.now()}`, role: "assistant", text: res.answer, citations: cites },
      ]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to reach assistant.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>Engineering Assistant</h1>
          <p>Grounded answers pulled exclusively from approved SOPs and policies permitted for your role.</p>
        </div>
        <span className="badge badge-ok"><IconShield size={12} /> Role-Filtered Sources</span>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid grid-chat">
        <div className="card chat-panel" style={{ marginBottom: 0 }}>
          <div className="chat-messages">
            {messages.map((m) => (
              <div key={m.id} className={`msg ${m.role === "user" ? "msg-user" : "msg-bot"}`}>
                {m.role === "assistant" && (
                  <div className="row" style={{ gap: 6, marginBottom: 6, fontSize: 11.5, fontWeight: 700, color: "var(--primary)" }}>
                    <IconSpark size={13} /> Engineering Assistant
                  </div>
                )}
                <div>{m.text}</div>
                {m.citations && m.citations.length > 0 && (
                  <div className="row" style={{ marginTop: 8, gap: 6 }}>
                    {m.citations.map((c) => (
                      <span key={c.doc_id} className="badge badge-info">{c.doc_id}</span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {busy && (
              <div className="msg msg-bot" style={{ color: "var(--text-muted)" }}>
                Searching authorized engineering documents…
              </div>
            )}
          </div>

          <div style={{ padding: "10px 16px 0", background: "#fff", borderTop: "1px solid var(--border)" }}>
            <div className="row" style={{ gap: 6, marginBottom: 6 }}>
              {SUGGESTIONS.map((s) => (
                <button key={s} className="chip" style={{ fontSize: 11.5 }} onClick={() => void ask(s)} disabled={busy}>
                  {s}
                </button>
              ))}
            </div>
          </div>

          <form
            className="chat-input-bar"
            onSubmit={(e) => {
              e.preventDefault();
              void ask(input);
            }}
          >
            <input
              type="text"
              placeholder="Ask about procedures, safety limits, or policies…"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
            />
            <button type="submit" className="btn btn-primary" disabled={busy || !input.trim()}>
              <IconSend /> Send
            </button>
          </form>
        </div>

        <div className="card" style={{ marginBottom: 0 }}>
          <div className="card-title">
            <span>Verified Source Citations</span>
            <span className="badge badge-info">{activeCitations.length}</span>
          </div>
          {activeCitations.length === 0 ? (
            <p style={{ fontSize: 13, color: "var(--text-muted)", margin: 0 }}>
              Every answer includes exact source quotes from approved documents. Ask a question to inspect the cited passages here.
            </p>
          ) : (
            activeCitations.map((c) => (
              <div key={c.doc_id} className="citation-card">
                <div className="row between" style={{ marginBottom: 4 }}>
                  <span className="mono" style={{ fontWeight: 700, color: "var(--primary)" }}>{c.doc_id}</span>
                  <span className="badge badge-ok">Verified</span>
                </div>
                <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 6 }}>{c.title}</div>
                <div style={{ fontSize: 12.5, color: "var(--text-secondary)", fontStyle: "italic" }}>
                  “{c.quote}”
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
