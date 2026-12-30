"""Konverter dokumen teks: DOCX, DOC, RTF, ODT, TXT, Markdown, dan HTML."""

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape
from bs4 import BeautifulSoup
from docx import Document
import markdown as md_lib

from payconvert.converters.office_com import word_convert
from payconvert.converters.pdf_render import render_paragraphs_to_pdf
from payconvert.utils import (
    ConversionError,
    build_unique_output_path,
    read_text_with_fallback,
)

WORD_FAMILY = frozenset({"docx", "doc", "rtf", "odt"})


def convert_document(source: Path, target_ext: str, output_dir: Path | None) -> list[Path]:
    """Mengonversi dokumen teks lintas format melalui jalur COM atau murni Python."""
    src_ext = source.suffix.lower().lstrip(".")
    dst_ext = target_ext.lower().lstrip(".")
    dest = build_unique_output_path(source, dst_ext, output_dir)

    if src_ext in WORD_FAMILY:
        return [_convert_from_word_family(source, src_ext, dst_ext, dest)]
    if src_ext == "txt":
        return [_convert_from_txt(source, dst_ext, dest)]
    if src_ext == "md":
        return [_convert_from_markdown(source, dst_ext, dest)]
    if src_ext in ("html", "htm"):
        return [_convert_from_html(source, dst_ext, dest)]
    raise ConversionError(f"Format dokumen sumber .{src_ext} tidak dikenali.")


def _convert_from_word_family(source: Path, src_ext: str, dst_ext: str, dest: Path) -> Path:
    """Mengonversi keluarga dokumen Word via jalur cepat python-docx atau Word COM."""
    if src_ext == "docx" and dst_ext in ("md", "txt", "html"):
        if dst_ext == "md":
            dest.write_text(_docx_to_markdown(source), encoding="utf-8")
            return dest
        lines = _extract_docx_lines(source)
        content = "\n".join(lines) if dst_ext == "txt" else _lines_to_html(source.stem, lines)
        dest.write_text(content, encoding="utf-8")
        return dest

    if word_convert(source, dest, dst_ext):
        return dest

    if src_ext != "docx":
        raise ConversionError(f"Microsoft Word diperlukan untuk membaca file .{src_ext}.")

    if dst_ext == "pdf":
        return render_paragraphs_to_pdf(source.stem, _extract_docx_lines(source), dest)
    raise ConversionError(f"Gagal mengonversi .{src_ext} ke .{dst_ext}.")


def _extract_docx_lines(source: Path) -> list[str]:
    """Mengekstrak paragraf dan isi tabel dari file DOCX menggunakan python-docx."""
    doc = Document(str(source))
    lines: list[str] = []
    for para in doc.paragraphs:
        style_name = (para.style.name if para.style else "").lower()
        text = para.text.strip()
        if not text:
            lines.append("")
        elif "heading 1" in style_name:
            lines.append(f"# {text}")
        elif "heading 2" in style_name:
            lines.append(f"## {text}")
        else:
            lines.append(para.text)

    for table in doc.tables:
        lines.append("")
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
            lines.append(" | ".join(cells))
    return lines


def _docx_to_markdown(source: Path) -> str:
    """Mengubah struktur paragraf dan tabel DOCX menjadi teks Markdown."""
    doc = Document(str(source))
    blocks: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "").lower()
        if "heading 1" in style_name:
            blocks.append(f"# {text}")
        elif "heading 2" in style_name:
            blocks.append(f"## {text}")
        elif "heading 3" in style_name:
            blocks.append(f"### {text}")
        elif "list" in style_name:
            blocks.append(f"- {text}")
        else:
            blocks.append(text)

    for table in doc.tables:
        rows = [[c.text.strip().replace("\n", " ") for c in r.cells] for r in table.rows]
        if rows:
            blocks.append(_rows_to_md_table(rows))
    return "\n\n".join(blocks) + "\n"


def _rows_to_md_table(rows: list[list[str]]) -> str:
    """Memformat matriks baris menjadi tabel Markdown."""
    cols = max(len(r) for r in rows)
    header = rows[0] + [""] * (cols - len(rows[0]))
    sep = ["---"] * cols
    out = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(sep) + " |",
    ]
    for row in rows[1:]:
        padded = row + [""] * (cols - len(row))
        out.append("| " + " | ".join(padded) + " |")
    return "\n".join(out)


def _convert_from_txt(source: Path, dst_ext: str, dest: Path) -> Path:
    """Mengonversi file TXT ke PDF, DOCX, Markdown, atau HTML."""
    text = read_text_with_fallback(source)
    lines = text.splitlines()
    if dst_ext == "md":
        dest.write_text(text, encoding="utf-8")
        return dest
    if dst_ext == "html":
        dest.write_text(_lines_to_html(source.stem, lines), encoding="utf-8")
        return dest
    if dst_ext == "docx":
        return _write_lines_to_docx(lines, dest)
    if dst_ext == "pdf":
        return render_paragraphs_to_pdf(source.stem, lines, dest)
    raise ConversionError(f"Konversi TXT ke .{dst_ext} tidak didukung.")


def _convert_from_markdown(source: Path, dst_ext: str, dest: Path) -> Path:
    """Mengonversi file Markdown ke HTML, TXT, DOCX, atau PDF."""
    raw_md = read_text_with_fallback(source)
    html_fragment = md_lib.markdown(raw_md, extensions=["tables", "fenced_code"])

    if dst_ext == "html":
        full_html = _wrap_html_doc(source.stem, html_fragment)
        dest.write_text(full_html, encoding="utf-8")
        return dest

    plain_lines = _html_to_structured_lines(html_fragment)
    if dst_ext == "txt":
        dest.write_text("\n".join(plain_lines), encoding="utf-8")
        return dest
    if dst_ext == "docx":
        return _write_lines_to_docx(raw_md.splitlines(), dest)
    if dst_ext == "pdf":
        return render_paragraphs_to_pdf(source.stem, raw_md.splitlines(), dest)
    raise ConversionError(f"Konversi Markdown ke .{dst_ext} tidak didukung.")


def _convert_from_html(source: Path, dst_ext: str, dest: Path) -> Path:
    """Mengonversi file HTML ke PDF, DOCX, Markdown, atau TXT."""
    raw_html = read_text_with_fallback(source)
    lines = _html_to_structured_lines(raw_html)

    if dst_ext == "txt":
        dest.write_text("\n".join(line.lstrip("# ").strip() for line in lines), encoding="utf-8")
        return dest
    if dst_ext == "md":
        dest.write_text("\n\n".join(line for line in lines if line.strip()) + "\n", encoding="utf-8")
        return dest
    if dst_ext in ("pdf", "docx") and word_convert(source, dest, dst_ext):
        return dest
    if dst_ext == "docx":
        return _write_lines_to_docx(lines, dest)
    if dst_ext == "pdf":
        return render_paragraphs_to_pdf(source.stem, lines, dest)
    raise ConversionError(f"Konversi HTML ke .{dst_ext} tidak didukung.")


def _html_to_structured_lines(html_content: str) -> list[str]:
    """Mengurai HTML menjadi baris teks terstruktur dengan penanda heading."""
    soup = BeautifulSoup(html_content, "html.parser")
    for bad in soup(["script", "style"]):
        bad.decompose()

    lines: list[str] = []
    for elem in soup.find_all(["h1", "h2", "h3", "p", "li", "tr", "pre"]):
        txt = elem.get_text(" ", strip=True)
        if not txt:
            continue
        if elem.name == "h1":
            lines.append(f"# {txt}")
        elif elem.name in ("h2", "h3"):
            lines.append(f"## {txt}")
        elif elem.name == "li":
            lines.append(f"- {txt}")
        else:
            lines.append(txt)
    if not lines:
        fallback = soup.get_text("\n", strip=True)
        return fallback.splitlines() if fallback else [""]
    return lines


def _write_lines_to_docx(lines: list[str], dest: Path) -> Path:
    """Menulis baris teks berpenanda Markdown sederhana ke dokumen DOCX."""
    doc = Document()
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=3)
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:].strip(), level=2)
        elif stripped.startswith("# "):
            doc.add_heading(stripped[2:].strip(), level=1)
        elif stripped.startswith(("- ", "* ")):
            doc.add_paragraph(stripped[2:].strip(), style="List Bullet")
        else:
            doc.add_paragraph(line)
    doc.save(str(dest))
    return dest


def _lines_to_html(title: str, lines: list[str]) -> str:
    """Membungkus baris teks yang telah di-escape menjadi dokumen HTML5 aman."""
    paragraphs = [f"<p>{escape(line)}</p>" if line.strip() else "<br>" for line in lines]
    return _wrap_html_doc(title, "\n".join(paragraphs))


def _wrap_html_doc(title: str, body_html: str) -> str:
    """Menyusun kerangka HTML5 UTF-8 lengkap dengan tipografi dasar yang bersih."""
    safe_title = escape(title)
    return (
        "<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'>"
        f"<title>{safe_title}</title>"
        "<style>body{font-family:sans-serif;max-width:820px;margin:2rem auto;"
        "line-height:1.6;padding:0 1rem;color:#181715}"
        "table{border-collapse:collapse;width:100%}td,th{border:1px solid #181715;padding:6px}</style>"
        f"</head><body>{body_html}</body></html>"
    )
