"""Engineering Proposal & Estimator engine (WBS norms, Staff Loading, RFQ pricing, RLS store)."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import uuid
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Callable

DEFAULT_RATE_CARD: dict[str, str] = {
    "Principal Engineer": "215.00",
    "Senior Process/Controls": "175.00",
    "Project Engineer": "145.00",
    "CAD / Designer": "110.00",
    "QA / CSV Specialist": "160.00",
    "Project Manager": "185.00",
}

PROPOSAL_TEMPLATES: dict[str, dict[str, Any]] = {
    "biopharma_cooling": {
        "template_key": "biopharma_cooling",
        "label": "Biopharma Cooling-Loop Retrofit",
        "discipline": "Process & Mechanical",
        "default_weeks": 12,
        "scope_summary": "Complete engineering, vendor equipment pricing, FAT/SAT verification, and commissioning support for Cooling-Loop-A dual-seal pump retrofit.",
        "wbs_phases": [
            {"phase_code": "1.0", "phase_name": "Basis of Design & Site Walkdown", "role": "Senior Process/Controls", "hours": "40", "norm_units": "1", "norm_rate_hrs": "40"},
            {"phase_code": "2.0", "phase_name": "Detailed Piping & Instrumentation Design", "role": "CAD / Designer", "hours": "68", "norm_units": "17", "norm_rate_hrs": "4"},
            {"phase_code": "3.0", "phase_name": "Vendor RFQ, Bid Tab & Procurement Support", "role": "Project Engineer", "hours": "32", "norm_units": "4", "norm_rate_hrs": "8"},
            {"phase_code": "4.0", "phase_name": "FAT Protocol, QA & Commissioning Support", "role": "QA / CSV Specialist", "hours": "48", "norm_units": "6", "norm_rate_hrs": "8"},
            {"phase_code": "5.0", "phase_name": "Project Management & Client Governance", "role": "Project Manager", "hours": "28", "norm_units": "1", "norm_rate_hrs": "28"},
        ],
        "equipment_items": [
            {"code": "PMP-100-SYN", "description": "Centrifugal Pump Assembly (ISO-5199)", "qty": "1", "unit_cost": "18500.00", "vendor": "FlowCore", "vendor_status": "Quoted", "lead_days": 42, "markup_pct": "12"},
            {"code": "SEAL-512-SYN", "description": "Dual Mechanical Seal Kit (API-682)", "qty": "2", "unit_cost": "4200.00", "vendor": "SealTech", "vendor_status": "Approved", "lead_days": 21, "markup_pct": "10"},
            {"code": "VLV-204-SYN", "description": "Control Globe Valve 2in (ASME-B16.34)", "qty": "3", "unit_cost": "2650.00", "vendor": "ValveWorks", "vendor_status": "Budgetary", "lead_days": 28, "markup_pct": "10"},
        ],
        "assumptions": [
            "Site access and LOTO permits provided by client during scheduled shutdown.",
            "Existing electrical MCC feeder capacity is adequate for upgraded pump motor.",
            "Vendor budgetary quotes valid for 30 days pending final PO.",
        ],
        "exclusions": [
            "Civil concrete foundation demolition or structural steel reinforcement.",
            "Sales/VAT taxes, import duties, and client utility shutdown downtime.",
            "Asbestos/hazmat remediation if encountered during walkdown.",
        ],
    },
    "plc_automation": {
        "template_key": "plc_automation",
        "label": "Skid Automation & PLC Upgrade",
        "discipline": "Controls & Automation",
        "default_weeks": 10,
        "scope_summary": "Control panel modernization, redundant PLC I/O migration, SCADA screen updates, GAMP 5 validation package, and site cutover.",
        "wbs_phases": [
            {"phase_code": "1.0", "phase_name": "URS / FRS Control Specification", "role": "Principal Engineer", "hours": "32", "norm_units": "1", "norm_rate_hrs": "32"},
            {"phase_code": "2.0", "phase_name": "PLC Code & SCADA Engineering", "role": "Senior Process/Controls", "hours": "96", "norm_units": "24", "norm_rate_hrs": "4"},
            {"phase_code": "3.0", "phase_name": "Panel BOM & I/O Schematics", "role": "CAD / Designer", "hours": "44", "norm_units": "11", "norm_rate_hrs": "4"},
            {"phase_code": "4.0", "phase_name": "FAT Checksheets & GAMP 5 Validation", "role": "QA / CSV Specialist", "hours": "52", "norm_units": "13", "norm_rate_hrs": "4"},
            {"phase_code": "5.0", "phase_name": "Project Controls & Cutover Lead", "role": "Project Manager", "hours": "24", "norm_units": "1", "norm_rate_hrs": "24"},
        ],
        "equipment_items": [
            {"code": "PLC-609-SYN", "description": "Redundant I/O Rack Module (IEC-61131)", "qty": "2", "unit_cost": "6800.00", "vendor": "AutoSys", "vendor_status": "Quoted", "lead_days": 35, "markup_pct": "12"},
            {"code": "SNS-401-SYN", "description": "RTD Temperature Probe (IEC-60751)", "qty": "8", "unit_cost": "480.00", "vendor": "SenseCorp", "vendor_status": "Approved", "lead_days": 14, "markup_pct": "8"},
        ],
        "assumptions": [
            "Existing field wiring passes continuity check prior to loop test.",
            "Control room network VLAN provisioned by client IT before FAT.",
        ],
        "exclusions": [
            "Field instrument replacement beyond listed RTD probes.",
            "Enterprise MES/ERP integration licenses.",
        ],
    },
    "utility_expansion": {
        "template_key": "utility_expansion",
        "label": "Facility Heat-Recovery Expansion",
        "discipline": "Thermal & Utilities",
        "default_weeks": 16,
        "scope_summary": "Preliminary engineering, heat exchanger sizing, RFQ package, energy balance study, and construction bid support.",
        "wbs_phases": [
            {"phase_code": "1.0", "phase_name": "Thermal Model & Energy Balance", "role": "Principal Engineer", "hours": "48", "norm_units": "1", "norm_rate_hrs": "48"},
            {"phase_code": "2.0", "phase_name": "Exchanger & Header Layout", "role": "Project Engineer", "hours": "64", "norm_units": "8", "norm_rate_hrs": "8"},
            {"phase_code": "3.0", "phase_name": "Vendor Pricing & Bid Evaluation", "role": "Project Engineer", "hours": "36", "norm_units": "3", "norm_rate_hrs": "12"},
            {"phase_code": "4.0", "phase_name": "QA Review & Closeout Dossier", "role": "QA / CSV Specialist", "hours": "28", "norm_units": "1", "norm_rate_hrs": "28"},
        ],
        "equipment_items": [
            {"code": "HX-310-SYN", "description": "Shell-and-Tube Exchanger (TEMA-R)", "qty": "1", "unit_cost": "42000.00", "vendor": "ThermFlow", "vendor_status": "RFQ Pending", "lead_days": 75, "markup_pct": "10"},
        ],
        "assumptions": [
            "Thermal load profile provided by client represents peak seasonal demand.",
        ],
        "exclusions": [
            "Crane rigging and weekend premium installation labor.",
            "Municipal permitting fees.",
        ],
    },
}


def _d(raw: Any, label: str = "value") -> Decimal:
    try:
        v = Decimal(str(raw if raw not in (None, "") else "0"))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid number for {label}.") from exc
    if not v.is_finite() or v < Decimal("0"):
        raise ValueError(f"{label} must be non-negative.")
    return v


def _q2(v: Decimal) -> Decimal:
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_proposal(payload: dict[str, Any]) -> dict[str, Any]:
    """Compute exact server-side Decimal proposal totals across WBS & equipment."""
    method = str(payload.get("pricing_method", "staff_loading"))
    if method not in ("wbs_norms", "staff_loading"):
        method = "staff_loading"

    rate_card = {**DEFAULT_RATE_CARD, **(payload.get("rate_card") or {})}
    contingency_pct = min(_d(payload.get("contingency_pct", "10"), "contingency_pct"), Decimal("100"))
    target_margin_pct = min(_d(payload.get("target_margin_pct", "22"), "target_margin_pct"), Decimal("85"))
    freight_pct = min(_d(payload.get("freight_pct", "4"), "freight_pct"), Decimal("50"))

    wbs_breakdown = []
    total_hours = Decimal("0")
    labor_total = Decimal("0.00")
    for idx, p in enumerate(payload.get("wbs_phases") or []):
        role = str(p.get("role", "Project Engineer"))
        rate = _d(p.get("rate") or rate_card.get(role, "145.00"), f"wbs[{idx}].rate")
        if method == "wbs_norms":
            units = _d(p.get("norm_units", 0), f"wbs[{idx}].norm_units")
            norm_hrs = _d(p.get("norm_rate_hrs", 0), f"wbs[{idx}].norm_rate_hrs")
            hours = _q2(units * norm_hrs)
        else:
            hours = _q2(_d(p.get("hours", 0), f"wbs[{idx}].hours"))
        cost = _q2(hours * rate)
        total_hours += hours
        labor_total += cost
        wbs_breakdown.append(
            {
                "phase_code": str(p.get("phase_code") or f"{idx+1}.0"),
                "phase_name": str(p.get("phase_name") or f"Phase {idx+1}"),
                "role": role,
                "hours": str(hours),
                "rate": str(_q2(rate)),
                "cost": str(cost),
            }
        )

    eq_breakdown = []
    eq_subtotal = Decimal("0.00")
    max_lead = 0
    for idx, it in enumerate(payload.get("equipment_items") or []):
        qty = _d(it.get("qty", 0), f"eq[{idx}].qty")
        uc = _d(it.get("unit_cost", 0), f"eq[{idx}].unit_cost")
        markup = min(_d(it.get("markup_pct", 0), f"eq[{idx}].markup_pct"), Decimal("200"))
        lead = int(_d(it.get("lead_days", 0), f"eq[{idx}].lead_days"))
        max_lead = max(max_lead, lead)
        base = _q2(qty * uc)
        line_total = _q2(base * (Decimal("1") + markup / Decimal("100")))
        eq_subtotal += line_total
        eq_breakdown.append(
            {
                "code": str(it.get("code") or f"EQ-{idx+1}"),
                "description": str(it.get("description") or ""),
                "vendor": str(it.get("vendor") or "TBD"),
                "vendor_status": str(it.get("vendor_status") or "Budgetary"),
                "qty": str(qty),
                "unit_cost": str(_q2(uc)),
                "markup_pct": str(markup),
                "lead_days": lead,
                "line_total": str(line_total),
            }
        )

    freight_amount = _q2(eq_subtotal * freight_pct / Decimal("100"))
    equipment_total = _q2(eq_subtotal + freight_amount)
    base_cost = _q2(labor_total + equipment_total)
    contingency_amount = _q2(base_cost * contingency_pct / Decimal("100"))
    direct_cost = _q2(base_cost + contingency_amount)

    # Gross margin pricing: sell = cost / (1 - margin%)
    denom = Decimal("1") - (target_margin_pct / Decimal("100"))
    sell_price = _q2(direct_cost / denom) if denom > 0 else direct_cost
    gross_profit = _q2(sell_price - direct_cost)
    blended_rate = _q2(labor_total / total_hours) if total_hours > 0 else Decimal("0.00")
    est_weeks = max(4, (max_lead // 7) + 4) if max_lead > 0 else max(4, int(total_hours // 32) + 2)

    return {
        "pricing_method": method,
        "currency": str(payload.get("currency", "USD")),
        "total_hours": str(_q2(total_hours)),
        "blended_rate": str(blended_rate),
        "labor_total": str(_q2(labor_total)),
        "equipment_subtotal": str(_q2(eq_subtotal)),
        "freight_pct": str(freight_pct),
        "freight_amount": str(freight_amount),
        "equipment_total": str(equipment_total),
        "contingency_pct": str(contingency_pct),
        "contingency_amount": str(contingency_amount),
        "direct_cost": str(direct_cost),
        "target_margin_pct": str(target_margin_pct),
        "gross_profit": str(gross_profit),
        "sell_price": str(sell_price),
        "max_lead_days": max_lead,
        "estimated_weeks": est_weeks,
        "wbs_breakdown": wbs_breakdown,
        "equipment_breakdown": eq_breakdown,
        "synthetic": True,
    }


def export_proposal_csv_safe(proposal: dict[str, Any], calc: dict[str, Any]) -> str:
    def safe(v: Any) -> str:
        s = "" if v is None else str(v)
        return ("'" + s) if s and s[0] in ("=", "+", "-", "@", "\t", "\r") else s

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["section", "code", "description", "role_or_vendor", "qty_or_hours", "rate_or_unit_cost", "total"])
    for p in calc.get("wbs_breakdown", []):
        w.writerow(["WBS", safe(p["phase_code"]), safe(p["phase_name"]), safe(p["role"]), safe(p["hours"]), safe(p["rate"]), safe(p["cost"])])
    for e in calc.get("equipment_breakdown", []):
        w.writerow(["EQUIPMENT", safe(e["code"]), safe(e["description"]), safe(e["vendor"]), safe(e["qty"]), safe(e["unit_cost"]), safe(e["line_total"])])
    w.writerow(["SUMMARY", safe(proposal.get("proposal_code")), "Freight & Handling", "", "", safe(calc["freight_pct"]) + "%", safe(calc["freight_amount"])])
    w.writerow(["SUMMARY", safe(proposal.get("proposal_code")), "Risk Contingency", "", "", safe(calc["contingency_pct"]) + "%", safe(calc["contingency_amount"])])
    w.writerow(["SUMMARY", safe(proposal.get("proposal_code")), "Direct Cost Basis", "", "", "", safe(calc["direct_cost"])])
    w.writerow(["SUMMARY", safe(proposal.get("proposal_code")), "Target Gross Profit", "", "", safe(calc["target_margin_pct"]) + "%", safe(calc["gross_profit"])])
    w.writerow(["SUMMARY", safe(proposal.get("proposal_code")), "FINAL CLIENT SELL PRICE", "", "", "", safe(calc["sell_price"])])
    return buf.getvalue()


class PostgresProposalStore:
    """Owner-only FORCE-RLS-backed engineering proposal store (ewp_runtime)."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def save_proposal(
        self, payload: dict[str, Any], calc: dict[str, Any], *, actor_user_id: str, actor_role: str
    ) -> dict[str, Any]:
        pid = str(uuid.uuid4())
        code = str(payload.get("proposal_code") or f"PROP-{uuid.uuid4().hex[:6].upper()}").strip()[:40]
        client = str(payload.get("client_name") or "Unnamed Client").strip()[:140]
        title = str(payload.get("project_title") or "Untitled Proposal").strip()[:180]
        rev = max(1, int(payload.get("revision") or 1))
        status = str(payload.get("status") or "draft")
        if status not in ("draft", "ready_for_review", "client_issued", "won", "archived"):
            status = "draft"
        canonical = json.dumps({"payload": payload, "calc": calc}, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO estimator.proposals
                      (proposal_id, owner_user_id, proposal_code, revision, client_name, project_title,
                       template_key, pricing_method, status, currency, labor_total, equipment_total,
                       direct_cost, contingency_amount, gross_profit, sell_price, target_margin_pct,
                       payload_json, content_sha256, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, true)
                    RETURNING proposal_id, proposal_code, revision, client_name, project_title, template_key,
                              pricing_method, status, currency, labor_total, equipment_total, direct_cost,
                              contingency_amount, gross_profit, sell_price, target_margin_pct, payload_json,
                              content_sha256, updated_at
                    """,
                    (
                        pid, actor_user_id, code, rev, client, title,
                        str(payload.get("template_key") or "custom"),
                        calc["pricing_method"], status, calc["currency"],
                        calc["labor_total"], calc["equipment_total"], calc["direct_cost"],
                        calc["contingency_amount"], calc["gross_profit"], calc["sell_price"],
                        calc["target_margin_pct"], json.dumps(payload), digest,
                    ),
                )
                r = cur.fetchone()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self._row(r)

    def list_proposals(self, *, actor_user_id: str, actor_role: str, limit: int = 30) -> list[dict[str, Any]]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT proposal_id, proposal_code, revision, client_name, project_title, template_key,
                           pricing_method, status, currency, labor_total, equipment_total, direct_cost,
                           contingency_amount, gross_profit, sell_price, target_margin_pct, payload_json,
                           content_sha256, updated_at
                    FROM estimator.proposals
                    ORDER BY updated_at DESC
                    LIMIT %s
                    """,
                    (max(1, min(int(limit), 100)),),
                )
                rows = cur.fetchall()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return [self._row(r) for r in rows]

    @staticmethod
    def _row(r: Any) -> dict[str, Any]:
        payload = r[16] if isinstance(r[16], dict) else json.loads(r[16] or "{}")
        return {
            "proposal_id": str(r[0]),
            "proposal_code": r[1],
            "revision": int(r[2]),
            "client_name": r[3],
            "project_title": r[4],
            "template_key": r[5],
            "pricing_method": r[6],
            "status": r[7],
            "currency": r[8],
            "labor_total": str(r[9]),
            "equipment_total": str(r[10]),
            "direct_cost": str(r[11]),
            "contingency_amount": str(r[12]),
            "gross_profit": str(r[13]),
            "sell_price": str(r[14]),
            "target_margin_pct": str(r[15]),
            "payload_json": payload,
            "content_sha256": r[17],
            "updated_at": r[18].isoformat() if hasattr(r[18], "isoformat") else str(r[18]),
            "synthetic": True,
        }
