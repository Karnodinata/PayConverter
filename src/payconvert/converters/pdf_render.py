"""Renderer PDF murni Python (ReportLab) sebagai jalur mandiri tanpa ketergantungan Office."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def render_paragraphs_to_pdf(title: str, lines: list[str], dest: Path) -> Path:
    """Merender daftar paragraf teks menjadi dokumen PDF A4 bersih."""
    doc = SimpleDocTemplate(
        str(dest),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "PayBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10.5,
        leading=14.5,
        spaceAfter=6,
    )
    heading_style = ParagraphStyle(
        "PayHead",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=13,
        leading=17,
        spaceAfter=8,
    )

    story = []
    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            story.append(Spacer(1, 4 * mm))
            continue
        if stripped.startswith("#"):
            clean_head = escape(stripped.lstrip("#").strip())
            story.append(Paragraph(clean_head or " ", heading_style))
        else:
            safe_text = escape(raw_line).replace("\t", "&nbsp;&nbsp;&nbsp;&nbsp;")
            story.append(Paragraph(safe_text, body_style))

    if not story:
        story.append(Paragraph("(Dokumen kosong)", body_style))
    doc.build(story)
    return dest


def render_table_to_pdf(title: str, rows: list[list[str]], dest: Path) -> Path:
    """Merender data tabel baris-kolom menjadi dokumen PDF A4 landscape."""
    page_size = landscape(A4)
    doc = SimpleDocTemplate(
        str(dest),
        pagesize=page_size,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=title,
    )
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
    )
    header_style = ParagraphStyle(
        "HeaderCell",
        parent=cell_style,
        fontName="Helvetica-Bold",
    )

    if not rows:
        rows = [["(Data kosong)"]]

    max_cols = max((len(r) for r in rows), default=1)
    usable_width = page_size[0] - 24 * mm
    col_width = usable_width / max(max_cols, 1)

    formatted_rows = []
    for r_idx, row in enumerate(rows):
        padded = list(row) + [""] * (max_cols - len(row))
        style_used = header_style if r_idx == 0 else cell_style
        formatted_rows.append([Paragraph(escape(str(cell)), style_used) for cell in padded])

    table = Table(formatted_rows, colWidths=[col_width] * max_cols, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F5EFE0")),
                ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#181715")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    doc.build([table])
    return dest
