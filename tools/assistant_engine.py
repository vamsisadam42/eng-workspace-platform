"""Hybrid AI Assistant engine: ACL-filtered Company Docs + App Data + Live Web Search.

Pure Python stdlib only. Plain-text sanitized outputs, safe http/https URLs only,
and strict timeouts so offline/air-gapped environments degrade gracefully.
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from typing import Any, Callable

from tools.domain import SYNTHETIC_CATALOG_ITEMS
from tools.proposal_engine import PROPOSAL_TEMPLATES
from tools.standards_engine import ISO_CLEANROOM_LIMITS

_USER_AGENT = "EWP-Hub-Assistant/3.3 (+https://github.com/vamsisadam42/eng-workspace-platform)"
_SECRET_QUERY_RE = re.compile(r"(password|secret|api[_-]?key|token|bearer\s+[a-z0-9._-]+|sk-[a-z0-9]{10,})", re.IGNORECASE)


def _strip_html(raw: str) -> str:
    txt = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    return re.sub(r"\s+", " ", txt).strip()


def _safe_http_url(raw_url: str) -> str:
    u = (raw_url or "").strip()
    # Unwrap DuckDuckGo redirect links if present (/l/?uddg=https%3A%2F%2F...)
    if u.startswith("//"):
        u = "https:" + u
    if "uddg=" in u:
        parsed = urllib.parse.urlparse(u)
        qs = urllib.parse.parse_qs(parsed.query)
        if qs.get("uddg"):
            u = urllib.parse.unquote(qs["uddg"][0])
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return u[:500]


def _query_terms(text: str) -> list[str]:
    stop = {"the", "and", "for", "with", "that", "this", "what", "when", "where", "how", "who", "are", "was", "from", "about", "can", "you", "does", "show", "find", "give", "tell", "me", "my", "our", "into"}
    return [t for t in re.findall(r"[a-z0-9_-]{2,}", (text or "").lower()) if t not in stop]


# ---------------------------------------------------------------------------
# 1. Company Structured Data Search (Catalog, Proposal Templates, ISO Limits)
# ---------------------------------------------------------------------------
def search_company_data(question: str, *, limit: int = 4) -> list[dict[str, Any]]:
    terms = _query_terms(question)
    if not terms:
        return []
    hits: list[tuple[int, dict[str, Any]]] = []

    for item in SYNTHETIC_CATALOG_ITEMS:
        hay = f"{item['code']} {item['name']} {item['category']} {item['spec']} lead time".lower()
        score = sum(hay.count(t) for t in terms)
        if score > 0:
            hits.append((
                score + (2 if item["code"].lower() in question.lower() else 0),
                {
                    "doc_id": item["code"],
                    "source_type": "company_data",
                    "title": f"Parts Catalog: {item['name']}",
                    "quote": f"{item['code']} ({item['category']}, standard {item['spec']}) — typical lead time {item['lead_days']} days.",
                    "url": "/tools/catalog-sample",
                },
            ))

    for tpl in PROPOSAL_TEMPLATES.values():
        hay = f"{tpl['template_key']} {tpl['label']} {tpl['discipline']} {tpl['scope_summary']} proposal template".lower()
        score = sum(hay.count(t) for t in terms)
        if score > 0:
            hits.append((
                score,
                {
                    "doc_id": f"TPL-{tpl['template_key'].upper()[:10]}",
                    "source_type": "company_data",
                    "title": f"Proposal Template: {tpl['label']}",
                    "quote": f"{tpl['discipline']} template ({tpl['default_weeks']} weeks default): {tpl['scope_summary']}",
                    "url": "/tools/cost-estimator",
                },
            ))

    for row in ISO_CLEANROOM_LIMITS:
        hay = f"{row['iso_class']} {row['legacy_class']} cleanroom particle hepa {row['typical_use']}".lower()
        score = sum(hay.count(t) for t in terms)
        if score > 0:
            hits.append((
                score,
                {
                    "doc_id": row["iso_class"].replace(" ", "-"),
                    "source_type": "company_data",
                    "title": f"ISO Cleanroom Limit: {row['iso_class']}",
                    "quote": f"{row['iso_class']} ({row['legacy_class']}): max {row['particles_05um_m3']:,} particles/m3 (>=0.5 um), {row['particles_50um_m3']:,} (>=5.0 um). Surrounding: {row['surrounding_min']}",
                    "url": "/tools/compliance-assist",
                },
            ))

    hits.sort(key=lambda x: (-x[0], x[1]["doc_id"]))
    return [h for _, h in hits[:limit]]


# ---------------------------------------------------------------------------
# 2. Safe Live Web Search (DuckDuckGo Lite + Wikipedia JSON API)
# ---------------------------------------------------------------------------
class _DDGLiteParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.results: list[dict[str, str]] = []
        self._in_link = False
        self._in_snippet = False
        self._cur_href = ""
        self._cur_title: list[str] = []
        self._cur_snippet: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        cls = attr_map.get("class", "")
        if tag == "a" and "result-link" in cls:
            self._in_link = True
            self._cur_href = attr_map.get("href", "")
            self._cur_title = []
        elif tag == "td" and "result-snippet" in cls:
            self._in_snippet = True
            self._cur_snippet = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._in_link:
            self._in_link = False
            url = _safe_http_url(self._cur_href)
            title = _strip_html("".join(self._cur_title))
            if url and title:
                self.results.append({"title": title[:140], "url": url, "snippet": ""})
        elif tag == "td" and self._in_snippet:
            self._in_snippet = False
            if self.results and not self.results[-1]["snippet"]:
                self.results[-1]["snippet"] = _strip_html("".join(self._cur_snippet))[:360]

    def handle_data(self, data: str) -> None:
        if self._in_link:
            self._cur_title.append(data)
        elif self._in_snippet:
            self._cur_snippet.append(data)


def _fetch_url_text(url: str, *, timeout: float = 5.0, max_bytes: int = 128 * 1024) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT, "Accept": "text/html,application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(max_bytes).decode("utf-8", errors="replace")


def search_web_duckduckgo(query: str, *, max_results: int = 3, fetch_fn: Callable[[str], str] = _fetch_url_text) -> list[dict[str, Any]]:
    url = "https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote_plus(query)
    raw_html = fetch_fn(url)
    parser = _DDGLiteParser()
    parser.feed(raw_html)
    out = []
    for idx, r in enumerate(parser.results[:max_results], start=1):
        out.append({
            "doc_id": f"WEB-DDG-{idx}",
            "source_type": "web",
            "title": r["title"],
            "quote": r["snippet"] or r["title"],
            "url": r["url"],
            "provider": "DuckDuckGo",
        })
    return out


def search_web_wikipedia(query: str, *, max_results: int = 2, fetch_fn: Callable[[str], str] = _fetch_url_text) -> list[dict[str, Any]]:
    url = (
        "https://en.wikipedia.org/w/api.php?action=query&list=search&format=json"
        f"&srlimit={max_results}&srsearch={urllib.parse.quote_plus(query)}"
    )
    raw_json = fetch_fn(url)
    data = json.loads(raw_json)
    hits = data.get("query", {}).get("search", [])
    out = []
    for idx, item in enumerate(hits[:max_results], start=1):
        title = _strip_html(str(item.get("title", "")))
        snippet = _strip_html(str(item.get("snippet", "")))
        page_url = _safe_http_url("https://en.wikipedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")))
        if title and page_url:
            out.append({
                "doc_id": f"WEB-WIKI-{idx}",
                "source_type": "web",
                "title": f"{title} — Wikipedia",
                "quote": snippet or title,
                "url": page_url,
                "provider": "Wikipedia",
            })
    return out


def search_web_sources(
    query: str,
    *,
    max_results: int = 4,
    fetch_fn: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Query DuckDuckGo Lite and Wikipedia safely. Never leaks internal secrets."""
    q = (query or "").strip()[:240]
    if not q:
        return {"status": "empty", "results": [], "errors": []}
    if _SECRET_QUERY_RE.search(q):
        return {
            "status": "blocked_sensitive",
            "results": [],
            "errors": ["Query appears to contain sensitive/credential keywords; blocked from external web search."],
        }

    fn = fetch_fn or _fetch_url_text
    results: list[dict[str, Any]] = []
    errors: list[str] = []

    try:
        results.extend(search_web_duckduckgo(q, max_results=3, fetch_fn=fn))
    except Exception as exc:
        errors.append(f"DuckDuckGo unavailable: {type(exc).__name__}")

    try:
        results.extend(search_web_wikipedia(q, max_results=2, fetch_fn=fn))
    except Exception as exc:
        errors.append(f"Wikipedia unavailable: {type(exc).__name__}")

    # Deduplicate by URL
    deduped: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for item in results:
        if item["url"] in seen_urls:
            continue
        seen_urls.add(item["url"])
        deduped.append(item)
        if len(deduped) >= max_results:
            break

    status = "searched" if deduped else ("unavailable" if errors else "no_results")
    return {"status": status, "results": deduped, "errors": errors}


# ---------------------------------------------------------------------------
# 3. Unified Hybrid Synthesis
# ---------------------------------------------------------------------------
def _extract_best_sentences(question: str, docs: list[dict[str, Any]], max_sentences: int = 2) -> tuple[str, list[dict[str, Any]]]:
    if not docs:
        return "", []
    terms = set(_query_terms(question))
    scored: list[tuple[int, dict[str, Any], str]] = []
    for doc in docs:
        text = str(doc.get("snippet") or doc.get("quote") or "").strip()
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()] or [text]
        for s in sents:
            low = s.lower()
            sc = sum(1 for t in terms if t in low)
            scored.append((sc, doc, s))
    scored.sort(key=lambda x: (-x[0], str(x[1].get("doc_id", ""))))
    top = [x for x in scored[:max_sentences] if x[0] > 0] or scored[:1]
    answer_text = " ".join(x[2] for x in top)
    citations: list[dict[str, Any]] = []
    seen: set[str] = set()
    for _, doc, s in top:
        did = str(doc.get("doc_id", ""))
        if did not in seen:
            seen.add(did)
            citations.append({
                "doc_id": did,
                "source_type": doc.get("source_type", "company_doc"),
                "title": str(doc.get("title", "")),
                "quote": s,
                "url": doc.get("url", ""),
                "provider": doc.get("provider", "Internal"),
            })
    return answer_text, citations


def build_hybrid_answer(
    question: str,
    *,
    company_docs: list[dict[str, Any]],
    mode: str = "hybrid",
    web_fetch_fn: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    norm_mode = (mode or "hybrid").strip().lower()
    if norm_mode not in ("hybrid", "company", "web"):
        norm_mode = "hybrid"

    use_company = norm_mode in ("hybrid", "company")
    use_web = norm_mode in ("hybrid", "web")

    sop_docs = [
        {**d, "source_type": "company_doc", "url": "/tools/compliance-assist" if d.get("doc_id", "").startswith(("GMP", "GAMP", "ISA")) else "", "provider": "Company Docs"}
        for d in (company_docs if use_company else [])
    ]
    data_docs = search_company_data(question) if use_company else []

    std_hits = sum(1 for d in sop_docs if str(d.get("doc_id", "")).startswith(("GMP", "GAMP", "ISA")))
    general_sop_hits = len(sop_docs) - std_hits

    company_answer = ""
    company_cites: list[dict[str, Any]] = []
    if use_company and (sop_docs or data_docs):
        company_answer, company_cites = _extract_best_sentences(question, sop_docs + data_docs, max_sentences=2)

    web_res: dict[str, Any] = {"status": "disabled", "results": [], "errors": []}
    web_answer = ""
    web_cites: list[dict[str, Any]] = []
    if use_web:
        web_res = search_web_sources(question, max_results=4, fetch_fn=web_fetch_fn)
        if web_res["results"]:
            web_answer = " ".join(
                f"{r['title']}: {r['quote']}" for r in web_res["results"][:2]
            )
            web_cites = [
                {
                    "doc_id": r["doc_id"],
                    "source_type": "web",
                    "title": r["title"],
                    "quote": r["quote"],
                    "url": r["url"],
                    "provider": r.get("provider", "Web"),
                }
                for r in web_res["results"]
            ]

    # Compose combined answer cleanly prioritizing Company Data first
    parts: list[str] = []
    if company_answer:
        parts.append(f"From Company Sources: {company_answer}")
    if web_answer:
        parts.append(f"From Live Web Search: {web_answer}")
    if not parts:
        if web_res["status"] == "blocked_sensitive":
            final_answer = "No matching authorized company documents found. External web search was blocked because your query appears to contain sensitive/credential keywords."
        elif web_res["status"] == "unavailable":
            final_answer = "No matching authorized company documents found, and live web search is currently unreachable from this network."
        else:
            final_answer = "No matching results found in authorized company sources or live web search."
    else:
        final_answer = "\n\n".join(parts)

    # Also include additional non-selected SOP/Data docs as secondary citations (up to 3)
    seen_ids = {c["doc_id"] for c in company_cites}
    for extra in (sop_docs + data_docs)[:3]:
        did = str(extra.get("doc_id", ""))
        if did and did not in seen_ids:
            seen_ids.add(did)
            company_cites.append({
                "doc_id": did,
                "source_type": extra.get("source_type", "company_doc"),
                "title": str(extra.get("title", "")),
                "quote": str(extra.get("snippet") or extra.get("quote") or ""),
                "url": str(extra.get("url", "")),
                "provider": str(extra.get("provider", "Company Docs")),
            })

    sources_searched = [
        {"name": "Company SOPs & Policies", "status": "searched" if use_company else "disabled", "hits": general_sop_hits},
        {"name": "Standards Docs (GMP/GAMP/ISA)", "status": "searched" if use_company else "disabled", "hits": std_hits},
        {"name": "Catalog & Proposal Data", "status": "searched" if use_company else "disabled", "hits": len(data_docs)},
        {"name": "Live Web Search (DDG + Wiki)", "status": web_res["status"], "hits": len(web_res["results"])},
    ]

    return {
        "question": question,
        "mode": norm_mode,
        "answer": final_answer,
        "company_answer": company_answer,
        "web_answer": web_answer,
        "citations": company_cites + web_cites,
        "sources_searched": sources_searched,
        "web_status": web_res["status"],
        "web_errors": web_res["errors"],
        "synthetic": False,
    }
