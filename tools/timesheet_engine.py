"""Timesheet & Utilization Analytics engine (Replicon CSV import, USA/AUS billed vs overhead, FORCE RLS)."""

from __future__ import annotations

import csv
import hashlib
import io
import re
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any, Callable

VALID_CATEGORIES = {
    "billable_usa",
    "billable_aus",
    "overhead_admin",
    "overhead_presales",
    "overhead_training",
    "pto_leave",
}

CATEGORY_LABELS: dict[str, str] = {
    "billable_usa": "USA Billed",
    "billable_aus": "AUS Billed",
    "overhead_presales": "Pre-Sales / Proposals",
    "overhead_training": "Training & Certs",
    "overhead_admin": "Internal Admin",
    "pto_leave": "PTO / Leave",
}

BILLABLE_CATEGORIES = {"billable_usa", "billable_aus"}
OVERHEAD_CATEGORIES = {"overhead_presales", "overhead_training", "overhead_admin"}

# Synthetic 4-week Replicon-style dataset (USA & AUS engineering teams)
SAMPLE_TIMESHEET_ROWS: list[dict[str, Any]] = [
    # Week 1: 2026-11-30
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-11-30", "project_code": "US-BIO-104", "project_name": "Biopharma Cooling Retrofit", "task_name": "P&ID & Pump Design", "billable": "yes", "hours": "32.00", "bill_rate": "175.00"},
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-11-30", "project_code": "INT-PROP", "project_name": "Internal Proposals", "task_name": "Bid Estimate & RFQ", "billable": "no", "hours": "6.00", "bill_rate": "0.00"},
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-11-30", "project_code": "INT-ADMIN", "project_name": "Internal Admin", "task_name": "Team Standup & Email", "billable": "no", "hours": "2.00", "bill_rate": "0.00"},
    {"employee_name": "Liam Carter", "employee_region": "AUS", "week_start": "2026-11-30", "project_code": "AU-PLC-201", "project_name": "Melbourne Skid PLC Upgrade", "task_name": "PackML Logic & FAT", "billable": "yes", "hours": "34.00", "bill_rate": "165.00"},
    {"employee_name": "Liam Carter", "employee_region": "AUS", "week_start": "2026-11-30", "project_code": "INT-TRN", "project_name": "Internal Training", "task_name": "GAMP 5 2nd Ed Workshop", "billable": "no", "hours": "6.00", "bill_rate": "0.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-11-30", "project_code": "US-VAL-305", "project_name": "Sterile Line CSV Validation", "task_name": "IQ/OQ Protocol Authoring", "billable": "yes", "hours": "36.00", "bill_rate": "160.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-11-30", "project_code": "INT-ADMIN", "project_name": "Internal Admin", "task_name": "QA Weekly Sync", "billable": "no", "hours": "4.00", "bill_rate": "0.00"},
    {"employee_name": "Chloe Evans", "employee_region": "AUS", "week_start": "2026-11-30", "project_code": "AU-MES-410", "project_name": "Sydney ISA-95 Integration", "task_name": "B2M Schema Mapping", "billable": "yes", "hours": "24.00", "bill_rate": "185.00"},
    {"employee_name": "Chloe Evans", "employee_region": "AUS", "week_start": "2026-11-30", "project_code": "INT-PTO", "project_name": "Time Off", "task_name": "Annual Leave", "billable": "no", "hours": "16.00", "bill_rate": "0.00"},

    # Week 2: 2026-12-07
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-12-07", "project_code": "US-BIO-104", "project_name": "Biopharma Cooling Retrofit", "task_name": "Piping Isometrics & RFQ", "billable": "yes", "hours": "38.00", "bill_rate": "175.00"},
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-12-07", "project_code": "INT-ADMIN", "project_name": "Internal Admin", "task_name": "Timesheet & Ops Sync", "billable": "no", "hours": "4.00", "bill_rate": "0.00"},
    {"employee_name": "Liam Carter", "employee_region": "AUS", "week_start": "2026-12-07", "project_code": "AU-PLC-201", "project_name": "Melbourne Skid PLC Upgrade", "task_name": "SAT Site Commissioning", "billable": "yes", "hours": "40.00", "bill_rate": "165.00"},
    {"employee_name": "Liam Carter", "employee_region": "AUS", "week_start": "2026-12-07", "project_code": "US-BIO-104", "project_name": "Biopharma Cooling Retrofit", "task_name": "Remote Controls Support", "billable": "yes", "hours": "6.00", "bill_rate": "175.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-12-07", "project_code": "US-VAL-305", "project_name": "Sterile Line CSV Validation", "task_name": "OQ Execution & RTM", "billable": "yes", "hours": "30.00", "bill_rate": "160.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-12-07", "project_code": "INT-PROP", "project_name": "Internal Proposals", "task_name": "Client Validation Proposal", "billable": "no", "hours": "10.00", "bill_rate": "0.00"},
    {"employee_name": "Chloe Evans", "employee_region": "AUS", "week_start": "2026-12-07", "project_code": "AU-MES-410", "project_name": "Sydney ISA-95 Integration", "task_name": "ERP-MES Order Testing", "billable": "yes", "hours": "32.00", "bill_rate": "185.00"},
    {"employee_name": "Chloe Evans", "employee_region": "AUS", "week_start": "2026-12-07", "project_code": "INT-TRN", "project_name": "Internal Training", "task_name": "ISA-88 Batch Refresher", "billable": "no", "hours": "8.00", "bill_rate": "0.00"},

    # Week 3: 2026-12-14
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-12-14", "project_code": "US-BIO-104", "project_name": "Biopharma Cooling Retrofit", "task_name": "FAT Checksheet Review", "billable": "yes", "hours": "28.00", "bill_rate": "175.00"},
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-12-14", "project_code": "INT-PTO", "project_name": "Time Off", "task_name": "Personal Leave", "billable": "no", "hours": "8.00", "bill_rate": "0.00"},
    {"employee_name": "Alex Morgan", "employee_region": "USA", "week_start": "2026-12-14", "project_code": "INT-ADMIN", "project_name": "Internal Admin", "task_name": "General Overhead", "billable": "no", "hours": "4.00", "bill_rate": "0.00"},
    {"employee_name": "Liam Carter", "employee_region": "AUS", "week_start": "2026-12-14", "project_code": "AU-PLC-201", "project_name": "Melbourne Skid PLC Upgrade", "task_name": "Punch List Closeout", "billable": "yes", "hours": "35.00", "bill_rate": "165.00"},
    {"employee_name": "Liam Carter", "employee_region": "AUS", "week_start": "2026-12-14", "project_code": "INT-ADMIN", "project_name": "Internal Admin", "task_name": "Handover Documentation", "billable": "no", "hours": "5.00", "bill_rate": "0.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-12-14", "project_code": "US-VAL-305", "project_name": "Sterile Line CSV Validation", "task_name": "VSR Final Signoff", "billable": "yes", "hours": "24.00", "bill_rate": "160.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-12-14", "project_code": "INT-PROP", "project_name": "Internal Proposals", "task_name": "Q1 GMP Audit Bid Deck", "billable": "no", "hours": "12.00", "bill_rate": "0.00"},
    {"employee_name": "Priya Patel", "employee_region": "USA", "week_start": "2026-12-14", "project_code": "INT-TRN", "project_name": "Internal Training", "task_name": "FDA 503B Rev 2 Training", "billable": "no", "hours": "4.00", "bill_rate": "0.00"},
    {"employee_name": "Chloe Evans", "employee_region": "AUS", "week_start": "2026-12-14", "project_code": "AU-MES-410", "project_name": "Sydney ISA-95 Integration", "task_name": "Skills Matrix Go-Live", "billable": "yes", "hours": "36.00", "bill_rate": "185.00"},
    {"employee_name": "Chloe Evans", "employee_region": "AUS", "week_start": "2026-12-14", "project_code": "INT-ADMIN", "project_name": "Internal Admin", "task_name": "Project Closeout Meeting", "billable": "no", "hours": "4.00", "bill_rate": "0.00"},
]


def _normalize_region(raw: str, fallback: str = "USA") -> str:
    txt = (raw or "").strip().upper()
    if txt in ("US", "USA", "UNITED STATES", "AMERICA"):
        return "USA"
    if txt in ("AU", "AUS", "AUSTRALIA", "SYD", "MEL"):
        return "AUS"
    if txt in ("OTHER", "INTL", "GLOBAL"):
        return "OTHER"
    return fallback if fallback in ("USA", "AUS", "OTHER") else "USA"


def _normalize_date(raw: str) -> str:
    txt = (raw or "").strip()
    if not txt:
        raise ValueError("Missing date/week_start value.")
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y/%m/%d", "%d-%b-%Y"):
        try:
            return datetime.strptime(txt, fmt).strftime("%Y-%m-%d")
        except ValueError:
            continue
    raise ValueError(f"Unrecognized date format '{txt}'.")


def _to_dec(raw: Any, default: str = "0") -> Decimal:
    txt = str(raw if raw is not None else default).strip().replace(",", "").replace("$", "")
    if not txt:
        return Decimal(default)
    try:
        v = Decimal(txt)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid numeric value '{raw}'.") from exc
    if not v.is_finite() or v < 0:
        raise ValueError(f"Numeric value must be non-negative: '{raw}'.")
    return v.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def classify_timesheet_row(
    *,
    project_code: str,
    project_name: str,
    task_name: str,
    region: str,
    billable_flag: str = "",
) -> str:
    """Auto-classify Replicon entry into USA/AUS billed vs overhead/PTO bucket."""
    code_up = (project_code or "").upper()
    blob = f"{project_code} {project_name} {task_name}".lower()
    bf = (billable_flag or "").strip().lower()

    if any(k in blob for k in ("pto", "vacation", "leave", "holiday", "sick", "time off", "public hol")):
        return "pto_leave"
    if any(k in blob for k in ("proposal", "pre-sales", "presales", "bid", "rfq", "estimate", "sales support")):
        return "overhead_presales"
    if any(k in blob for k in ("training", "workshop", "certification", "onboarding", "course", "seminar")):
        return "overhead_training"

    is_explicit_non_bill = bf in ("no", "n", "false", "0", "non-billable", "nonbillable", "overhead", "internal")
    is_internal = code_up.startswith("INT-") or code_up.startswith("OH-") or "internal admin" in blob or "bench" in blob

    if is_explicit_non_bill or is_internal:
        return "overhead_admin"

    # Billable project: determine USA vs AUS billing region from project code prefix first, then employee region
    if code_up.startswith("AU-") or code_up.startswith("AUS-") or "sydney" in blob or "melbourne" in blob or "australia" in blob:
        return "billable_aus"
    if code_up.startswith("US-") or code_up.startswith("USA-"):
        return "billable_usa"
    return "billable_aus" if region == "AUS" else "billable_usa"


def compute_dedupe_hash(row: dict[str, Any]) -> str:
    key = "|".join([
        str(row["employee_name"]).strip().lower(),
        str(row["employee_region"]).strip().upper(),
        str(row["week_start"]).strip(),
        str(row["project_code"]).strip().upper(),
        str(row["task_name"]).strip().lower(),
        str(row["hours"]),
    ])
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _pick(raw_map: dict[str, str], *candidates: str) -> str:
    for c in candidates:
        if c in raw_map and raw_map[c].strip():
            return raw_map[c].strip()
    return ""


def normalize_entry(raw: dict[str, Any], *, default_region: str = "USA", source_file: str = "import.csv") -> dict[str, Any]:
    norm_keys = {re.sub(r"[^a-z0-9]+", "_", str(k).strip().lower()).strip("_"): str(v or "") for k, v in raw.items()}
    emp = _pick(norm_keys, "employee_name", "user_name", "employee", "resource", "name")
    if not emp:
        raise ValueError("Missing employee_name.")
    region = _normalize_region(_pick(norm_keys, "employee_region", "region", "country", "location"), fallback=default_region)
    week_start = _normalize_date(_pick(norm_keys, "week_start", "week", "entry_date", "date", "period_start"))
    project_code = _pick(norm_keys, "project_code", "proj_code", "job_code") or "GEN-000"
    project_name = _pick(norm_keys, "project_name", "project", "client_project") or project_code
    task_name = _pick(norm_keys, "task_name", "task", "activity", "description") or "Engineering Work"
    hours = _to_dec(_pick(norm_keys, "hours", "total_hours", "hrs", "duration"))
    if hours > Decimal("168"):
        raise ValueError(f"Hours exceed 168 for {emp} on {week_start}.")
    bill_rate = _to_dec(_pick(norm_keys, "bill_rate", "rate", "hourly_rate") or "0")
    bill_flag = _pick(norm_keys, "billable", "is_billable", "type", "billing_status")
    explicit_cat = _pick(norm_keys, "category").lower()
    if explicit_cat in VALID_CATEGORIES:
        category = explicit_cat
    else:
        category = classify_timesheet_row(
            project_code=project_code,
            project_name=project_name,
            task_name=task_name,
            region=region,
            billable_flag=bill_flag,
        )
    out = {
        "employee_name": emp[:100],
        "employee_region": region,
        "week_start": week_start,
        "project_code": project_code[:40],
        "project_name": project_name[:120],
        "task_name": task_name[:160],
        "category": category,
        "hours": str(hours),
        "bill_rate": str(bill_rate),
        "source_file": str(source_file or "import.csv")[:120],
    }
    out["dedupe_hash"] = compute_dedupe_hash(out)
    return out


def parse_replicon_csv(csv_text: str, *, default_region: str = "USA", source_file: str = "replicon-import.csv") -> dict[str, Any]:
    text = (csv_text or "").lstrip("\ufeff").strip()
    if not text:
        raise ValueError("CSV input is empty.")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV header row is missing.")
    entries: list[dict[str, Any]] = []
    invalid_rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    in_file_dupes = 0
    for idx, row in enumerate(reader, start=2):
        if not any((v or "").strip() for v in row.values()):
            continue
        try:
            norm = normalize_entry(row, default_region=default_region, source_file=source_file)
            if norm["dedupe_hash"] in seen:
                in_file_dupes += 1
                continue
            seen.add(norm["dedupe_hash"])
            entries.append(norm)
        except ValueError as exc:
            invalid_rows.append({"line": idx, "error": str(exc)})
    return {
        "entries": entries,
        "invalid_rows": invalid_rows,
        "in_file_duplicates": in_file_dupes,
    }


def generate_sample_csv() -> str:
    buf = io.StringIO()
    cols = ["employee_name", "employee_region", "week_start", "project_code", "project_name", "task_name", "billable", "hours", "bill_rate"]
    w = csv.DictWriter(buf, fieldnames=cols)
    w.writeheader()
    for r in SAMPLE_TIMESHEET_ROWS:
        w.writerow(r)
    return buf.getvalue()


def compute_utilization_analytics(
    entries: list[dict[str, Any]],
    *,
    region_filter: str = "",
    week_filter: str = "",
    target_pct: float = 78.0,
) -> dict[str, Any]:
    rf = (region_filter or "").strip().upper()
    wf = (week_filter or "").strip()
    filtered = [
        e for e in entries
        if (not rf or rf == "ALL" or e["employee_region"] == rf)
        and (not wf or wf == "ALL" or e["week_start"] == wf)
    ]

    total = Decimal("0")
    bill_usa = Decimal("0")
    bill_aus = Decimal("0")
    overhead = Decimal("0")
    pto = Decimal("0")
    revenue = Decimal("0")

    by_week: dict[str, dict[str, Decimal]] = {}
    by_emp: dict[str, dict[str, Any]] = {}
    by_proj: dict[str, dict[str, Any]] = {}
    by_cat: dict[str, Decimal] = {k: Decimal("0") for k in VALID_CATEGORIES}
    by_region: dict[str, dict[str, Decimal]] = {
        "USA": {"total": Decimal("0"), "billable": Decimal("0"), "overhead": Decimal("0"), "pto": Decimal("0"), "revenue": Decimal("0")},
        "AUS": {"total": Decimal("0"), "billable": Decimal("0"), "overhead": Decimal("0"), "pto": Decimal("0"), "revenue": Decimal("0")},
        "OTHER": {"total": Decimal("0"), "billable": Decimal("0"), "overhead": Decimal("0"), "pto": Decimal("0"), "revenue": Decimal("0")},
    }

    for e in filtered:
        h = _to_dec(e.get("hours", "0"))
        rate = _to_dec(e.get("bill_rate", "0"))
        cat = e["category"]
        wk = e["week_start"]
        emp = e["employee_name"]
        reg = e["employee_region"]
        pcode = e["project_code"]
        pname = e["project_name"]

        total += h
        by_cat[cat] = by_cat.get(cat, Decimal("0")) + h
        is_bill = cat in BILLABLE_CATEGORIES
        row_rev = (h * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if is_bill else Decimal("0.00")
        revenue += row_rev

        if cat == "billable_usa":
            bill_usa += h
        elif cat == "billable_aus":
            bill_aus += h
        elif cat == "pto_leave":
            pto += h
        else:
            overhead += h

        # Weekly bucket
        wb = by_week.setdefault(wk, {"billable_usa": Decimal("0"), "billable_aus": Decimal("0"), "overhead": Decimal("0"), "pto": Decimal("0"), "total": Decimal("0")})
        wb["total"] += h
        if cat == "billable_usa":
            wb["billable_usa"] += h
        elif cat == "billable_aus":
            wb["billable_aus"] += h
        elif cat == "pto_leave":
            wb["pto"] += h
        else:
            wb["overhead"] += h

        # Region bucket
        rb = by_region.setdefault(reg, {"total": Decimal("0"), "billable": Decimal("0"), "overhead": Decimal("0"), "pto": Decimal("0"), "revenue": Decimal("0")})
        rb["total"] += h
        rb["revenue"] += row_rev
        if is_bill:
            rb["billable"] += h
        elif cat == "pto_leave":
            rb["pto"] += h
        else:
            rb["overhead"] += h

        # Employee bucket
        eb = by_emp.setdefault(emp, {"employee_name": emp, "region": reg, "weeks": set(), "billable_usa": Decimal("0"), "billable_aus": Decimal("0"), "overhead": Decimal("0"), "pto": Decimal("0"), "total": Decimal("0"), "revenue": Decimal("0")})
        eb["weeks"].add(wk)
        eb["total"] += h
        eb["revenue"] += row_rev
        if cat == "billable_usa":
            eb["billable_usa"] += h
        elif cat == "billable_aus":
            eb["billable_aus"] += h
        elif cat == "pto_leave":
            eb["pto"] += h
        else:
            eb["overhead"] += h

        # Project bucket
        pb = by_proj.setdefault(pcode, {"project_code": pcode, "project_name": pname, "category": cat, "hours": Decimal("0"), "revenue": Decimal("0")})
        pb["hours"] += h
        pb["revenue"] += row_rev

    billable = bill_usa + bill_aus
    avail = total - pto
    util_pct = round(float(billable / avail * 100), 1) if avail > 0 else 0.0
    gross_util_pct = round(float(billable / total * 100), 1) if total > 0 else 0.0

    weekly_trend = []
    for wk in sorted(by_week.keys()):
        b = by_week[wk]
        w_bill = b["billable_usa"] + b["billable_aus"]
        w_avail = b["total"] - b["pto"]
        weekly_trend.append({
            "week_start": wk,
            "billable_usa": float(b["billable_usa"]),
            "billable_aus": float(b["billable_aus"]),
            "overhead": float(b["overhead"]),
            "pto": float(b["pto"]),
            "total": float(b["total"]),
            "utilization_pct": round(float(w_bill / w_avail * 100), 1) if w_avail > 0 else 0.0,
        })

    employees = []
    alerts: list[str] = []
    for _, eb in sorted(by_emp.items()):
        e_bill = eb["billable_usa"] + eb["billable_aus"]
        e_avail = eb["total"] - eb["pto"]
        e_util = round(float(e_bill / e_avail * 100), 1) if e_avail > 0 else 0.0
        avg_wk = round(float(eb["total"] / max(1, len(eb["weeks"]))), 1)
        if e_util < 65.0:
            status = "Under-Utilized"
            alerts.append(f"{eb['employee_name']} ({eb['region']}) is at {e_util}% utilization (below 65% floor).")
        elif avg_wk > 44.0:
            status = "Overloaded"
            alerts.append(f"{eb['employee_name']} ({eb['region']}) averages {avg_wk} hrs/week (burnout risk >44h).")
        elif e_util >= target_pct:
            status = "Target Met"
        else:
            status = "Below Target"
        employees.append({
            "employee_name": eb["employee_name"],
            "region": eb["region"],
            "weeks_logged": len(eb["weeks"]),
            "billable_usa": float(eb["billable_usa"]),
            "billable_aus": float(eb["billable_aus"]),
            "billable_total": float(e_bill),
            "overhead": float(eb["overhead"]),
            "pto": float(eb["pto"]),
            "total_hours": float(eb["total"]),
            "utilization_pct": e_util,
            "revenue": float(eb["revenue"]),
            "status": status,
        })

    regions = []
    for reg_key in ("USA", "AUS", "OTHER"):
        rb = by_region[reg_key]
        if rb["total"] == 0 and reg_key == "OTHER":
            continue
        r_avail = rb["total"] - rb["pto"]
        regions.append({
            "region": reg_key,
            "total_hours": float(rb["total"]),
            "billable_hours": float(rb["billable"]),
            "overhead_hours": float(rb["overhead"]),
            "pto_hours": float(rb["pto"]),
            "utilization_pct": round(float(rb["billable"] / r_avail * 100), 1) if r_avail > 0 else 0.0,
            "revenue": float(rb["revenue"]),
        })

    projects = sorted(
        [
            {
                "project_code": p["project_code"],
                "project_name": p["project_name"],
                "category": p["category"],
                "category_label": CATEGORY_LABELS.get(p["category"], p["category"]),
                "hours": float(p["hours"]),
                "revenue": float(p["revenue"]),
            }
            for p in by_proj.values()
        ],
        key=lambda x: -x["hours"],
    )

    categories = [
        {
            "category": k,
            "label": CATEGORY_LABELS.get(k, k),
            "hours": float(v),
            "pct": round(float(v / total * 100), 1) if total > 0 else 0.0,
        }
        for k, v in sorted(by_cat.items(), key=lambda x: -x[1])
        if v > 0
    ]

    all_weeks = sorted({e["week_start"] for e in entries})

    return {
        "kpis": {
            "entry_count": len(filtered),
            "total_hours": float(total),
            "billable_hours": float(billable),
            "billable_usa_hours": float(bill_usa),
            "billable_aus_hours": float(bill_aus),
            "overhead_hours": float(overhead),
            "pto_hours": float(pto),
            "available_hours": float(avail),
            "utilization_pct": util_pct,
            "gross_utilization_pct": gross_util_pct,
            "target_utilization_pct": target_pct,
            "revenue_estimate": str(revenue.quantize(Decimal("0.01"))),
        },
        "weekly_trend": weekly_trend,
        "regions": regions,
        "employees": employees,
        "projects": projects,
        "categories": categories,
        "alerts": alerts,
        "available_weeks": all_weeks,
        "synthetic": True,
    }


def _csv_safe(val: Any) -> str:
    text = "" if val is None else str(val)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def export_utilization_csv_safe(entries: list[dict[str, Any]], analytics: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["SECTION", "Key", "Region", "Week", "Project", "Category", "Hours", "Utilization_Pct", "Revenue_USD"])
    k = analytics["kpis"]
    w.writerow(["SUMMARY", "TOTAL", "ALL", "ALL", "ALL", "Billable vs Available", k["total_hours"], k["utilization_pct"], k["revenue_estimate"]])
    for emp in analytics["employees"]:
        w.writerow(["EMPLOYEE", _csv_safe(emp["employee_name"]), _csv_safe(emp["region"]), "", "", _csv_safe(emp["status"]), emp["total_hours"], emp["utilization_pct"], emp["revenue"]])
    for e in entries:
        w.writerow([
            "ENTRY",
            _csv_safe(e["employee_name"]),
            _csv_safe(e["employee_region"]),
            _csv_safe(e["week_start"]),
            _csv_safe(f"{e['project_code']} - {e['project_name']}"),
            _csv_safe(CATEGORY_LABELS.get(e["category"], e["category"])),
            _csv_safe(e["hours"]),
            "",
            _csv_safe(e.get("bill_rate", "0")),
        ])
    return buf.getvalue()


class PostgresTimesheetStore:
    """Owner-only FORCE-RLS store for Replicon timesheet entries (runs as ewp_runtime)."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def import_entries(
        self, entries: list[dict[str, Any]], *, actor_user_id: str, actor_role: str
    ) -> dict[str, int]:
        inserted = 0
        skipped = 0
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                for e in entries:
                    cur.execute(
                        """
                        INSERT INTO work.timesheet_entries
                          (entry_id, owner_user_id, employee_name, employee_region, week_start,
                           project_code, project_name, task_name, category, hours, bill_rate,
                           source_file, dedupe_hash, synthetic_flag)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, true)
                        ON CONFLICT (owner_user_id, dedupe_hash) DO NOTHING
                        """,
                        (
                            str(uuid.uuid4()),
                            actor_user_id,
                            e["employee_name"],
                            e["employee_region"],
                            e["week_start"],
                            e["project_code"],
                            e["project_name"],
                            e["task_name"],
                            e["category"],
                            e["hours"],
                            e["bill_rate"],
                            e.get("source_file", "import.csv"),
                            e["dedupe_hash"],
                        ),
                    )
                    if cur.rowcount == 1:
                        inserted += 1
                    else:
                        skipped += 1
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return {"inserted": inserted, "skipped_duplicates": skipped}

    def list_entries(self, *, actor_user_id: str, actor_role: str, limit: int = 1000) -> list[dict[str, Any]]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT entry_id, employee_name, employee_region, week_start,
                           project_code, project_name, task_name, category, hours,
                           bill_rate, source_file, dedupe_hash, created_at
                    FROM work.timesheet_entries
                    ORDER BY week_start DESC, employee_name ASC, project_code ASC
                    LIMIT %s
                    """,
                    (max(1, min(int(limit), 2000)),),
                )
                rows = cur.fetchall()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return [
            {
                "entry_id": str(r[0]),
                "employee_name": r[1],
                "employee_region": r[2],
                "week_start": r[3].isoformat() if isinstance(r[3], date) else str(r[3]),
                "project_code": r[4],
                "project_name": r[5],
                "task_name": r[6],
                "category": r[7],
                "category_label": CATEGORY_LABELS.get(r[7], r[7]),
                "hours": str(r[8]),
                "bill_rate": str(r[9]),
                "source_file": r[10],
                "dedupe_hash": r[11],
                "created_at": r[12].isoformat() if hasattr(r[12], "isoformat") else str(r[12]),
            }
            for r in rows
        ]

    def clear_entries(self, *, actor_user_id: str, actor_role: str) -> int:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute("DELETE FROM work.timesheet_entries")
                deleted = cur.rowcount or 0
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return deleted
