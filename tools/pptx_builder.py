"""Pure-Python stdlib OpenXML (.pptx) slide deck generator for EWP proposals.

Zero external dependencies; generates a valid 6-slide widescreen corporate
PowerPoint deck with navy title slide and clean structured engineering slides.
"""

from __future__ import annotations

import io
import zipfile
from typing import Any
from xml.sax.saxutils import escape

SLIDE_W = 12192000  # 13.333 in (16:9)
SLIDE_H = 6858000   # 7.5 in


def _rect_xml(shape_id: int, x: int, y: int, cx: int, cy: int, fill_hex: str) -> str:
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="Rect{shape_id}"/>'
        f'<p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>'
        f'<a:ln><a:noFill/></a:ln></p:spPr></p:sp>'
    )


def _text_xml(
    shape_id: int,
    x: int,
    y: int,
    cx: int,
    cy: int,
    lines: list[str],
    *,
    font_size_pt: int = 16,
    color_hex: str = "0F172A",
    bold: bool = False,
) -> str:
    sz = font_size_pt * 100
    b_attr = ' b="1"' if bold else ""
    paras = []
    for line in lines:
        safe = escape(str(line))
        paras.append(
            f'<a:p><a:pPr spcAft="600"><a:lnSpc><a:spcPct val="120000"/></a:lnSpc></a:pPr>'
            f'<a:r><a:rPr lang="en-US" sz="{sz}"{b_attr}>'
            f'<a:solidFill><a:srgbClr val="{color_hex}"/></a:solidFill>'
            f'<a:latin typeface="Calibri"/></a:rPr><a:t>{safe}</a:t></a:r></a:p>'
        )
    body = "".join(paras)
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{shape_id}" name="Text{shape_id}"/>'
        f'<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square"/><a:lstStyle/>{body}</p:txBody></p:sp>'
    )


def _slide_xml(shapes: list[str], bg_hex: str = "F8FAFC") -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        f'<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg_hex}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
        '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
        + "".join(shapes)
        + '</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
    )


def _content_slide(title: str, subtitle: str, bullets: list[str], slide_num: int) -> str:
    shapes = [
        _rect_xml(2, 0, 0, SLIDE_W, 1050000, "0B2342"),
        _rect_xml(3, 0, 1050000, SLIDE_W, 55000, "1D6FE8"),
        _text_xml(4, 650000, 210000, 10600000, 420000, [title], font_size_pt=26, color_hex="FFFFFF", bold=True),
        _text_xml(5, 650000, 620000, 10600000, 280000, [subtitle], font_size_pt=13, color_hex="93C5FD"),
        _text_xml(6, 650000, 1450000, 10800000, 4600000, bullets, font_size_pt=16, color_hex="0F172A"),
        _rect_xml(7, 0, SLIDE_H - 420000, SLIDE_W, 420000, "E2E8F0"),
        _text_xml(8, 650000, SLIDE_H - 340000, 8000000, 260000, ["EWP Hub · Confidential Engineering Proposal (Synthetic)"], font_size_pt=10, color_hex="475569"),
        _text_xml(9, SLIDE_W - 1400000, SLIDE_H - 340000, 900000, 260000, [f"Slide {slide_num}"], font_size_pt=10, color_hex="475569", bold=True),
    ]
    return _slide_xml(shapes, bg_hex="FFFFFF")


def build_proposal_pptx(proposal: dict[str, Any], calc: dict[str, Any]) -> bytes:
    """Return raw bytes of a valid 6-slide OpenXML .pptx proposal deck."""
    code = proposal.get("proposal_code", "PROP-SYN-001")
    rev = proposal.get("revision", 1)
    client = proposal.get("client_name", "Client Organization")
    title = proposal.get("project_title", "Engineering Proposal")
    facility = proposal.get("facility", "Main Plant")
    scope = proposal.get("scope_summary", "Turnkey engineering, procurement support, and commissioning.")
    validity = proposal.get("validity_days", 30)
    currency = proposal.get("currency", "USD")
    assumptions = proposal.get("assumptions", [])
    exclusions = proposal.get("exclusions", [])
    wbs = calc.get("wbs_breakdown", [])
    equipment = calc.get("equipment_breakdown", [])

    # Slide 1: Cover Slide (deep navy)
    s1 = _slide_xml(
        [
            _rect_xml(2, 0, 0, 320000, SLIDE_H, "38BDF8"),
            _rect_xml(3, 850000, 1450000, 2600000, 420000, "1D6FE8"),
            _text_xml(4, 980000, 1540000, 2400000, 260000, [f"{code}  ·  REV {rev}"], font_size_pt=13, color_hex="FFFFFF", bold=True),
            _text_xml(5, 850000, 2150000, 10200000, 1500000, [title], font_size_pt=40, color_hex="FFFFFF", bold=True),
            _text_xml(6, 850000, 3850000, 9500000, 600000, [f"Prepared for: {client}  |  Facility: {facility}"], font_size_pt=19, color_hex="BAE6FD"),
            _text_xml(7, 850000, 5600000, 9500000, 600000, [f"Total Proposal Value: {currency} {calc['sell_price']}   ·   Validity: {validity} Days"], font_size_pt=16, color_hex="E2E8F0", bold=True),
        ],
        bg_hex="0B2342",
    )

    s2 = _content_slide(
        "Executive Summary & Scope",
        f"Prepared for {client} · {facility}",
        [
            f"• Proposal Reference: {code} (Revision {rev})",
            f"• Pricing Methodology: {calc['pricing_method']}",
            f"• Estimated Engineering Effort: {calc['total_hours']} hours (Blended Rate: {currency} {calc['blended_rate']}/hr)",
            f"• Scope Overview: {scope}",
            f"• Target Delivery Window: {calc.get('estimated_weeks', 10)} weeks from NTP",
        ],
        2,
    )

    wbs_lines = [
        f"• {w['phase_code']} — {w['phase_name']}: {w['hours']} hrs  |  {currency} {w['cost']}"
        for w in wbs[:8]
    ] or ["• No WBS phases specified."]
    wbs_lines.append(f"• TOTAL ENGINEERING LABOR: {calc['total_hours']} hrs  |  {currency} {calc['labor_total']}")
    s3 = _content_slide("WBS Phase Breakdown & Effort", "Engineering labor allocation across delivery phases", wbs_lines, 3)

    eq_lines = [
        f"• {e['code']} ({e['vendor_status']}) — {e['description']}  |  Qty {e['qty']}  |  {currency} {e['line_total']}"
        for e in equipment[:8]
    ] or ["• No equipment items included."]
    eq_lines.append(f"• TOTAL EQUIPMENT & FREIGHT: {currency} {calc['equipment_total']}")
    s4 = _content_slide("Equipment & Vendor Pricing Schedule", "Budgetary and quoted vendor hardware", eq_lines, 4)

    s5 = _content_slide(
        "Commercial Summary",
        f"Currency: {currency} · Target Gross Margin: {calc['target_margin_pct']}%",
        [
            f"• Engineering Labor Total:      {currency} {calc['labor_total']}",
            f"• Equipment & Freight Total:    {currency} {calc['equipment_total']}",
            f"• Risk Contingency ({calc['contingency_pct']}%):    {currency} {calc['contingency_amount']}",
            f"• Total Direct Cost Basis:      {currency} {calc['direct_cost']}",
            f"• Target Gross Profit:          {currency} {calc['gross_profit']}",
            f"• FINAL CLIENT SELL PRICE:      {currency} {calc['sell_price']}",
        ],
        5,
    )

    ax_lines = [f"• [Assumption] {a}" for a in assumptions[:4]] + [f"• [Exclusion] {x}" for x in exclusions[:4]]
    ax_lines.append(f"• Proposal valid for {validity} calendar days from issue.")
    s6 = _content_slide("Assumptions, Exclusions & Next Steps", "Commercial basis and client approval checklist", ax_lines, 6)

    slides = [s1, s2, s3, s4, s5, s6]
    n = len(slides)

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
        '<Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>'
        '<Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>'
        '<Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>'
        + "".join(
            f'<Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            for i in range(1, n + 1)
        )
        + "</Types>"
    )

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
        '</Relationships>'
    )

    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="theme/theme1.xml"/>'
        + "".join(
            f'<Relationship Id="rId{i+2}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
            for i in range(1, n + 1)
        )
        + "</Relationships>"
    )

    pres_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>'
        '<p:sldIdLst>'
        + "".join(f'<p:sldId id="{255+i}" r:id="rId{i+2}"/>' for i in range(1, n + 1))
        + "</p:sldIdLst>"
        f'<p:sldSz cx="{SLIDE_W}" cy="{SLIDE_H}" type="screen16x9"/>'
        '<p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
    )

    slide_master = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld>'
        '<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2" accent1="accent1" accent2="accent2" '
        'accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>'
        '<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>'
    )

    master_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
        '</Relationships>'
    )

    slide_layout = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        '<p:grpSpPr/></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
    )

    layout_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
        '</Relationships>'
    )

    slide_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        '</Relationships>'
    )

    theme_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="EWP">'
        '<a:themeElements><a:clrScheme name="EWP">'
        '<a:dk1><a:srgbClr val="0F172A"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>'
        '<a:dk2><a:srgbClr val="0B2342"/></a:dk2><a:lt2><a:srgbClr val="F8FAFC"/></a:lt2>'
        '<a:accent1><a:srgbClr val="1D6FE8"/></a:accent1><a:accent2><a:srgbClr val="38BDF8"/></a:accent2>'
        '<a:accent3><a:srgbClr val="10B981"/></a:accent3><a:accent4><a:srgbClr val="F59E0B"/></a:accent4>'
        '<a:accent5><a:srgbClr val="6366F1"/></a:accent5><a:accent6><a:srgbClr val="0EA5E9"/></a:accent6>'
        '<a:hlink><a:srgbClr val="1D6FE8"/></a:hlink><a:folHlink><a:srgbClr val="0B4F9C"/></a:folHlink>'
        '</a:clrScheme><a:fontScheme name="EWP"><a:majorFont><a:latin typeface="Calibri"/></a:majorFont>'
        '<a:minorFont><a:latin typeface="Calibri"/></a:minorFont></a:fontScheme>'
        '<a:fmtScheme name="EWP"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>'
        '<a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>'
        '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>'
        '<a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>'
        '</a:fmtScheme></a:themeElements></a:theme>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("ppt/presentation.xml", pres_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master)
        zf.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", master_rels)
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout)
        zf.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", layout_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        for i, xml in enumerate(slides, start=1):
            zf.writestr(f"ppt/slides/slide{i}.xml", xml)
            zf.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", slide_rels)
    return buf.getvalue()
