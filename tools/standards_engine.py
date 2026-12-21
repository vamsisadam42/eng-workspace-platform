"""GMP, GAMP 5, ISA-95, and ISA-88 / PackML automation engine.

Pure Python stdlib only. Separates facts extracted from user-supplied PDFs
(FDA 503B CGMP Draft Rev 2, AG5 ISA-95 Guide, WHO/VSQ/97.01) from public
web standard summaries (ISPE GAMP 5 2nd Ed., ISA-88 / IEC 61512 / PackML).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Any, Callable

# ---------------------------------------------------------------------------
# Source Attribution Catalog
# ---------------------------------------------------------------------------
STANDARDS_SOURCES: list[dict[str, Any]] = [
    {
        "id": "SRC-FDA-503B",
        "standard": "GMP",
        "title": "FDA 503B Outsourcing Facility CGMP Guidance (Draft Rev 2, Jan 2020)",
        "source_type": "uploaded_pdf",
        "origin_label": "Uploaded PDF",
        "scope": "21 CFR 210/211, QA independence, ISO 14644-1:2015 Table 1 cleanroom limits, COA-in-lieu-of-testing, Tables A-D release tests & BUDs, reserve samples, bracketing, in-use limits.",
    },
    {
        "id": "SRC-WHO-9701",
        "standard": "GMP",
        "title": "WHO Guide to GMP Part 1: SOPs & Master Formulae (WHO/VSQ/97.01)",
        "source_type": "uploaded_pdf",
        "origin_label": "Uploaded PDF",
        "scope": "4 documentation pillars, status labels (Yellow/Green/Red), 7-section SOP format, GDP single-line cross-out, deviation matrix, audit findings, Annex 1 Mil-Std-105D sampling, label allowances, 5-part Master Formula.",
    },
    {
        "id": "SRC-AG5-ISA95",
        "standard": "ISA-95",
        "title": "AG5 International Society of Automation Standard 95 Guide (Nov 2023)",
        "source_type": "uploaded_pdf",
        "origin_label": "Uploaded PDF",
        "scope": "Enterprise-Site-Area-Control hierarchy, Level 4 ERP <-> Level 3 MES <-> Level 2/1/0 B2M exchange, Industry 4.0 alignment, skills matrix & ISO 9001/14001 integration.",
    },
    {
        "id": "SRC-ISPE-GAMP5",
        "standard": "GAMP 5",
        "title": "ISPE GAMP 5 (2nd Edition, July 2022) — Summary",
        "source_type": "web_standard",
        "origin_label": "Public Web Standard",
        "scope": "Software Categories 1/3/4/5 (Cat 2 retired), V-Model (URS->FS/CS->DS->IQ/OQ/PQ), lifecycle phases, Critical Thinking, FDA CSA alignment, supplier leveraging.",
    },
    {
        "id": "SRC-ISA88-PACKML",
        "standard": "ISA-88",
        "title": "ISA-88 / IEC 61512 & PackML ISA-TR88.00.02 — Summary",
        "source_type": "web_standard",
        "origin_label": "Public Web Standard",
        "scope": "7-level Physical Model, 4-level Procedural Model, 4 Recipe Types (General/Site/Master/Control) with 5 elements, and 17-state PackML execution model.",
    },
]

# ---------------------------------------------------------------------------
# 1. GMP Automation — ISO Cleanrooms, BUDs, Release Tests, Sampling, Labels, SOPs
# ---------------------------------------------------------------------------
ISO_CLEANROOM_LIMITS: list[dict[str, Any]] = [
    {
        "iso_class": "ISO 5",
        "legacy_class": "Class 100",
        "particles_05um_m3": 3520,
        "particles_50um_m3": 29,
        "typical_use": "Critical aseptic compounding / filling zone (PEC / hood / isolator).",
        "surrounding_min": "ISO 7 (ISO 8 adjacent anteroom if segregated).",
        "monitoring_notes": "Unidirectional airflow, smoke studies, semi-annual HEPA integrity & media fill.",
        "source_id": "SRC-FDA-503B",
    },
    {
        "iso_class": "ISO 6",
        "legacy_class": "Class 1,000",
        "particles_05um_m3": 35200,
        "particles_50um_m3": 293,
        "typical_use": "Secondary clean zone / pass-through / specialized assembly.",
        "surrounding_min": "ISO 7 or ISO 8 transition zone.",
        "monitoring_notes": "Differential pressure monitoring and routine viable/non-viable sampling.",
        "source_id": "SRC-FDA-503B",
    },
    {
        "iso_class": "ISO 7",
        "legacy_class": "Class 10,000",
        "particles_05um_m3": 352000,
        "particles_50um_m3": 2930,
        "typical_use": "Buffer / compounding room surrounding ISO 5 PEC.",
        "surrounding_min": "ISO 8 anteroom.",
        "monitoring_notes": "Positive pressure cascade to ISO 8; semi-annual HEPA certification.",
        "source_id": "SRC-FDA-503B",
    },
    {
        "iso_class": "ISO 8",
        "legacy_class": "Class 100,000",
        "particles_05um_m3": 3520000,
        "particles_50um_m3": 29300,
        "typical_use": "Anteroom / gowning / component staging area.",
        "surrounding_min": "Controlled unclassified area with positive differential pressure.",
        "monitoring_notes": "Gowning verification, material sanitization, differential pressure log.",
        "source_id": "SRC-FDA-503B",
    },
]

WHO_STATUS_LABELS: dict[str, dict[str, str]] = {
    "yellow": {"status": "Quarantine", "meaning": "Material received/produced; awaiting QC test & QA release. Do not use."},
    "green": {"status": "Released", "meaning": "Approved by QA/QC after all specifications passed. Approved for use."},
    "red": {"status": "Rejected", "meaning": "Failed specification or damaged. Segregate immediately pending disposition."},
}

DEVIATION_MATRIX: dict[str, dict[str, Any]] = {
    "incident": {
        "level": "Incident",
        "impact": "Minor unplanned event with no product quality, safety, or GMP compliance impact.",
        "notify": ["Area Supervisor", "QA Log (routine review)"],
        "response_sla": "Log within 24 hours; close within 15 business days.",
        "audit_equivalent": "Observation / Minor",
        "capa_required": False,
    },
    "deviation": {
        "level": "Deviation",
        "impact": "Departure from approved SOP, Master Formula, or specification affecting a batch or process control.",
        "notify": ["Area Supervisor", "Department Manager", "QA Manager"],
        "response_sla": "Notify QA immediately; formal report within 24 hours; 30-day audit/CAPA response window.",
        "audit_equivalent": "Major Finding",
        "capa_required": True,
    },
    "critical": {
        "level": "Critical Deviation",
        "impact": "Systemic failure, sterility compromise, data integrity breach, or risk to patient safety / recall.",
        "notify": ["Area Supervisor", "Department Manager", "QA Manager", "VP Operations / Executive QA"],
        "response_sla": "Immediate containment & batch quarantine; executive alert within 2 hours; formal root-cause & CAPA plan.",
        "audit_equivalent": "Critical Finding",
        "capa_required": True,
    },
}


def classify_iso_cleanroom(iso_class: str) -> dict[str, Any]:
    target = (iso_class or "ISO 5").strip().upper()
    for row in ISO_CLEANROOM_LIMITS:
        if row["iso_class"].upper() == target or row["iso_class"].replace(" ", "") == target.replace(" ", ""):
            return {**row, "standard": "ISO 14644-1:2015 / FDA 503B Table 1", "hepa_check_frequency": "Semi-annual (every 6 months)"}
    raise ValueError(f"Unsupported ISO class '{iso_class}'. Use ISO 5, ISO 6, ISO 7, or ISO 8.")


def calculate_bud_and_release_tests(payload: dict[str, Any]) -> dict[str, Any]:
    """Calculate FDA 503B Draft Rev 2 default BUD (Tables C/D), Release Tests (Tables A/B),
    Reserve Sample trigger, Bracketing plan, and In-Use limits.
    """
    sterile = bool(payload.get("sterile", True))
    batch_units_6mo = max(0, int(payload.get("batch_units_6mo", 500)))
    form_type = str(payload.get("form_type", "aqueous")).strip().lower()  # solid, aqueous, non_aqueous
    water_activity = float(payload.get("water_activity", 0.9 if form_type == "aqueous" else 0.4))
    preserved = bool(payload.get("preserved", False))
    terminally_sterilized = bool(payload.get("terminally_sterilized", False))
    sterility_test_completed = bool(payload.get("sterility_test_completed", False))
    storage_temp = str(payload.get("storage_temp", "refrigerated")).strip().lower()  # rt, refrigerated, frozen
    num_concentrations = max(1, int(payload.get("num_concentrations", 3)))
    multi_dose = bool(payload.get("multi_dose", False))
    beta_lactam = bool(payload.get("beta_lactam", False))

    if storage_temp not in ("rt", "refrigerated", "frozen"):
        storage_temp = "refrigerated"

    warnings: list[str] = []
    if beta_lactam:
        warnings.append("21 CFR 211.42(d): Penicillin / beta-lactam products require dedicated, segregated facilities & HVAC.")

    if not sterile:
        table_ref = "FDA 503B Table C (Non-sterile, <=5,000 units)"
        release_table = "FDA 503B Table A (Non-sterile Release Testing)"
        if batch_units_6mo > 5000:
            warnings.append("Non-sterile batch volume >5,000 units exceeds Table C default BUD scope; stability studies required.")
        if form_type == "solid":
            bud_days = 180
            bud_basis = "Solid oral / non-aqueous solid dosage form"
        elif water_activity <= 0.6 or form_type == "non_aqueous":
            bud_days = 90
            bud_basis = f"Low water activity (aw={water_activity:.2f} <= 0.60)"
        else:
            if preserved:
                bud_days = 30
                bud_basis = f"Aqueous preserved (aw={water_activity:.2f} > 0.60)"
            else:
                bud_days = 14 if storage_temp in ("refrigerated", "frozen") else 14
                bud_basis = f"Aqueous unpreserved (aw={water_activity:.2f} > 0.60) — refrigerated storage required"
                if storage_temp == "rt":
                    warnings.append("Unpreserved aqueous non-sterile product must be stored refrigerated (2-8°C) for 14-day default BUD.")
        release_tests = [
            "Identity & Potency/Assay (unless supplier COA-in-lieu rules met for components)",
            "Uniformity of dosage units / content uniformity (where applicable)",
            "Microbial limits (USP <61>/<62>) for high-risk or aqueous formulations",
            "pH / Visual inspection / Packaging integrity check",
        ]
        in_use_limit = "Per approved stability data; protect from moisture/light."
    else:
        table_ref = "FDA 503B Table D (Sterile, <=1,000 units)"
        release_table = "FDA 503B Table B (Sterile Release Testing)"
        if batch_units_6mo > 1000:
            warnings.append("Sterile batch volume >1,000 units exceeds Table D default BUD scope; validated stability study required.")
        if sterility_test_completed:
            bud_map = (
                {"rt": 42, "refrigerated": 42, "frozen": 45}
                if preserved
                else {"rt": 28, "refrigerated": 28, "frozen": 45}
            )
            bud_basis = "Completed passing sterility test prior to release" + (" (preserved)" if preserved else " (unpreserved)")
        elif terminally_sterilized:
            bud_map = (
                {"rt": 28, "refrigerated": 42, "frozen": 45}
                if preserved
                else {"rt": 14, "refrigerated": 28, "frozen": 45}
            )
            bud_basis = "Terminally sterilized without pre-release sterility completion" + (" (preserved)" if preserved else " (unpreserved)")
        else:
            bud_map = (
                {"rt": 28, "refrigerated": 42, "frozen": 45}
                if preserved
                else {"rt": 6, "refrigerated": 9, "frozen": 45}
            )
            bud_basis = "Aseptic processing without completed sterility test" + (" (preserved)" if preserved else " (unpreserved)")
        bud_days = bud_map[storage_temp]
        release_tests = [
            "Sterility test (USP <71> or validated rapid alternative)",
            "Bacterial endotoxins test (USP <85>) for injectable/intrathecal products",
            "Particulate matter inspection (USP <788>/<790>) & 100% visual check",
            "Identity, Potency/Strength, pH & Container Closure Integrity Test (CCIT)",
        ]
        if multi_dose:
            release_tests.append("Antimicrobial Effectiveness Test (USP <51>) for multi-dose container")
            in_use_limit = "Max 28 days in-use (multi-dose with passing USP <51>)"
        else:
            in_use_limit = "<4 hours at room temperature OR <24 hours refrigerated (without extra stability data)"

    # Reserve sample rule (FDA 503B Rev 2)
    reserve_required = batch_units_6mo > 10000
    reserve_samples_count = math.ceil(batch_units_6mo / 1000) if reserve_required else 0

    # Bracketing plan (FDA 503B Rev 2)
    if num_concentrations <= 2:
        bracket_count = num_concentrations
        bracket_plan = f"Test all {num_concentrations} concentration(s)"
    elif num_concentrations <= 4:
        bracket_count = 2
        bracket_plan = "High + Low extremes (2 levels)"
    elif num_concentrations <= 10:
        bracket_count = 3
        bracket_plan = "High + Low + 1 Middle (3 levels)"
    else:
        bracket_count = 4
        bracket_plan = "High + Low + 2 Middle (4 levels)"

    return {
        "source_id": "SRC-FDA-503B",
        "origin_label": "Uploaded PDF",
        "sterile": sterile,
        "table_reference": table_ref,
        "release_table": release_table,
        "default_bud_days": bud_days,
        "bud_basis": bud_basis,
        "storage_temp": storage_temp,
        "release_tests": release_tests,
        "in_use_limit": in_use_limit,
        "reserve_sample_required": reserve_required,
        "reserve_samples_per_6mo": reserve_samples_count,
        "reserve_hold_rule": "Hold 30 days beyond labeled expiration/BUD" if reserve_required else "Below 10,000 units/6-mo threshold",
        "bracketing_plan": {"concentrations": num_concentrations, "levels_to_test": bracket_count, "strategy": bracket_plan},
        "coa_in_lieu_rule": {
            "api_full_test_interval": "Annually (full monograph / verification)",
            "other_components_interval": "Every 2 years",
            "requirement": "Qualified supplier + COA verification + identity test on each receipt (Figure 1).",
        },
        "warnings": warnings,
        "synthetic": True,
    }


def _who_sample_count_active(lots: int) -> int:
    if lots <= 1:
        return max(0, lots)
    if lots <= 15:
        return 2
    if lots <= 25:
        return 3
    if lots <= 90:
        return 4
    if lots <= 150:
        return 8
    return 13


def _who_sample_count_inactive(lots: int) -> int:
    # WHO Annex 1 / Mil-Std-105D simplified general inspection Level II
    tiers = [
        (1, 1), (8, 2), (15, 3), (25, 5), (50, 8), (90, 13), (150, 20),
        (280, 32), (500, 50), (1200, 80), (3200, 125), (10000, 200),
        (35000, 315), (150000, 500), (500000, 800),
    ]
    for upper, count in tiers:
        if lots <= upper:
            return count
    return 1250


def calculate_label_allowance(qty: int) -> dict[str, Any]:
    q = max(0, int(qty))
    if q == 0:
        extra = 0
        rule = "0 labels"
    elif q <= 300:
        extra = 5
        rule = "1–300: +5 labels"
    elif q <= 750:
        extra = 10
        rule = "301–750: +10 labels"
    elif q <= 1000:
        extra = 15
        rule = "751–1,000: +15 labels"
    elif q <= 3000:
        extra = 20
        rule = "1,001–3,000: +20 labels"
    elif q <= 5000:
        extra = 25
        rule = "3,001–5,000: +25 labels"
    else:
        extra = math.ceil(q * 0.005)
        rule = "5,001+: +0.5% rounded up"
    return {"required_qty": q, "extra_allowance": extra, "total_to_issue": q + extra, "rule": rule}


def calculate_sampling_and_labels(payload: dict[str, Any]) -> dict[str, Any]:
    """Calculate WHO/VSQ/97.01 Annex 1 sampling counts + label extra-quantity allowance & reconciliation."""
    material_type = str(payload.get("material_type", "active")).strip().lower()
    container_count = max(1, int(payload.get("container_count", 25)))
    label_required = max(0, int(payload.get("label_required", 1000)))
    labels_issued = payload.get("labels_issued")
    labels_used = max(0, int(payload.get("labels_used", 0)))
    labels_damaged = max(0, int(payload.get("labels_damaged", 0)))
    labels_returned = max(0, int(payload.get("labels_returned", 0)))

    if material_type == "active":
        sample_count = _who_sample_count_active(container_count)
        table_label = "WHO Annex 1 — Active Ingredients (API)"
    else:
        sample_count = _who_sample_count_inactive(container_count)
        table_label = "WHO Annex 1 — Inactive / Primary Packaging (Mil-Std-105D)"

    allowance = calculate_label_allowance(label_required)
    issued_actual = allowance["total_to_issue"] if labels_issued is None else max(0, int(labels_issued))
    accounted = labels_used + labels_damaged + labels_returned
    variance = issued_actual - accounted

    return {
        "source_id": "SRC-WHO-9701",
        "origin_label": "Uploaded PDF",
        "material_type": material_type,
        "sampling_table": table_label,
        "container_count": container_count,
        "samples_to_pull": sample_count,
        "sampling_instruction": f"Pull {sample_count} representative container sample(s) under clean conditions; apply Yellow (Quarantine) label until QC/QA release.",
        "label_allowance": allowance,
        "reconciliation": {
            "issued": issued_actual,
            "used": labels_used,
            "damaged_destroyed": labels_damaged,
            "returned": labels_returned,
            "accounted": accounted,
            "variance": variance,
            "balanced": variance == 0,
            "status": "Reconciled" if variance == 0 else f"Investigation Required (variance {variance:+d})",
        },
        "status_labels": WHO_STATUS_LABELS,
        "synthetic": True,
    }


def classify_gmp_deviation(payload: dict[str, Any]) -> dict[str, Any]:
    severity = str(payload.get("severity", "deviation")).strip().lower()
    if severity not in DEVIATION_MATRIX:
        severity = "deviation"
    row = DEVIATION_MATRIX[severity]
    desc = str(payload.get("description", "")).strip() or "Unplanned process event pending QA evaluation."
    batch_id = str(payload.get("batch_id", "BATCH-SYN-001")).strip()
    return {
        "source_id": "SRC-WHO-9701",
        "origin_label": "Uploaded PDF",
        "severity_key": severity,
        "batch_id": batch_id,
        "description": desc,
        "deviation_id": "DEV-" + uuid.uuid4().hex[:6].upper(),
        **row,
        "gdp_reminder": "Record corrections using single-line cross-out, initials, and date. Never use white-out or overwrite.",
        "synthetic": True,
    }


def generate_who_sop_pack(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate a WHO/VSQ/97.01 compliant 7-section SOP + Companion Data Record Form + 5-Part Master Formula."""
    doc_type = str(payload.get("doc_type", "sop")).strip().lower()
    title = str(payload.get("title", "Cleanroom Compounding & Line Clearance")).strip()[:120]
    sop_number = str(payload.get("sop_number", "SOP-GMP-042")).strip()[:40]
    revision = str(payload.get("revision", "01")).strip()[:16]
    facility = str(payload.get("facility", "Plant-North · Suite B")).strip()[:80]
    author = str(payload.get("author", "QA / Engineering Author")).strip()[:80]
    approver = str(payload.get("approver", "Head of Quality Assurance")).strip()[:80]
    department = str(payload.get("department", "Manufacturing & QA")).strip()[:80]
    iso_class = str(payload.get("iso_class", "ISO 7")).strip()
    effective_date = str(payload.get("effective_date", datetime.now(timezone.utc).strftime("%Y-%m-%d")))
    replaces = str(payload.get("replaces", "NEW")).strip()[:40]
    materials = payload.get("materials") or ["Verified Raw Materials (Green Label)", "Calibrated Balance / Differential Pressure Gauge", "Batch Record & Single-Use Sterile Wipes"]
    if isinstance(materials, str):
        materials = [m.strip() for m in materials.splitlines() if m.strip()]
    steps = payload.get("steps") or [
        "Verify previous batch clearance and inspect status labels (confirm no Red/Yellow items remain).",
        f"Confirm HVAC differential pressure and particle compliance for {iso_class} zone.",
        "Weigh/verify raw material lots with dual sign-off (operator + independent checker).",
        "Execute manufacturing/inspection sequence exactly per Master Formula; record readings in real time.",
        "Reconcile yield and printed labels (verify extra allowance & zero unexplained variance).",
        "Apply Yellow (Quarantine) label pending QC testing and final QA batch release.",
    ]
    if isinstance(steps, str):
        steps = [s.strip() for s in steps.splitlines() if s.strip()]

    sop_sections = [
        {"section": "1. Purpose (WHY)", "content": f"Establish standardized, auditable instructions for '{title}' ensuring product quality is built into the process per WHO GMP & FDA 21 CFR 210/211."},
        {"section": "2. Scope (WHEN & WHERE)", "content": f"Applies to all production, engineering, and QC personnel operating in {facility} ({iso_class}) whenever executing {title}."},
        {"section": "3. Responsibility (WHO)", "content": f"Operator: Execute & record contemporaneously. Area Supervisor: Line clearance & verification. QA ({approver}): Independent review & final release (§211.22)."},
        {"section": "4. Materials & Equipment (WHAT)", "items": materials},
        {"section": "5. Procedure (HOW)", "items": [f"{i+1}. {s}" for i, s in enumerate(steps)]},
        {"section": "6. Reporting & GDP (WHAT NEXT)", "content": "Complete companion Data Record Form immediately. Corrections require single-line cross-out, initials, and date (no erasures or white-out). Escalate deviations immediately via QA Deviation Matrix."},
        {"section": "7. Reference Documents", "items": ["WHO Guide to GMP Part 1 (WHO/VSQ/97.01)", "FDA 503B CGMP Guidance Draft Rev 2 (21 CFR 210/211)", f"Master Formula linked to {sop_number}", "Deviation & CAPA Handling SOP"]},
    ]

    data_record_form = {
        "form_id": f"FRM-{sop_number}-R{revision}",
        "title": f"Companion Batch Data Record — {title}",
        "gdp_rule": "No erasures / no white-out. Single-line cross-out + initials + date only.",
        "fields": [
            {"label": "Batch / Lot Number", "value_type": "text"},
            {"label": "Line Clearance Verified By / Date", "value_type": "dual_sign"},
            {"label": f"Cleanroom Pressure & {iso_class} Check", "value_type": "numeric_pass_fail"},
            {"label": "Material Status Label Check (Green Only)", "value_type": "checkbox"},
            {"label": "Label Reconciliation Variance", "value_type": "numeric"},
            {"label": "Deviations Logged? (DEV-# if Yes)", "value_type": "text"},
        ],
    }

    master_formula_stages = [
        {"stage": "Stage 1 — Fermentation / Raw Preparation", "daily_blocks": ["Prep", "Instructions", "Cleanup", "Reporting"], "notes": "Verify Green-labeled active/inactive inputs per WHO Annex 1 sampling."},
        {"stage": "Stage 2 — Purification / Intermediate Processing", "daily_blocks": ["Prep", "Instructions", "Cleanup", "Reporting"], "notes": "In-process controls, bioburden/endotoxin holds, yield checks."},
        {"stage": "Stage 3 — Final Bulk Formulation", "daily_blocks": ["Prep", "Instructions", "Cleanup", "Reporting"], "notes": "Dual-verified weighing, pH/osmolality adjustment, sterile filtration integrity."},
        {"stage": "Stage 4 — Filling, Lyophilization & Inspection", "daily_blocks": ["Prep", "Instructions", "Cleanup", "Reporting"], "notes": f"ISO 5 critical zone inside {iso_class}; 100% visual inspection & CCIT."},
        {"stage": "Stage 5 — Labelling & Packaging", "daily_blocks": ["Prep", "Instructions", "Cleanup", "Reporting"], "notes": "Apply WHO extra label allowance (+5/+10/+15/+20/+25/+0.5%) & zero-variance reconciliation."},
    ]

    md_lines = [
        f"# {sop_number} (Rev {revision}) — {title}",
        "",
        f"- **Facility:** {facility} | **Department:** {department} | **Cleanroom:** {iso_class}",
        f"- **Author:** {author} | **Approver:** {approver} | **Effective:** {effective_date} | **Replaces:** {replaces}",
        "",
    ]
    for sec in sop_sections:
        md_lines.append(f"## {sec['section']}")
        if "content" in sec:
            md_lines.append(sec["content"])
        for it in sec.get("items", []):
            md_lines.append(f"- {it}")
        md_lines.append("")
    md_lines.append(f"## Companion Form: {data_record_form['form_id']}")
    md_lines.append(f"> {data_record_form['gdp_rule']}")
    for f in data_record_form["fields"]:
        md_lines.append(f"- [ ] {f['label']} ({f['value_type']})")

    return {
        "source_id": "SRC-WHO-9701",
        "origin_label": "Uploaded PDF",
        "doc_type": doc_type,
        "header": {
            "facility": facility,
            "department": department,
            "sop_number": sop_number,
            "revision": revision,
            "title": title,
            "author": author,
            "approver": approver,
            "effective_date": effective_date,
            "replaces": replaces,
            "iso_class": iso_class,
        },
        "sop_sections": sop_sections,
        "data_record_form": data_record_form,
        "master_formula_stages": master_formula_stages,
        "markdown": "\n".join(md_lines),
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 2. GAMP 5 (2nd Ed.) & CSA Automation
# ---------------------------------------------------------------------------
GAMP5_CATEGORIES: dict[str, dict[str, Any]] = {
    "1": {
        "category": "Category 1",
        "label": "Infrastructure Software",
        "examples": "OS, hypervisors, database engines, network firewalls, container runtimes.",
        "validation_approach": "Record version & configuration in Infrastructure Qualification (IQ); rely on IT change control & monitoring.",
        "csa_strategy": "Leveraged IT controls + automated smoke/configuration verification.",
    },
    "3": {
        "category": "Category 3",
        "label": "Non-Configured Product (COTS)",
        "examples": "Off-the-shelf calibration viewers, simple HMI loggers, standard lab software (unconfigured).",
        "validation_approach": "URS + Risk Assessment + IQ + simplified OQ/PQ focusing on intended use (verify Cat 2 is retired in GAMP 5 2nd Ed.).",
        "csa_strategy": "Predominantly unscripted / exploratory testing & supplier documentation leveraging.",
    },
    "4": {
        "category": "Category 4",
        "label": "Configured Product",
        "examples": "MES, SCADA, LIMS, QMS, ERP modules configured via parameters/workflows without custom source code.",
        "validation_approach": "URS + Functional/Config Spec (FS/CS) + Risk-based IQ/OQ/PQ; leverage vendor testing where audited.",
        "csa_strategy": "Mix: scripted testing ONLY for high-risk GxP functions (e-signatures, audit trail); unscripted/ad-hoc for low/medium risk.",
    },
    "5": {
        "category": "Category 5",
        "label": "Custom Application",
        "examples": "Bespoke PLC/control logic, custom Python/web apps, proprietary algorithms, tailored SCADA scripts.",
        "validation_approach": "Full V-Model: URS + FS + DS + Code/Peer Review + Unit/Integration + IQ + OQ + PQ + rigorous lifecycle change control.",
        "csa_strategy": "Critical thinking applied per feature: strict scripted testing for critical patient-safety/data-integrity paths; automated CI unit tests leveraged.",
    },
}


def assess_gamp5_category(payload: dict[str, Any]) -> dict[str, Any]:
    """Classify software per GAMP 5 (2nd Ed.) and auto-generate a V-Model Traceability Matrix."""
    system_name = str(payload.get("system_name", "Batch Skid Control System")).strip()[:100]
    gxp_impact = str(payload.get("gxp_impact", "high")).strip().lower()  # none, low, medium, high
    is_infrastructure = bool(payload.get("is_infrastructure", False))
    custom_code = bool(payload.get("custom_code", False))
    configured = bool(payload.get("configured", True))
    electronic_records = bool(payload.get("electronic_records", True))
    raw_reqs = payload.get("requirements") or [
        "Verify role-based access control and unique user login",
        "Maintain tamper-evident append-only audit trail with timestamp",
        "Enforce batch alarm limits and safe fallback state on fault",
        "Preserve electronic signature binding for QA batch release",
    ]
    if isinstance(raw_reqs, str):
        raw_reqs = [r.strip() for r in raw_reqs.splitlines() if r.strip()]

    if is_infrastructure:
        cat_key = "1"
    elif custom_code:
        cat_key = "5"
    elif configured:
        cat_key = "4"
    else:
        cat_key = "3"

    cat = GAMP5_CATEGORIES[cat_key]
    risk_score = {"none": 1, "low": 2, "medium": 3, "high": 4}.get(gxp_impact, 3)
    if cat_key == "5":
        risk_score = min(5, risk_score + 1)
    if electronic_records:
        risk_score = min(5, risk_score + 1)

    if risk_score >= 5:
        risk_level = "High"
        testing_mode = "Scripted (Rigorous) + Automated Regression"
    elif risk_score >= 3:
        risk_level = "Medium"
        testing_mode = "Targeted Scripted (GxP critical) + Unscripted Exploratory (CSA)"
    else:
        risk_level = "Low"
        testing_mode = "Unscripted / Ad-hoc + Supplier Documentation Leveraging (CSA)"

    rtm: list[dict[str, str]] = []
    for idx, req_text in enumerate(raw_reqs, start=1):
        code = f"{idx:02d}"
        is_crit = any(k in req_text.lower() for k in ("audit", "sign", "alarm", "steril", "access", "security", "safety", "release"))
        rtm.append(
            {
                "urs_id": f"URS-{code}",
                "requirement": req_text,
                "fs_cs_id": f"FS-{code}",
                "ds_id": f"DS-{code}" if cat_key == "5" else "N/A (Config)",
                "iq_id": f"IQ-{code}",
                "oq_id": f"OQ-{code}",
                "pq_id": f"PQ-{code}",
                "risk": "High" if (is_crit and gxp_impact in ("medium", "high")) else ("Medium" if gxp_impact != "none" else "Low"),
                "csa_test_type": "Scripted" if (is_crit and risk_level != "Low") else "Unscripted / Leveraged",
                "status": "Planned",
            }
        )

    lifecycle = [
        {"phase": "1. Concept", "deliverables": "Initial System Concept, GxP Impact Screening, Business Case"},
        {"phase": "2. Project", "deliverables": f"Validation Plan, URS, Risk Assessment, FS/CS{' + DS' if cat_key == '5' else ''}, IQ/OQ/PQ, Traceability Matrix, Validation Summary Report"},
        {"phase": "3. Operation", "deliverables": "Change Control, Periodic Review, Backup/Restore Tests, Audit Trail Review, CAPA"},
        {"phase": "4. Retirement", "deliverables": "Data Migration/Archival Verification, Decommissioning Plan, Retention Verification"},
    ]

    return {
        "source_id": "SRC-ISPE-GAMP5",
        "origin_label": "Public Web Standard",
        "system_name": system_name,
        "gxp_impact": gxp_impact,
        "electronic_records_21cfr11": electronic_records,
        **cat,
        "risk_level": risk_level,
        "testing_mode": testing_mode,
        "lifecycle": lifecycle,
        "rtm": rtm,
        "note": "GAMP 5 2nd Edition retires legacy Category 2 and integrates Critical Thinking & FDA CSA principles.",
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 3. ISA-95 Automation (ERP <-> MES <-> Control + Skills Matrix)
# ---------------------------------------------------------------------------
ISA95_READINESS_CHECKS: list[dict[str, str]] = [
    {"id": "I95-01", "domain": "Hierarchy", "check": "Enterprise / Site / Area / Work Center / Work Unit IDs uniquely mapped across systems."},
    {"id": "I95-02", "domain": "B2M Exchange", "check": "Level 4 ERP sends Production Schedule & Orders to Level 3 MES via standardized schema."},
    {"id": "I95-03", "domain": "Material", "check": "Material Definitions, Lots, and Quality Status (Yellow/Green/Red) synchronized."},
    {"id": "I95-04", "domain": "Equipment", "check": "Equipment capability & maintenance state exchanged between MES and Level 2 SCADA/PLC."},
    {"id": "I95-05", "domain": "Workforce", "check": "Skills Matrix & certification expiry enforced before operator batch execution (AG5/ISA-95)."},
    {"id": "I95-06", "domain": "Quality/ISO", "check": "Conformity checks aligned with ISO 9001/14001 quality & environmental reporting."},
]


def build_isa95_model(payload: dict[str, Any]) -> dict[str, Any]:
    enterprise = str(payload.get("enterprise", "ApexBio Corp")).strip()[:60]
    site = str(payload.get("site", "Plant-North")).strip()[:60]
    area = str(payload.get("area", "Sterile-Compounding")).strip()[:60]
    work_center = str(payload.get("work_center", "Process-Cell-01")).strip()[:60]
    work_unit = str(payload.get("work_unit", "Reactor-Unit-A")).strip()[:60]
    product_code = str(payload.get("product_code", "BIO-LOT-2026-01")).strip()[:40]
    order_qty = max(1, int(payload.get("order_qty", 500)))
    uom = str(payload.get("uom", "units")).strip()[:16]
    checked_ids = set(payload.get("checked_ids") or ["I95-01", "I95-02", "I95-03", "I95-05"])

    hierarchy = [
        {"level": "Level 4 — Business (ERP)", "node": enterprise, "function": "Business Planning, Sales Orders, Inventory, Finance, Long-Term Scheduling"},
        {"level": "Level 3 — MOM / MES", "node": f"{site} / {area}", "function": "Production Dispatch, Material Tracking, Quality Management, Maintenance, Skills Matrix"},
        {"level": "Level 2 — Supervisory", "node": work_center, "function": "SCADA / HMI Monitoring, Batch Execution, Alarming & Historian"},
        {"level": "Level 1 — Control", "node": work_unit, "function": "PLC / DCS Closed-Loop PID & Sequence Execution"},
        {"level": "Level 0 — Process", "node": f"{work_unit}-IO", "function": "Physical Sensors, RTDs, Valves, Pumps, Actuators"},
    ]

    b2m_payload = {
        "schema": "ISA-95.B2M.ProductionSchedule.v2",
        "source_system": "ERP-L4",
        "target_system": "MES-L3",
        "hierarchy_scope": f"{enterprise}.{site}.{area}.{work_center}.{work_unit}",
        "production_order": {
            "order_id": f"PO-{product_code}",
            "material_definition_id": product_code,
            "quantity": order_qty,
            "uom": uom,
            "quality_gate": "QA_RELEASE_REQUIRED",
        },
        "equipment_requirement": {
            "work_center": work_center,
            "work_unit": work_unit,
            "required_state": "IDLE_CLEAN_QUALIFIED",
        },
        "personnel_qualification": {
            "required_certifications": ["GMP-Cleanroom-ISO7", "GDP-Batch-Records", "LOTO-Safety"],
            "enforced_via": "Skills-Matrix-Sync",
        },
    }

    checklist = [
        {**item, "complete": item["id"] in checked_ids}
        for item in ISA95_READINESS_CHECKS
    ]
    done_count = sum(1 for c in checklist if c["complete"])
    readiness_pct = round((done_count / len(checklist)) * 100)

    return {
        "source_id": "SRC-AG5-ISA95",
        "origin_label": "Uploaded PDF",
        "hierarchy": hierarchy,
        "b2m_payload": b2m_payload,
        "readiness_checklist": checklist,
        "readiness_pct": readiness_pct,
        "completed_checks": done_count,
        "total_checks": len(checklist),
        "certification_note": "ISA-95 is a voluntary standard with ISA conformity assessments (no fixed renewal cycle).",
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 4. ISA-88 / IEC 61512 & PackML 17-State Automation
# ---------------------------------------------------------------------------
PACKML_STATES: dict[str, dict[str, Any]] = {
    "Stopped": {"kind": "wait", "transitions": {"reset": "Resetting"}},
    "Resetting": {"kind": "acting", "transitions": {"sc": "Idle", "stop": "Stopping", "abort": "Aborting"}},
    "Idle": {"kind": "wait", "transitions": {"start": "Starting", "stop": "Stopping", "abort": "Aborting"}},
    "Starting": {"kind": "acting", "transitions": {"sc": "Execute", "stop": "Stopping", "abort": "Aborting"}},
    "Execute": {"kind": "acting", "transitions": {"hold": "Holding", "suspend": "Suspending", "complete": "Completing", "stop": "Stopping", "abort": "Aborting"}},
    "Completing": {"kind": "acting", "transitions": {"sc": "Complete", "stop": "Stopping", "abort": "Aborting"}},
    "Complete": {"kind": "wait", "transitions": {"reset": "Resetting", "stop": "Stopping", "abort": "Aborting"}},
    "Holding": {"kind": "acting", "transitions": {"sc": "Held", "stop": "Stopping", "abort": "Aborting"}},
    "Held": {"kind": "wait", "transitions": {"unhold": "Unholding", "stop": "Stopping", "abort": "Aborting"}},
    "Unholding": {"kind": "acting", "transitions": {"sc": "Execute", "stop": "Stopping", "abort": "Aborting"}},
    "Suspending": {"kind": "acting", "transitions": {"sc": "Suspended", "stop": "Stopping", "abort": "Aborting"}},
    "Suspended": {"kind": "wait", "transitions": {"unsuspend": "Unsuspending", "stop": "Stopping", "abort": "Aborting"}},
    "Unsuspending": {"kind": "acting", "transitions": {"sc": "Execute", "stop": "Stopping", "abort": "Aborting"}},
    "Stopping": {"kind": "acting", "transitions": {"sc": "Stopped", "abort": "Aborting"}},
    "Aborting": {"kind": "acting", "transitions": {"sc": "Aborted"}},
    "Aborted": {"kind": "wait", "transitions": {"clear": "Clearing"}},
    "Clearing": {"kind": "acting", "transitions": {"sc": "Stopped", "abort": "Aborting"}},
}


def step_packml_state(current_state: str, command: str) -> dict[str, Any]:
    cur = (current_state or "Stopped").strip()
    cmd = (command or "").strip().lower()
    if cur not in PACKML_STATES:
        raise ValueError(f"Unknown PackML state '{cur}'.")
    trans = PACKML_STATES[cur]["transitions"]
    if cmd not in trans:
        raise ValueError(f"Command '{cmd}' is not valid from state '{cur}'. Allowed: {sorted(trans.keys())}")
    nxt = trans[cmd]
    return {"previous": cur, "command": cmd, "current": nxt, "kind": PACKML_STATES[nxt]["kind"], "allowed_commands": sorted(PACKML_STATES[nxt]["transitions"].keys())}


def build_isa88_recipe(payload: dict[str, Any]) -> dict[str, Any]:
    """Generate ISA-88 Physical + Procedural models, 4-level Recipe Pack, and PackML state table."""
    process_cell = str(payload.get("process_cell", "PC-01-COMPOUNDING")).strip()[:60]
    unit = str(payload.get("unit", "UNIT-REACTOR-A")).strip()[:60]
    recipe_id = str(payload.get("recipe_id", "MR-SALINE-001")).strip()[:40]
    product_name = str(payload.get("product_name", "Sterile Buffer Solution")).strip()[:80]
    batch_size_l = max(1, float(payload.get("batch_size_l", 1000)))
    target_temp_c = float(payload.get("target_temp_c", 22.0))
    mix_rpm = int(payload.get("mix_rpm", 180))
    mix_minutes = int(payload.get("mix_minutes", 45))

    physical_model = [
        {"level": 1, "name": "Enterprise", "instance": "ApexBio Corp"},
        {"level": 2, "name": "Site", "instance": "Plant-North"},
        {"level": 3, "name": "Area", "instance": "Area-B-Compounding"},
        {"level": 4, "name": "Process Cell", "instance": process_cell},
        {"level": 5, "name": "Unit (Mandatory Boundary)", "instance": unit},
        {"level": 6, "name": "Equipment Module", "instance": f"{unit}-EM-TEMP-CTRL / EM-AGITATOR"},
        {"level": 7, "name": "Control Module", "instance": "CM-VLV-101, CM-RTD-201, CM-PMP-301"},
    ]

    procedural_model = [
        {"level": "Procedure", "id": f"PROC-{recipe_id}", "description": f"Complete batch production for {product_name}"},
        {"level": "Unit Procedure", "id": f"UP-{unit}", "description": f"Compounding & hold cycle executed inside {unit}"},
        {"level": "Operation", "id": "OP-CHARGE-MIX", "description": "Charge WFI, add solute, temperature stabilize, mix, and verify pH"},
        {"level": "Phase", "id": "PH-01..PH-05", "description": "PH-01 Charge WFI | PH-02 Add API/Buffer | PH-03 Agitate | PH-04 Temp Hold | PH-05 Transfer/CIP"},
    ]

    master_recipe = {
        "recipe_types_hierarchy": ["General Recipe", "Site Recipe", "Master Recipe (This Artifact)", "Control Recipe (Runtime Instance)"],
        "header": {
            "recipe_id": recipe_id,
            "product": product_name,
            "version": "1.0",
            "status": "Approved Draft (Synthetic)",
            "batch_size": f"{batch_size_l:.1f} L",
        },
        "formula": {
            "inputs": [
                {"name": "Water for Injection (WFI)", "qty": round(batch_size_l * 0.92, 2), "uom": "L"},
                {"name": "Buffer Concentrate", "qty": round(batch_size_l * 0.08, 2), "uom": "L"},
            ],
            "parameters": [
                {"name": "Target Temperature", "setpoint": target_temp_c, "uom": "°C", "tolerance": "±1.0"},
                {"name": "Agitator Speed", "setpoint": mix_rpm, "uom": "RPM", "tolerance": "±10"},
                {"name": "Mix Duration", "setpoint": mix_minutes, "uom": "min", "tolerance": "±2"},
            ],
        },
        "equipment_requirements": {
            "process_cell": process_cell,
            "unit_class": "Jacketed Sterile Vessel",
            "required_unit": unit,
            "min_capacity_l": round(batch_size_l * 1.2, 1),
            "cleanliness_state": "CLEAN_STERILE_SIP_VALIDATED",
        },
        "procedure": [
            {"step": 1, "phase": "PH-01_CHARGE_WFI", "target": f"{batch_size_l * 0.92:.1f} L", "packml_state": "Execute"},
            {"step": 2, "phase": "PH-02_ADD_BUFFER", "target": f"{batch_size_l * 0.08:.1f} L", "packml_state": "Execute"},
            {"step": 3, "phase": "PH-03_AGITATE", "target": f"{mix_rpm} RPM for {mix_minutes} min", "packml_state": "Execute"},
            {"step": 4, "phase": "PH-04_TEMP_HOLD", "target": f"{target_temp_c:.1f} °C", "packml_state": "Execute"},
            {"step": 5, "phase": "PH-05_TRANSFER_CIP", "target": "Drain & transfer to ISO 5 fill line", "packml_state": "Completing"},
        ],
        "other_information": {
            "compliance_link": "FDA 503B Rev 2 / WHO Master Formula / GAMP 5 Cat 4-5",
            "deviation_policy": "Any alarm outside tolerance holds batch in PackML Held state pending QA review.",
        },
    }

    return {
        "source_id": "SRC-ISA88-PACKML",
        "origin_label": "Public Web Standard",
        "physical_model": physical_model,
        "procedural_model": procedural_model,
        "master_recipe": master_recipe,
        "packml_states": [
            {"state": name, "kind": meta["kind"], "transitions": meta["transitions"]}
            for name, meta in PACKML_STATES.items()
        ],
        "synthetic": True,
    }


# ---------------------------------------------------------------------------
# 5. Safe CSV & All-in-One Standards Pack ZIP Exporter
# ---------------------------------------------------------------------------
def _csv_safe(val: Any) -> str:
    text = "" if val is None else str(val)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def export_gamp5_rtm_csv_safe(assessment: dict[str, Any]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["URS_ID", "Requirement", "FS_CS_ID", "DS_ID", "IQ_ID", "OQ_ID", "PQ_ID", "Risk", "CSA_Test_Type", "Status"])
    for r in assessment.get("rtm", []):
        w.writerow([
            _csv_safe(r.get("urs_id")),
            _csv_safe(r.get("requirement")),
            _csv_safe(r.get("fs_cs_id")),
            _csv_safe(r.get("ds_id")),
            _csv_safe(r.get("iq_id")),
            _csv_safe(r.get("oq_id")),
            _csv_safe(r.get("pq_id")),
            _csv_safe(r.get("risk")),
            _csv_safe(r.get("csa_test_type")),
            _csv_safe(r.get("status")),
        ])
    return buf.getvalue()


def build_standards_pack_zip(payload: dict[str, Any]) -> bytes:
    """Bundle GMP SOP, BUD, Sampling, GAMP 5 V-Model RTM, ISA-95 B2M, ISA-88 Recipe & Sources into a single ZIP."""
    bud = calculate_bud_and_release_tests(payload.get("gmp_bud") or {})
    sampling = calculate_sampling_and_labels(payload.get("gmp_sampling") or {})
    sop = generate_who_sop_pack(payload.get("gmp_sop") or {})
    gamp5 = assess_gamp5_category(payload.get("gamp5") or {})
    isa95 = build_isa95_model(payload.get("isa95") or {})
    isa88 = build_isa88_recipe(payload.get("isa88") or {})

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("00_SOURCES_AND_ATTRIBUTION.json", json.dumps(STANDARDS_SOURCES, indent=2))
        zf.writestr("01_GMP/SOP_and_Data_Record.md", sop["markdown"])
        zf.writestr("01_GMP/BUD_and_Release_Tests.json", json.dumps(bud, indent=2))
        zf.writestr("01_GMP/WHO_Sampling_and_Labels.json", json.dumps(sampling, indent=2))
        zf.writestr("01_GMP/ISO_Cleanroom_Limits_Table1.json", json.dumps(ISO_CLEANROOM_LIMITS, indent=2))
        zf.writestr("02_GAMP5/GAMP5_Assessment.json", json.dumps(gamp5, indent=2))
        zf.writestr("02_GAMP5/VModel_Traceability_Matrix.csv", export_gamp5_rtm_csv_safe(gamp5))
        zf.writestr("03_ISA95/ISA95_Hierarchy_and_B2M.json", json.dumps(isa95, indent=2))
        zf.writestr("04_ISA88_PackML/ISA88_Master_Recipe.json", json.dumps(isa88, indent=2))

        pm_buf = io.StringIO()
        pm_w = csv.writer(pm_buf)
        pm_w.writerow(["State", "Kind", "Transitions"])
        for st in isa88["packml_states"]:
            tr = "; ".join(f"{k}->{v}" for k, v in st["transitions"].items())
            pm_w.writerow([_csv_safe(st["state"]), _csv_safe(st["kind"]), _csv_safe(tr)])
        zf.writestr("04_ISA88_PackML/PackML_17_States.csv", pm_buf.getvalue())
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 6. PostgreSQL 16 FORCE RLS Artifact Store
# ---------------------------------------------------------------------------
class PostgresStandardsArtifactStore:
    """Owner-only FORCE-RLS store for generated GMP/GAMP 5/ISA-95/ISA-88 artifacts."""

    def __init__(self, conn_factory: Callable[[], Any]) -> None:
        self._conn_factory = conn_factory

    def _set_rls(self, cur: Any, *, user_id: str, role: str) -> None:
        cur.execute("SELECT set_config('app.current_user_id', %s, true)", (user_id,))
        cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))

    def save_artifact(
        self, payload: dict[str, Any], *, actor_user_id: str, actor_role: str
    ) -> dict[str, Any]:
        std_key = str(payload.get("standard_key", "gmp")).strip().lower()
        if std_key not in ("gmp", "gamp5", "isa95", "isa88"):
            raise ValueError("standard_key must be one of: gmp, gamp5, isa95, isa88.")
        title = str(payload.get("title", "")).strip()[:160]
        if not title:
            raise ValueError("Artifact title is required.")
        artifact_type = str(payload.get("artifact_type", "assessment")).strip()[:60]
        facility = str(payload.get("facility", "")).strip()[:100]
        summary = str(payload.get("summary", "")).strip()[:300]
        data_obj = payload.get("payload_json")
        if not isinstance(data_obj, dict):
            data_obj = {"data": data_obj}
        canonical = json.dumps(data_obj, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        aid = str(uuid.uuid4())

        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    INSERT INTO compliance.standards_artifacts
                      (artifact_id, owner_user_id, standard_key, artifact_type, title,
                       facility, summary, payload_json, content_sha256, synthetic_flag)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, true)
                    RETURNING artifact_id, standard_key, artifact_type, title, facility,
                              summary, payload_json, content_sha256, created_at
                    """,
                    (aid, actor_user_id, std_key, artifact_type, title, facility, summary, json.dumps(data_obj), digest),
                )
                r = cur.fetchone()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        return self._row(r)

    def list_artifacts(self, *, actor_user_id: str, actor_role: str, limit: int = 50) -> list[dict[str, Any]]:
        conn = self._conn_factory()
        try:
            with conn.cursor() as cur:
                self._set_rls(cur, user_id=actor_user_id, role=actor_role)
                cur.execute(
                    """
                    SELECT artifact_id, standard_key, artifact_type, title, facility,
                           summary, payload_json, content_sha256, created_at
                    FROM compliance.standards_artifacts
                    ORDER BY created_at DESC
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
        obj = r[6] if isinstance(r[6], dict) else json.loads(r[6] or "{}")
        return {
            "artifact_id": str(r[0]),
            "standard_key": r[1],
            "artifact_type": r[2],
            "title": r[3],
            "facility": r[4],
            "summary": r[5],
            "payload_json": obj,
            "content_sha256": r[7],
            "created_at": r[8].isoformat() if hasattr(r[8], "isoformat") else str(r[8]),
            "synthetic": True,
        }
