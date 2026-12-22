"""Pure-Python stdlib .xlsx reader & CSV converter (zero external dependencies).

Parses OOXML Excel spreadsheets safely (no macros, no formula execution,
strict size limits) and converts the first worksheet to UTF-8 CSV text.
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Any

_NS_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_CELL_REF_RE = re.compile(r"^([A-Z]+)")
_EXCEL_EPOCH = datetime(1899, 12, 30)


def _col_index(cell_ref: str) -> int:
    m = _CELL_REF_RE.match((cell_ref or "").upper())
    if not m:
        return 0
    idx = 0
    for ch in m.group(1):
        idx = idx * 26 + (ord(ch) - ord("A") + 1)
    return max(0, idx - 1)


def _read_shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    out: list[str] = []
    for si in root.findall(f"{_NS_MAIN}si"):
        parts = [t.text or "" for t in si.iter(f"{_NS_MAIN}t")]
        out.append("".join(parts))
    return out


def _first_sheet_path(zf: zipfile.ZipFile) -> str:
    names = set(zf.namelist())
    if "xl/worksheets/sheet1.xml" in names:
        return "xl/worksheets/sheet1.xml"
    sheets = sorted(n for n in names if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
    if not sheets:
        raise ValueError("No worksheet found inside .xlsx archive.")
    return sheets[0]


def read_xlsx_rows(raw_bytes: bytes, *, max_bytes: int = 2 * 1024 * 1024) -> list[list[str]]:
    if not raw_bytes or len(raw_bytes) > max_bytes:
        raise ValueError("Invalid or oversized .xlsx file (max 2 MB).")
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes), "r")
    except zipfile.BadZipFile as exc:
        raise ValueError("Uploaded file is not a valid .xlsx workbook.") from exc

    with zf:
        shared = _read_shared_strings(zf)
        sheet_xml = zf.read(_first_sheet_path(zf))
        if len(sheet_xml) > 4 * 1024 * 1024:
            raise ValueError("Worksheet XML exceeds safe size limit.")
        root = ET.fromstring(sheet_xml)
        rows: list[list[str]] = []
        for row_el in root.iter(f"{_NS_MAIN}row"):
            row_map: dict[int, str] = {}
            max_col = -1
            for c_el in row_el.findall(f"{_NS_MAIN}c"):
                col = _col_index(c_el.attrib.get("r", "A1"))
                max_col = max(max_col, col)
                ctype = c_el.attrib.get("t", "")
                v_el = c_el.find(f"{_NS_MAIN}v")
                is_el = c_el.find(f"{_NS_MAIN}is")
                if ctype == "s" and v_el is not None and v_el.text is not None:
                    sidx = int(v_el.text)
                    val = shared[sidx] if 0 <= sidx < len(shared) else ""
                elif ctype == "inlineStr" and is_el is not None:
                    val = "".join(t.text or "" for t in is_el.iter(f"{_NS_MAIN}t"))
                elif ctype == "b" and v_el is not None:
                    val = "true" if v_el.text == "1" else "false"
                elif v_el is not None and v_el.text is not None:
                    val = v_el.text.strip()
                else:
                    val = ""
                row_map[col] = val
            if max_col >= 0:
                rows.append([row_map.get(i, "") for i in range(max_col + 1)])
        return rows


def excel_serial_to_date_str(val: str) -> str:
    try:
        num = float(val)
        if 35000 <= num <= 70000:
            return (_EXCEL_EPOCH + timedelta(days=int(num))).strftime("%Y-%m-%d")
    except ValueError:
        pass
    return val


def xlsx_bytes_to_csv(raw_bytes: bytes) -> str:
    rows = read_xlsx_rows(raw_bytes)
    if not rows:
        raise ValueError(".xlsx worksheet is empty.")
    headers = [h.strip() for h in rows[0]]
    date_cols = {
        i for i, h in enumerate(headers)
        if any(k in h.lower() for k in ("date", "week"))
    }
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(headers)
    for r in rows[1:]:
        out = []
        for i in range(len(headers)):
            cell = r[i] if i < len(r) else ""
            if i in date_cols and cell:
                cell = excel_serial_to_date_str(cell)
            out.append(cell)
        if any(c.strip() for c in out):
            w.writerow(out)
    return buf.getvalue()


def build_sample_xlsx_bytes(csv_text: str) -> bytes:
    """Create a minimal valid OOXML .xlsx file from CSV text (used for sample downloads & tests)."""
    from xml.sax.saxutils import escape

    rows = list(csv.reader(io.StringIO(csv_text.strip())))
    sheet_rows = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, val in enumerate(row):
            col = ""
            n = c_idx + 1
            while n > 0:
                n, rem = divmod(n - 1, 26)
                col = chr(ord("A") + rem) + col
            cells.append(f'<c r="{col}{r_idx}" t="inlineStr"><is><t>{escape(val)}</t></is></c>')
        sheet_rows.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Timesheets" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '</Relationships>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    ct_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", ct_xml)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()
