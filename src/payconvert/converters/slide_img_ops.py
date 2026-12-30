"""Konverter presentasi (PPTX/PPT) dan gambar (PNG, JPG, WEBP, BMP, TIFF, ICO)."""

from __future__ import annotations

import io
from pathlib import Path
from docx import Document
from docx.shared import Inches
import pymupdf
from PIL import Image
from pptx import Presentation

from payconvert.converters.office_com import powerpoint_convert
from payconvert.converters.pdf_render import render_paragraphs_to_pdf
from payconvert.utils import (
    ConversionError,
    build_unique_output_folder,
    build_unique_output_path,
)

PIL_FORMAT_MAP: dict[str, str] = {
    "png": "PNG",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "webp": "WEBP",
    "bmp": "BMP",
    "ico": "ICO",
}


def convert_presentation(source: Path, target_ext: str, output_dir: Path | None) -> list[Path]:
    """Mengonversi file PPTX/PPT ke PDF, gambar slide, Markdown, atau TXT."""
    src_ext = source.suffix.lower().lstrip(".")
    dst_ext = target_ext.lower().lstrip(".")

    if dst_ext in ("txt", "md") and src_ext == "pptx":
        dest = build_unique_output_path(source, dst_ext, output_dir)
        lines = _extract_pptx_lines(source, markdown_mode=(dst_ext == "md"))
        dest.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return [dest]

    if dst_ext in ("png", "jpg"):
        folder = build_unique_output_folder(source, output_dir, f"slides_{dst_ext}")
        slides = powerpoint_convert(source, folder, dst_ext)
        if not slides:
            raise ConversionError("Gagal mengekspor slide ke gambar via PowerPoint.")
        return slides

    if dst_ext in ("pdf", "pptx"):
        dest = build_unique_output_path(source, dst_ext, output_dir)
        converted = powerpoint_convert(source, dest, dst_ext)
        if converted:
            return converted
        if src_ext == "pptx" and dst_ext == "pdf":
            lines = _extract_pptx_lines(source, markdown_mode=True)
            return [render_paragraphs_to_pdf(source.stem, lines, dest)]
        raise ConversionError(f"Gagal mengonversi .{src_ext} ke .{dst_ext}.")

    raise ConversionError(f"Konversi presentasi .{src_ext} ke .{dst_ext} tidak didukung.")


def _extract_pptx_lines(source: Path, markdown_mode: bool) -> list[str]:
    """Mengekstrak teks slide, tabel, dan catatan pembicara dari PPTX."""
    pres = Presentation(str(source))
    lines: list[str] = []
    for idx, slide in enumerate(pres.slides, start=1):
        heading = f"## Slide {idx}" if markdown_mode else f"--- Slide {idx} ---"
        lines.append(heading)
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    txt = para.text.strip()
                    if txt:
                        prefix = "- " if markdown_mode and para.level > 0 else ""
                        lines.append(f"{prefix}{txt}")
            if shape.has_table:
                for row in shape.table.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                    lines.append(" | ".join(cells))
        lines.append("")
    return lines or ["(Presentasi kosong)"]


def convert_image(source: Path, target_ext: str, output_dir: Path | None) -> list[Path]:
    """Mengonversi gambar ke PDF, DOCX, atau format gambar lain (termasuk ICO)."""
    dst_ext = target_ext.lower().lstrip(".")
    dest = build_unique_output_path(source, dst_ext, output_dir)

    if dst_ext == "pdf":
        return [_image_to_pdf(source, dest)]
    if dst_ext == "docx":
        return [_image_to_docx(source, dest)]
    if dst_ext in PIL_FORMAT_MAP:
        return [_image_to_image(source, dest, dst_ext)]
    raise ConversionError(f"Konversi gambar ke .{dst_ext} tidak didukung.")


def _flatten_alpha_to_white(img: Image.Image) -> Image.Image:
    """Meratakan transparansi RGBA ke latar putih bersih untuk format non-transparan."""
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        white_bg = Image.new("RGB", rgba.size, (255, 255, 255))
        white_bg.paste(rgba, mask=rgba.split()[3])
        return white_bg
    return img.convert("RGB")


def _image_to_pdf(source: Path, dest: Path) -> Path:
    """Menyematkan gambar menjadi halaman PDF berkualitas tinggi via PyMuPDF."""
    with Image.open(source) as im:
        rgb = _flatten_alpha_to_white(im)
        width, height = rgb.size
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
        png_bytes = buf.getvalue()

    pdf = pymupdf.open()
    try:
        page = pdf.new_page(width=float(width), height=float(height))
        page.insert_image(pymupdf.Rect(0, 0, float(width), float(height)), stream=png_bytes)
        pdf.save(dest, deflate=True)
    finally:
        pdf.close()
    return dest


def _image_to_docx(source: Path, dest: Path) -> Path:
    """Menyisipkan gambar secara proporsional ke dokumen Word (.docx)."""
    with Image.open(source) as im:
        rgb = _flatten_alpha_to_white(im)
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
        buf.seek(0)
        width_px, _ = rgb.size

    doc = Document()
    max_inches = 6.0 if width_px > 500 else max(width_px / 96.0, 1.5)
    doc.add_picture(buf, width=Inches(max_inches))
    doc.save(str(dest))
    return dest


def _image_to_image(source: Path, dest: Path, dst_ext: str) -> Path:
    """Mengonversi gambar antar format raster dengan penanganan kanal alpha otomatis."""
    pil_fmt = PIL_FORMAT_MAP[dst_ext]
    with Image.open(source) as im:
        if dst_ext in ("jpg", "jpeg", "bmp"):
            ready = _flatten_alpha_to_white(im)
            ready.save(dest, format=pil_fmt, quality=93)
        elif dst_ext == "ico":
            rgba = im.convert("RGBA")
            rgba.save(dest, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        else:
            im.save(dest, format=pil_fmt)
    return dest
