"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import React, { useCallback, useEffect, useRef, useState } from "react";
import { IconSearch, IconSend, IconShield, IconSpark } from "@/components/Icons";
import { apiFetch } from "@/lib/api";

type SearchMode = "hybrid" | "company" | "web";

interface Citation {
  doc_id: string;
  source_type?: "company_doc" | "company_data" | "web";
  title: string;
  quote: string;
  url?: string;
  provider?: string;
}

interface SourceStatus {
  name: string;
  status: string;
  hits: number;
}

interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  mode?: SearchMode;
  text: string;
  company_answer?: string;
  web_answer?: string;
  citations?: Citation[];
  web_status?: string;
}

const SUGGESTIONS = [
  "What is the lockout procedure for Cooling-Loop-A?",
  "What are the ISO 5 cleanroom limits under FDA 503B?",
  "What is the lead time for PMP-100-SYN?",
  "What is ISA-88 PackML state machine?",
  "Latest FDA guidance on Computer Software Assurance",
];

const SOURCE_DOT_COLORS = ["#1d6fe8", "#10b981", "#8b5cf6", "#f59e0b"];

export function AssistantWorkspace() {
  const searchParams = useSearchParams();
  const initialQueryRan = useRef(false);

  const [mode, setMode] = useState<SearchMode>("hybrid");
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      text: "Hello! I search both your authorized company documents/data (SOPs, GMP/GAMP 5/ISA library, Parts Catalog, Proposal Templates) AND live web search (DuckDuckGo + Wikipedia). Pick a mode above or ask anything below.",
      citations: [],
    },
  ]);
  const [activeCitations, setActiveCitations] = useState<Citation[]>([]);
  const [sourcesSearched, setSourcesSearched] = useState<SourceStatus[]>([
    { name: "Company SOPs & Policies", status: "ready", hits: 0 },
    { name: "Standards Docs (GMP/GAMP/ISA)", status: "ready", hits: 0 },
    { name: "Catalog & Proposal Data", status: "ready", hits: 0 },
    { name: "Live Web Search (DDG + Wiki)", status: "ready", hits: 0 },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ask = useCallback(async (text: string, overrideMode?: SearchMode) => {
    const q = text.trim();
    if (!q) return;
    const useMode = overrideMode || mode;
    setError("");
    setInput("");
    setMessages((prev) => [...prev, { id: `u-${Date.now()}`, role: "user", text: q, mode: useMode }]);
    setBusy(true);
    try {
      const res = await apiFetch<{
        answer: string;
        company_answer?: string;
        web_answer?: string;
        citations: Citation[];
        sources_searched: SourceStatus[];
        web_status?: string;
      }>("/tools/assistant-ui/api/ask", {
        method: "POST",
        body: JSON.stringify({ question: q, mode: useMode }),
      });
      const cites = res.citations || [];
      setActiveCitations(cites);
      if (res.sources_searched) setSourcesSearched(res.sources_searched);
      setMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          mode: useMode,
          text: res.answer,
          company_answer: res.company_answer,
          web_answer: res.web_answer,
          citations: cites,
          web_status: res.web_status,
        },
      ]);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unable to reach assistant.");
    } finally {
      setBusy(false);
    }
  }, [mode]);

  useEffect(() => {
    const qParam = searchParams?.get("q")?.trim();
    if (qParam && !initialQueryRan.current) {
      initialQueryRan.current = true;
      void ask(qParam, "hybrid");
    }
  }, [searchParams, ask]);

  const companyCites = activeCitations.filter((c) => c.source_type !== "web");
  const webCites = activeCitations.filter((c) => c.source_type === "web");

  return (
    <div>
      <div className="page-header">
        <div>
          <h1>AI Engineering Assistant</h1>
          <p>Answers powered by authorized company documents, structured app data, and optional live web search.</p>
        </div>
        <div className="row" style={{ gap: 6 }}>
          {(["hybrid", "company", "web"] as SearchMode[]).map((m) => (
            <button
              key={m}
              className={`chip ${mode === m ? "active" : ""}`}
              onClick={() => setMode(m)}
              title={m === "hybrid" ? "Search company docs + live web" : m === "company" ? "Search internal company data only" : "Search public web only"}
            >
              {m === "hybrid" ? "Hybrid (Company + Web)" : m === "company" ? "Company Only" : "Web Only"}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="grid grid-chat">
        {/* Conversation Panel */}
        <div className="card chat-panel" style={{ marginBottom: 0 }}>
          <div className="chat-messages">
            {messages.map((m) => (
              <div key={m.id} className={`msg ${m.role === "user" ? "msg-user" : "msg-bot"}`}>
                {m.role === "assistant" && (
                  <div className="row between" style={{ gap: 8, marginBottom: 6 }}>
                    <span className="row" style={{ gap: 6, fontSize: 11.5, fontWeight: 700, color: "var(--route-fg)" }}>
                      <IconSpark size={13} /> Engineering Assistant
                    </span>
                    {m.mode && (
                      <span className={`badge ${m.mode === "hybrid" ? "badge-info" : m.mode === "company" ? "badge-ok" : "badge-warn"}`}>
                        {m.mode === "hybrid" ? "Company + Web" : m.mode === "company" ? "Company Only" : "Web Only"}
                      </span>
                    )}
                  </div>
                )}

                {m.role === "assistant" && (m.company_answer || m.web_answer) ? (
                  <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
                    {m.company_answer && (
                      <div style={{ padding: 10, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                        <div style={{ fontSize: 11, fontWeight: 700, color: "var(--success-fg)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: 4 }}>
                          <IconShield size={11} /> Company Sources
                        </div>
                        <div style={{ fontSize: 13.5 }}>{m.company_answer}</div>
                      </div>
                    )}
                    {m.web_answer && (
                      <div style={{ padding: 10, borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                        <div style={{ fontSize: 11, fontWeight: 700, color: "var(--warn-fg)", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: 4 }}>
                          <IconSearch size={11} /> Live Web Search
                        </div>
                        <div style={{ fontSize: 13.5 }}>{m.web_answer}</div>
                      </div>
                    )}
                  </div>
                ) : (
                  <div style={{ whiteSpace: "pre-wrap" }}>{m.text}</div>
                )}

                {m.citations && m.citations.length > 0 && (
                  <div className="row" style={{ marginTop: 8, gap: 6 }}>
                    {m.citations.slice(0, 6).map((c) => (
                      <span key={c.doc_id} className={`badge ${c.source_type === "web" ? "badge-warn" : "badge-info"}`}>
                        {c.doc_id}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
            {busy && (
              <div className="msg msg-bot" style={{ color: "var(--text-muted)" }}>
                Searching {mode === "company" ? "company documents & data" : mode === "web" ? "live web sources" : "company documents, app data & live web"}…
              </div>
            )}
          </div>

          <div style={{ padding: "10px 16px 4px", background: "var(--surface)", borderTop: "1px solid var(--border)" }}>
            <div className="row" style={{ gap: 6, marginBottom: 4 }}>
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
              placeholder="Ask anything — company SOPs, parts, proposals, GMP/GAMP 5, or live web search…"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={busy}
            />
            <button type="submit" className="btn btn-primary" disabled={busy || !input.trim()}>
              <IconSend /> Send
            </button>
          </form>
        </div>

        {/* Right Panel: Sources Searched + Citations */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          <div className="card" style={{ marginBottom: 0 }}>
            <div className="card-title">
              <span>Sources Searched</span>
              <span className="badge badge-ok">{mode.toUpperCase()}</span>
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              {sourcesSearched.map((src, idx) => (
                <div key={src.name} className="row between" style={{ padding: "8px 10px", borderRadius: 8, background: "var(--surface-alt)", border: "1px solid var(--border)" }}>
                  <span className="row" style={{ gap: 8, fontSize: 12.5, fontWeight: 600 }}>
                    <span style={{ width: 10, height: 10, borderRadius: 999, background: SOURCE_DOT_COLORS[idx % SOURCE_DOT_COLORS.length], flexShrink: 0 }} />
                    {src.name}
                  </span>
                  <span className={`badge ${src.status === "disabled" ? "" : src.status === "unavailable" || src.status === "blocked_sensitive" ? "badge-deny" : src.hits > 0 ? "badge-ok" : "badge-info"}`}>
                    {src.status === "disabled" ? "Off" : src.status === "blocked_sensitive" ? "Blocked" : src.status === "unavailable" ? "Offline" : src.status === "ready" ? "Ready" : `${src.hits} hit${src.hits === 1 ? "" : "s"}`}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div className="card" style={{ marginBottom: 0, maxHeight: 480, overflowY: "auto" }}>
            <div className="card-title">
              <span>Citations &amp; Links</span>
              <span className="badge badge-info">{activeCitations.length}</span>
            </div>
            {activeCitations.length === 0 ? (
              <p style={{ fontSize: 13, color: "var(--text-muted)", margin: 0 }}>
                Ask a question to inspect exact company quotes and clickable web search references here.
              </p>
            ) : (
              <>
                {companyCites.map((c) => (
                  <div key={c.doc_id} className="citation-card">
                    <div className="row between" style={{ marginBottom: 4 }}>
                      <span className="mono" style={{ fontWeight: 700, color: "var(--route-fg)" }}>{c.doc_id}</span>
                      <span className="badge badge-ok">{c.source_type === "company_data" ? "App Data" : "Company Doc"}</span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 4 }}>{c.title}</div>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)", fontStyle: "italic" }}>“{c.quote}”</div>
                    {c.url && c.url.startsWith("/") && (
                      <div style={{ marginTop: 6 }}>
                        <Link href={c.url} style={{ fontSize: 12, fontWeight: 600 }}>Open in Hub →</Link>
                      </div>
                    )}
                  </div>
                ))}
                {webCites.map((c) => (
                  <div key={c.doc_id} className="citation-card">
                    <div className="row between" style={{ marginBottom: 4 }}>
                      <span className="mono" style={{ fontWeight: 700, color: "var(--warn-fg)" }}>{c.provider || "Web"}</span>
                      <span className="badge badge-warn">Web Search</span>
                    </div>
                    <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 4 }}>
                      {c.url && (c.url.startsWith("https://") || c.url.startsWith("http://")) ? (
                        <a href={c.url} target="_blank" rel="noopener noreferrer">{c.title} ↗</a>
                      ) : (
                        c.title
                      )}
                    </div>
                    <div style={{ fontSize: 12, color: "var(--text-secondary)" }}>{c.quote}</div>
                  </div>
                ))}
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
