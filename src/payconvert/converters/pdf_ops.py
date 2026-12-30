"""Operasi konversi dari PDF serta fitur Merge, Split, dan Compress PDF."""

from __future__ import annotations

import csv
from pathlib import Path
import pymupdf
from openpyxl import Workbook
from PIL import Image

from payconvert.models import IMAGE_EXTENSIONS
from payconvert.utils import (
    ConversionError,
    build_unique_output_folder,
    build_unique_output_path,
    format_file_size,
)


def convert_from_pdf(source: Path, target_ext: str, output_dir: Path | None) -> list[Path]:
    """Mengarahkan file PDF ke konverter format tujuan yang sesuai."""
    ext = target_ext.lower()
    _ensure_pdf_unlocked(source)

    if ext == "docx":
        return [_pdf_to_docx(source, output_dir)]
    if ext in ("txt", "md", "html"):
        return [_pdf_to_text_like(source, ext, output_dir)]
    if ext in ("png", "jpg", "webp"):
        return _pdf_to_images(source, ext, output_dir)
    if ext in ("xlsx", "csv"):
        return [_pdf_to_tabular(source, ext, output_dir)]
    raise ConversionError(f"Konversi PDF ke .{ext} belum didukung.")


def _ensure_pdf_unlocked(source: Path) -> None:
    """Memastikan PDF tidak dikunci password sebelum diproses."""
    with pymupdf.open(source) as doc:
        if doc.needs_pass:
            raise ConversionError(f"PDF terkunci password: {source.name}")
        if doc.page_count == 0:
            raise ConversionError(f"PDF tidak memiliki halaman: {source.name}")


def _pdf_to_docx(source: Path, output_dir: Path | None) -> Path:
    """Mengonversi PDF ke dokumen Word (.docx) menggunakan pdf2docx."""
    from pdf2docx import Converter

    dest = build_unique_output_path(source, "docx", output_dir)
    converter = Converter(str(source))
    try:
        converter.convert(str(dest))
    finally:
        converter.close()
    if not dest.exists():
        raise ConversionError("Gagal membentuk file DOCX dari PDF.")
    return dest


def _pdf_to_text_like(source: Path, ext: str, output_dir: Path | None) -> Path:
    """Mengekstrak isi PDF menjadi TXT, Markdown, atau HTML."""
    dest = build_unique_output_path(source, ext, output_dir)
    parts: list[str] = []
    with pymupdf.open(source) as doc:
        for idx, page in enumerate(doc, start=1):
            if ext == "html":
                parts.append(f"<section class='page'><h3>Halaman {idx}</h3>{page.get_text('html')}</section>")
            elif ext == "md":
                parts.append(f"## Halaman {idx}\n\n{page.get_text('text').strip()}\n")
            else:
                parts.append(f"--- Halaman {idx} ---\n{page.get_text('text').strip()}\n")

    if ext == "html":
        body = "\n".join(parts)
        content = f"<!DOCTYPE html><html lang='id'><head><meta charset='utf-8'><title>{source.stem}</title></head><body>{body}</body></html>"
    else:
        content = "\n".join(parts)
    dest.write_text(content, encoding="utf-8")
    return dest


def _pdf_to_images(source: Path, ext: str, output_dir: Path | None) -> list[Path]:
    """Merender halaman PDF menjadi gambar resolusi tinggi (200 DPI)."""
    outputs: list[Path] = []
    pil_fmt = "JPEG" if ext == "jpg" else ext.upper()

    with pymupdf.open(source) as doc:
        single_page = doc.page_count == 1
        target_folder = (
            None if single_page else build_unique_output_folder(source, output_dir, ext)
        )
        for idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=200, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            if single_page:
                out_path = build_unique_output_path(source, ext, output_dir)
            else:
                assert target_folder is not None
                out_path = target_folder / f"halaman_{idx:03d}.{ext}"
            img.save(out_path, format=pil_fmt, quality=92)
            outputs.append(out_path)
    return outputs


def _extract_pdf_rows(source: Path) -> list[list[str]]:
    """Mengekstrak tabel dari halaman PDF atau fallback ke baris teks."""
    all_rows: list[list[str]] = []
    with pymupdf.open(source) as doc:
        for page in doc:
            finder = page.find_tables()
            if finder.tables:
                for table in finder.tables:
                    for row in table.extract():
                        all_rows.append(["" if cell is None else str(cell).strip() for cell in row])
            else:
                for line in page.get_text("text").splitlines():
                    if line.strip():
                        all_rows.append([col.strip() for col in line.split("  ") if col.strip()])
    return all_rows or [[""]]


def _pdf_to_tabular(source: Path, ext: str, output_dir: Path | None) -> Path:
    """Menyimpan ekstraksi tabel PDF ke XLSX atau CSV."""
    rows = _extract_pdf_rows(source)
    dest = build_unique_output_path(source, ext, output_dir)
    if ext == "csv":
        with dest.open("w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerows(rows)
        return dest

    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Ekstraksi PDF"
    for row in rows:
        ws.append(row)
    wb.save(dest)
    return dest


def merge_files_to_pdf(sources: list[Path], output_dir: Path | None) -> Path:
    """Menggabungkan beberapa file PDF dan/atau gambar menjadi satu file PDF utuh."""
    if len(sources) < 2:
        raise ConversionError("Pilih minimal 2 file PDF atau gambar untuk digabung.")

    dest = build_unique_output_path(sources[0], "pdf", output_dir, suffix="_merged")
    merged = pymupdf.open()
    try:
        for src in sources:
            ext = src.suffix.lower().lstrip(".")
            if ext == "pdf":
                _ensure_pdf_unlocked(src)
                with pymupdf.open(src) as part:
                    merged.insert_pdf(part)
            elif ext in IMAGE_EXTENSIONS:
                _append_image_page(merged, src)
            else:
                raise ConversionError(f"Merge hanya mendukung PDF & gambar, bukan .{ext}")
        merged.save(dest, garbage=3, deflate=True)
    finally:
        merged.close()
    return dest


def _append_image_page(target_doc: pymupdf.Document, image_path: Path) -> None:
    """Menambahkan satu file gambar sebagai halaman PDF baru."""
    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        buf_path = image_path
        width, height = rgb.size
    img_bytes = _image_to_png_bytes(buf_path)
    page = target_doc.new_page(width=float(width), height=float(height))
    page.insert_image(pymupdf.Rect(0, 0, float(width), float(height)), stream=img_bytes)


def _image_to_png_bytes(image_path: Path) -> bytes:
    """Mengubah gambar apa pun menjadi stream byte PNG RGB bersih."""
    import io

    with Image.open(image_path) as im:
        rgb = im.convert("RGB")
        buf = io.BytesIO()
        rgb.save(buf, format="PNG")
        return buf.getvalue()


def parse_page_selection(spec: str, total_pages: int) -> list[int]:
    """Mengurai string rentang halaman (misal '1-3, 5') ke daftar indeks berbasis-0."""
    cleaned = spec.strip().lower()
    if not cleaned or cleaned in ("all", "semua", "*"):
        return list(range(total_pages))

    indices: list[int] = []
    for token in cleaned.split(","):
        part = token.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", maxsplit=1)
            if not (bounds[0].strip().isdigit() and bounds[1].strip().isdigit()):
                raise ConversionError(f"Format rentang halaman tidak valid: '{part}'")
            start_p, end_p = int(bounds[0]), int(bounds[1])
        else:
            if not part.isdigit():
                raise ConversionError(f"Nomor halaman tidak valid: '{part}'")
            start_p = end_p = int(part)

        if start_p < 1 or end_p > total_pages or start_p > end_p:
            raise ConversionError(
                f"Halaman {part} di luar batas dokumen (1-{total_pages})."
            )
        for p_num in range(start_p - 1, end_p):
            if p_num not in indices:
                indices.append(p_num)
    if not indices:
        raise ConversionError("Rentang halaman kosong.")
    return indices


def split_pdf_document(source: Path, page_range: str, output_dir: Path | None) -> list[Path]:
    """Mengekstrak rentang halaman PDF atau memecah semua halaman menjadi file terpisah."""
    _ensure_pdf_unlocked(source)
    with pymupdf.open(source) as doc:
        total = doc.page_count
        raw = page_range.strip().lower()
        split_each = not raw or raw in ("all", "semua", "*")
        selected = parse_page_selection(page_range, total)

        if not split_each:
            dest = build_unique_output_path(source, "pdf", output_dir, suffix="_extract")
            out_doc = pymupdf.open()
            try:
                for p_idx in selected:
                    out_doc.insert_pdf(doc, from_page=p_idx, to_page=p_idx)
                out_doc.save(dest, garbage=3, deflate=True)
            finally:
                out_doc.close()
            return [dest]

        folder = build_unique_output_folder(source, output_dir, "split")
        outputs: list[Path] = []
        for p_idx in selected:
            part_path = folder / f"{source.stem}_hal_{p_idx + 1:03d}.pdf"
            single = pymupdf.open()
            try:
                single.insert_pdf(doc, from_page=p_idx, to_page=p_idx)
                single.save(part_path, garbage=3, deflate=True)
            finally:
                single.close()
            outputs.append(part_path)
        return outputs


def compress_pdf_document(source: Path, output_dir: Path | None) -> tuple[Path, str]:
    """Mengompres struktur stream dan objek sampah pada file PDF."""
    _ensure_pdf_unlocked(source)
    before_bytes = source.stat().st_size
    dest = build_unique_output_path(source, "pdf", output_dir, suffix="_compressed")
    with pymupdf.open(source) as doc:
        doc.save(dest, garbage=4, deflate=True, clean=True)
    after_bytes = dest.stat().st_size
    info = f"{format_file_size(before_bytes)} -> {format_file_size(after_bytes)}"
    return dest, info
