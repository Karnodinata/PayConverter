"""Pengujian integrasi otomatis seluruh jalur konversi dokumen PayConvert."""

from __future__ import annotations

import json
from pathlib import Path
from docx import Document
import pymupdf
from PIL import Image
from pptx import Presentation
import pytest

from payconvert.api import FILE_DIALOG_TYPES
from payconvert.engine import execute_batch
from payconvert.models import ConversionRequest, get_common_targets


def _make_sample_pdf(path: Path) -> Path:
    """Membuat PDF 2 halaman berisi teks dan kotak tabel untuk pengujian."""
    doc = pymupdf.open()
    p1 = doc.new_page()
    p1.insert_text((50, 60), "Laporan Bulanan PayConvert", fontsize=16)
    p1.insert_text((50, 95), "Dokumen uji konversi lokal 100 persen offline.", fontsize=11)
    p2 = doc.new_page()
    p2.insert_text((50, 60), "Halaman Kedua Ringkasan Data", fontsize=14)
    doc.save(path)
    doc.close()
    return path


def _make_sample_docx(path: Path) -> Path:
    """Membuat file DOCX berisi heading, paragraf, dan tabel."""
    doc = Document()
    doc.add_heading("Dokumen Uji Word", level=1)
    doc.add_paragraph("Paragraf pertama untuk konversi lintas format.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Produk"
    table.cell(0, 1).text = "Status"
    table.cell(1, 0).text = "PayConvert"
    table.cell(1, 1).text = "Offline"
    doc.save(str(path))
    return path


def _make_sample_pptx(path: Path) -> Path:
    """Membuat file PPTX 2 slide untuk uji konversi presentasi."""
    pres = Presentation()
    layout = pres.slide_layouts[1]
    slide = pres.slides.add_slide(layout)
    slide.shapes.title.text = "Presentasi PayConvert"
    slide.placeholders[1].text = "Poin pengujian otomatis."
    pres.save(str(path))
    return path


def _make_rgba_png(path: Path) -> Path:
    """Membuat gambar PNG RGBA transparan untuk menguji perataan kanal alpha."""
    img = Image.new("RGBA", (180, 120), (255, 92, 26, 180))
    img.save(path, format="PNG")
    return path


def test_pdf_conversions_and_tools(tmp_path: Path) -> None:
    """Memastikan PDF dapat dikonversi ke DOCX, TXT, MD, HTML, PNG, XLSX, serta Split/Compress."""
    src_pdf = _make_sample_pdf(tmp_path / "sample.pdf")
    out_dir = tmp_path / "out_pdf"

    for fmt in ("docx", "txt", "md", "html", "png", "xlsx", "csv"):
        res = execute_batch(
            ConversionRequest(
                input_paths=[str(src_pdf)],
                target_format=fmt,
                output_dir=str(out_dir),
            )
        )
        assert res.succeeded == 1, f"Gagal konversi PDF -> {fmt}: {res.outcomes}"
        for created in res.outcomes[0].output_paths:
            assert Path(created).exists() and Path(created).stat().st_size > 0

    split_res = execute_batch(
        ConversionRequest(
            input_paths=[str(src_pdf)],
            target_format="pdf",
            output_dir=str(out_dir),
            mode="split_pdf",
            page_range="2",
        )
    )
    assert split_res.succeeded == 1
    with pymupdf.open(split_res.outcomes[0].output_paths[0]) as split_doc:
        assert split_doc.page_count == 1

    comp_res = execute_batch(
        ConversionRequest(
            input_paths=[str(src_pdf)],
            target_format="pdf",
            output_dir=str(out_dir),
            mode="compress_pdf",
        )
    )
    assert comp_res.succeeded == 1


def test_word_and_markup_conversions(tmp_path: Path) -> None:
    """Memastikan konversi DOCX, Markdown, TXT, dan HTML berjalan mulus."""
    src_docx = _make_sample_docx(tmp_path / "proposal.docx")
    out_dir = tmp_path / "out_doc"

    for fmt in ("pdf", "txt", "md", "html"):
        res = execute_batch(
            ConversionRequest(
                input_paths=[str(src_docx)],
                target_format=fmt,
                output_dir=str(out_dir),
            )
        )
        assert res.succeeded == 1, f"Gagal DOCX -> {fmt}: {res.outcomes}"

    md_file = tmp_path / "catatan.md"
    md_file.write_text("# Judul\n\n- Item satu\n- Item dua\n", encoding="utf-8")
    for fmt in ("pdf", "docx", "html", "txt"):
        res = execute_batch(
            ConversionRequest(
                input_paths=[str(md_file)],
                target_format=fmt,
                output_dir=str(out_dir),
            )
        )
        assert res.succeeded == 1, f"Gagal MD -> {fmt}: {res.outcomes}"


def test_spreadsheet_semicolon_csv_and_json(tmp_path: Path) -> None:
    """Menguji CSV titik-koma (format Excel Indonesia) <-> XLSX <-> JSON <-> PDF."""
    csv_semi = tmp_path / "data_indo.csv"
    csv_semi.write_text("Nama;Divisi;Skor\nAndi;Riset;95\nSiti;Produk;98\n", encoding="utf-8")
    out_dir = tmp_path / "out_sheet"

    to_xlsx = execute_batch(
        ConversionRequest([str(csv_semi)], "xlsx", str(out_dir))
    )
    assert to_xlsx.succeeded == 1
    xlsx_path = to_xlsx.outcomes[0].output_paths[0]

    for fmt in ("json", "csv", "tsv", "md", "html", "pdf"):
        res = execute_batch(
            ConversionRequest([xlsx_path], fmt, str(out_dir))
        )
        assert res.succeeded == 1, f"Gagal XLSX -> {fmt}: {res.outcomes}"

    json_out = Path(out_dir / "data_indo.json")
    parsed = json.loads(json_out.read_text(encoding="utf-8"))
    assert parsed[0]["Nama"] == "Andi"
    assert parsed[1]["Divisi"] == "Produk"


def test_presentation_and_image_and_merge(tmp_path: Path) -> None:
    """Menguji PPTX -> PDF/MD, Gambar RGBA -> JPG/PDF/DOCX/ICO, serta Merge PDF+PNG."""
    pptx_path = _make_sample_pptx(tmp_path / "deck.pptx")
    png_path = _make_rgba_png(tmp_path / "grafik.png")
    pdf_path = _make_sample_pdf(tmp_path / "lampiran.pdf")
    out_dir = tmp_path / "out_media"

    for fmt in ("pdf", "md", "txt"):
        res = execute_batch(ConversionRequest([str(pptx_path)], fmt, str(out_dir)))
        assert res.succeeded == 1, f"Gagal PPTX -> {fmt}: {res.outcomes}"

    for fmt in ("jpg", "webp", "ico", "pdf", "docx"):
        res = execute_batch(ConversionRequest([str(png_path)], fmt, str(out_dir)))
        assert res.succeeded == 1, f"Gagal PNG -> {fmt}: {res.outcomes}"

    merge_res = execute_batch(
        ConversionRequest(
            input_paths=[str(pdf_path), str(png_path)],
            target_format="pdf",
            output_dir=str(out_dir),
            mode="merge_pdf",
        )
    )
    assert merge_res.succeeded == 1
    with pymupdf.open(merge_res.outcomes[0].output_paths[0]) as merged_doc:
        assert merged_doc.page_count == 3


def test_edge_cases_and_no_overwrite(tmp_path: Path) -> None:
    """Memastikan file kosong/hilang tidak crash dan duplikasi tidak menimpa file lama."""
    empty_file = tmp_path / "kosong.txt"
    empty_file.write_bytes(b"")
    valid_txt = tmp_path / "isi.txt"
    valid_txt.write_text("Halo dunia offline!", encoding="utf-8")

    res = execute_batch(
        ConversionRequest(
            input_paths=[str(empty_file), str(tmp_path / "hilang.txt"), str(valid_txt)],
            target_format="pdf",
            output_dir=str(tmp_path),
        )
    )
    assert res.succeeded == 1
    assert res.failed == 2

    second = execute_batch(
        ConversionRequest([str(valid_txt)], "pdf", str(tmp_path))
    )
    assert second.succeeded == 1
    assert second.outcomes[0].output_paths[0] != res.outcomes[2].output_paths[0]
    assert "pdf" in get_common_targets(["docx", "xlsx"])


def test_file_dialog_filters_valid() -> None:
    """Memastikan seluruh filter dialog file lolos parser regex ketat pywebview."""
    import webview.util as wv_util

    for item in FILE_DIALOG_TYPES:
        desc, pattern = wv_util.parse_file_type(item)
        assert desc
        assert pattern.startswith("*")
