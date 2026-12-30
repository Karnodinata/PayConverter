"""Konverter data tabel dan spreadsheet: XLSX, XLS, CSV, TSV, dan JSON."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from xml.sax.saxutils import escape
from openpyxl import Workbook, load_workbook
import xlrd

from payconvert.converters.office_com import excel_export_pdf
from payconvert.converters.pdf_render import render_table_to_pdf
from payconvert.utils import (
    ConversionError,
    build_unique_output_path,
    detect_csv_delimiter,
    read_text_with_fallback,
)

SheetData = tuple[str, list[list[str]]]


def convert_spreadsheet(source: Path, target_ext: str, output_dir: Path | None) -> list[Path]:
    """Mengonversi file spreadsheet atau data terstruktur ke format tujuan."""
    src_ext = source.suffix.lower().lstrip(".")
    dst_ext = target_ext.lower().lstrip(".")
    dest = build_unique_output_path(source, dst_ext, output_dir)

    if dst_ext == "pdf" and src_ext in ("xlsx", "xls"):
        if excel_export_pdf(source, dest):
            return [dest]

    sheets = _load_tabular_source(source, src_ext)
    if dst_ext == "xlsx":
        return [_write_xlsx(sheets, dest)]
    if dst_ext in ("csv", "tsv"):
        delim = "\t" if dst_ext == "tsv" else ","
        return [_write_delimited(sheets[0][1], dest, delim)]
    if dst_ext == "json":
        return [_write_json(sheets[0][1], dest)]
    if dst_ext == "md":
        return [_write_markdown_sheets(sheets, dest)]
    if dst_ext == "html":
        return [_write_html_sheets(source.stem, sheets, dest)]
    if dst_ext == "pdf":
        combined = _flatten_sheets(sheets)
        return [render_table_to_pdf(source.stem, combined, dest)]
    raise ConversionError(f"Konversi .{src_ext} ke .{dst_ext} tidak didukung.")


def _load_tabular_source(source: Path, src_ext: str) -> list[SheetData]:
    """Membaca berbagai sumber data tabel ke bentuk seragam [(nama_sheet, baris)]."""
    if src_ext == "xlsx":
        return _read_xlsx(source)
    if src_ext == "xls":
        return _read_xls(source)
    if src_ext in ("csv", "tsv"):
        return [(source.stem[:31] or "Data", _read_delimited(source, src_ext))]
    if src_ext == "json":
        return [(source.stem[:31] or "Data", _read_json_rows(source))]
    raise ConversionError(f"Sumber tabel .{src_ext} tidak didukung.")


def _read_xlsx(source: Path) -> list[SheetData]:
    """Membaca seluruh worksheet dari file XLSX."""
    wb = load_workbook(filename=str(source), data_only=True, read_only=True)
    sheets: list[SheetData] = []
    try:
        for name in wb.sheetnames:
            ws = wb[name]
            rows = [
                ["" if cell is None else str(cell) for cell in row]
                for row in ws.iter_rows(values_only=True)
            ]
            if rows:
                sheets.append((name, rows))
    finally:
        wb.close()
    return sheets or [("Sheet1", [[""]])]


def _read_xls(source: Path) -> list[SheetData]:
    """Membaca seluruh worksheet dari file Excel lama (.xls)."""
    book = xlrd.open_workbook(str(source))
    sheets: list[SheetData] = []
    for sheet in book.sheets():
        rows: list[list[str]] = []
        for r_idx in range(sheet.nrows):
            rows.append([str(sheet.cell_value(r_idx, c_idx)) for c_idx in range(sheet.ncols)])
        if rows:
            sheets.append((sheet.name, rows))
    return sheets or [("Sheet1", [[""]])]


def _read_delimited(source: Path, src_ext: str) -> list[list[str]]:
    """Membaca CSV (deteksi otomatis koma/titik-koma) atau TSV."""
    text = read_text_with_fallback(source)
    delim = "\t" if src_ext == "tsv" else detect_csv_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    rows = [list(row) for row in reader]
    return rows or [[""]]


def _read_json_rows(source: Path) -> list[list[str]]:
    """Mengubah JSON (array objek, array baris, atau objek tunggal) menjadi tabel."""
    try:
        payload = json.loads(read_text_with_fallback(source))
    except json.JSONDecodeError as exc:
        raise ConversionError(f"Format JSON tidak valid: {exc.msg}") from exc

    if isinstance(payload, dict):
        for val in payload.values():
            if isinstance(val, list) and val and isinstance(val[0], dict):
                payload = val
                break
        if isinstance(payload, dict):
            return [["Key", "Value"]] + [[str(k), _stringify_json_val(v)] for k, v in payload.items()]

    if isinstance(payload, list):
        if not payload:
            return [[""]]
        if isinstance(payload[0], dict):
            headers = list(dict.fromkeys(k for item in payload if isinstance(item, dict) for k in item.keys()))
            body = [
                [_stringify_json_val(item.get(h, "")) for h in headers]
                for item in payload
                if isinstance(item, dict)
            ]
            return [headers] + body
        if isinstance(payload[0], list):
            return [[_stringify_json_val(cell) for cell in row] for row in payload]
        return [["Value"]] + [[_stringify_json_val(item)] for item in payload]
    return [["Value"], [_stringify_json_val(payload)]]


def _stringify_json_val(val: object) -> str:
    """Mengonversi nilai JSON bersarang menjadi string sel bersih."""
    if val is None:
        return ""
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    return str(val)


def _write_xlsx(sheets: list[SheetData], dest: Path) -> Path:
    """Menulis daftar worksheet ke workbook XLSX baru dengan lebar kolom proporsional."""
    wb = Workbook()
    default_ws = wb.active
    for idx, (name, rows) in enumerate(sheets):
        safe_title = (name or f"Sheet{idx + 1}")[:31]
        ws = default_ws if idx == 0 and default_ws is not None else wb.create_sheet()
        ws.title = safe_title
        for row in rows:
            ws.append(row)
        _autofit_worksheet(ws)
    wb.save(dest)
    return dest


def _autofit_worksheet(ws: object) -> None:
    """Menyesuaikan lebar kolom Excel agar teks mudah dibaca."""
    from openpyxl.worksheet.worksheet import Worksheet

    if not isinstance(ws, Worksheet):
        return
    for col_cells in ws.columns:
        first_cell = col_cells[0]
        col_letter = getattr(first_cell, "column_letter", None)
        if not col_letter:
            continue
        max_len = max((len(str(c.value or "")) for c in col_cells[:200]), default=8)
        ws.column_dimensions[col_letter].width = min(max(max_len + 3, 10), 48)


def _write_delimited(rows: list[list[str]], dest: Path, delimiter: str) -> Path:
    """Menyimpan baris tabel sebagai CSV/TSV ber-UTF-8 BOM agar ramah Excel Windows."""
    with dest.open("w", encoding="utf-8-sig", newline="") as fh:
        csv.writer(fh, delimiter=delimiter).writerows(rows)
    return dest


def _write_json(rows: list[list[str]], dest: Path) -> Path:
    """Mengubah baris tabel (baris pertama sebagai header) menjadi file JSON rapi."""
    if len(rows) >= 2:
        headers = [h.strip() or f"col_{i + 1}" for i, h in enumerate(rows[0])]
        records = [
            {headers[i]: (row[i] if i < len(row) else "") for i in range(len(headers))}
            for row in rows[1:]
        ]
        data: object = records
    else:
        data = rows
    dest.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    return dest


def _write_markdown_sheets(sheets: list[SheetData], dest: Path) -> Path:
    """Menulis seluruh sheet menjadi tabel Markdown."""
    sections: list[str] = []
    for name, rows in sheets:
        cols = max((len(r) for r in rows), default=1)
        head = (rows[0] if rows else [""]) + [""] * (cols - len(rows[0] if rows else [""]))
        lines = [
            f"## {name}",
            "",
            "| " + " | ".join(c.replace("|", "\\|") for c in head) + " |",
            "| " + " | ".join(["---"] * cols) + " |",
        ]
        for row in rows[1:]:
            padded = row + [""] * (cols - len(row))
            lines.append("| " + " | ".join(c.replace("|", "\\|") for c in padded) + " |")
        sections.append("\n".join(lines))
    dest.write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    return dest


def _write_html_sheets(title: str, sheets: list[SheetData], dest: Path) -> Path:
    """Menulis seluruh sheet menjadi tabel HTML5 yang aman dari injeksi tag."""
    parts: list[str] = []
    for name, rows in sheets:
        parts.append(f"<h2>{escape(name)}</h2><table>")
        for r_idx, row in enumerate(rows):
            tag = "th" if r_idx == 0 else "td"
            cells = "".join(f"<{tag}>{escape(cell)}</{tag}>" for cell in row)
            parts.append(f"<tr>{cells}</tr>")
        parts.append("</table>")
    html = (
        "<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'>"
        f"<title>{escape(title)}</title>"
        "<style>body{font-family:sans-serif;padding:24px;color:#181715}"
        "table{border-collapse:collapse;width:100%;margin-bottom:24px}"
        "th,td{border:1px solid #181715;padding:6px 10px;text-align:left}"
        "th{background:#F5EFE0}</style></head><body>"
        + "\n".join(parts)
        + "</body></html>"
    )
    dest.write_text(html, encoding="utf-8")
    return dest


def _flatten_sheets(sheets: list[SheetData]) -> list[list[str]]:
    """Menggabungkan baris dari satu atau beberapa sheet untuk dirender ke PDF."""
    if len(sheets) == 1:
        return sheets[0][1]
    combined: list[list[str]] = []
    for name, rows in sheets:
        combined.append([f"[{name}]"])
        combined.extend(rows)
    return combined
