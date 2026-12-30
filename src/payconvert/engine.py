"""Dispatcher utama konversi batch dan perkakas khusus PDF."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from payconvert.converters.doc_ops import WORD_FAMILY, convert_document
from payconvert.converters.pdf_ops import (
    compress_pdf_document,
    convert_from_pdf,
    merge_files_to_pdf,
    split_pdf_document,
)
from payconvert.converters.sheet_ops import convert_spreadsheet
from payconvert.converters.slide_img_ops import convert_image, convert_presentation
from payconvert.models import (
    IMAGE_EXTENSIONS,
    BatchSummary,
    ConversionRequest,
    FileOutcome,
)
from payconvert.utils import ConversionError, validate_input_file

DOC_EXTENSIONS = WORD_FAMILY | {"txt", "md", "html", "htm"}
SHEET_EXTENSIONS = frozenset({"xlsx", "xls", "csv", "tsv", "json"})
SLIDE_EXTENSIONS = frozenset({"pptx", "ppt"})

ProgressCallback = Callable[[int, int, str], None]


def convert_single_file(source: Path, target_ext: str, output_dir: Path | None) -> list[Path]:
    """Mengarahkan satu file ke konverter kategori yang tepat."""
    src_ext = source.suffix.lower().lstrip(".")
    dst_ext = target_ext.lower().lstrip(".")

    if src_ext == dst_ext:
        raise ConversionError(f"Format sumber dan tujuan sama (.{src_ext}).")
    if src_ext == "pdf":
        return convert_from_pdf(source, dst_ext, output_dir)
    if src_ext in DOC_EXTENSIONS:
        return convert_document(source, dst_ext, output_dir)
    if src_ext in SHEET_EXTENSIONS:
        return convert_spreadsheet(source, dst_ext, output_dir)
    if src_ext in SLIDE_EXTENSIONS:
        return convert_presentation(source, dst_ext, output_dir)
    if src_ext in IMAGE_EXTENSIONS:
        return convert_image(source, dst_ext, output_dir)
    raise ConversionError(f"Ekstensi file .{src_ext} belum didukung.")


def execute_batch(
    request: ConversionRequest,
    on_progress: ProgressCallback | None = None,
) -> BatchSummary:
    """Menjalankan batch konversi atau mode perkakas PDF dengan batas error aman."""
    if not request.input_paths:
        return BatchSummary(total=0, succeeded=0, failed=0, output_folder="")

    out_dir = Path(request.output_dir).resolve() if request.output_dir else None

    if request.mode == "merge_pdf":
        return _execute_merge_mode(request.input_paths, out_dir, on_progress)

    outcomes: list[FileOutcome] = []
    total = len(request.input_paths)
    last_folder = str(out_dir) if out_dir else ""

    for idx, raw_path in enumerate(request.input_paths, start=1):
        name = Path(raw_path).name
        if on_progress:
            on_progress(idx, total, f"Memproses {name}...")

        outcome = _process_one_item(raw_path, request, out_dir)
        if outcome.output_paths and not last_folder:
            first_out = Path(outcome.output_paths[0])
            last_folder = str(first_out.parent)
        outcomes.append(outcome)

    succeeded = sum(1 for item in outcomes if item.success)
    failed = total - succeeded
    return BatchSummary(
        total=total,
        succeeded=succeeded,
        failed=failed,
        output_folder=last_folder,
        outcomes=outcomes,
    )


def _process_one_item(
    raw_path: str,
    request: ConversionRequest,
    out_dir: Path | None,
) -> FileOutcome:
    """Memproses satu item dalam batch dan menangkap seluruh kesalahan secara rapi."""
    fallback_name = Path(raw_path).name or raw_path
    try:
        src = validate_input_file(raw_path)
        if request.mode == "split_pdf":
            outputs = split_pdf_document(src, request.page_range, out_dir)
            msg = f"Berhasil dipecah ({len(outputs)} file)"
        elif request.mode == "compress_pdf":
            out_file, ratio_info = compress_pdf_document(src, out_dir)
            outputs = [out_file]
            msg = f"Terkompres: {ratio_info}"
        else:
            outputs = convert_single_file(src, request.target_format, out_dir)
            msg = (
                f"Selesai -> {outputs[0].name}"
                if len(outputs) == 1
                else f"Selesai ({len(outputs)} file)"
            )
        return FileOutcome(
            source_path=str(src),
            source_name=src.name,
            success=True,
            output_paths=[str(p) for p in outputs],
            message=msg,
        )
    except ConversionError as exc:
        return FileOutcome(
            source_path=raw_path,
            source_name=fallback_name,
            success=False,
            message=str(exc),
        )
    except Exception as exc:
        return FileOutcome(
            source_path=raw_path,
            source_name=fallback_name,
            success=False,
            message=f"Gagal: {exc}",
        )


def _execute_merge_mode(
    raw_paths: list[str],
    out_dir: Path | None,
    on_progress: ProgressCallback | None,
) -> BatchSummary:
    """Menjalankan penggabungan banyak PDF/gambar menjadi satu file PDF."""
    if on_progress:
        on_progress(1, 1, "Menggabungkan dokumen ke satu PDF...")
    try:
        sources = [validate_input_file(p) for p in raw_paths]
        merged_path = merge_files_to_pdf(sources, out_dir)
        outcome = FileOutcome(
            source_path=str(sources[0]),
            source_name=f"{len(sources)} file digabung",
            success=True,
            output_paths=[str(merged_path)],
            message=f"Tergabung -> {merged_path.name}",
        )
        return BatchSummary(
            total=1,
            succeeded=1,
            failed=0,
            output_folder=str(merged_path.parent),
            outcomes=[outcome],
        )
    except Exception as exc:
        outcome = FileOutcome(
            source_path=raw_paths[0],
            source_name="Merge PDF",
            success=False,
            message=str(exc),
        )
        return BatchSummary(
            total=1,
            succeeded=0,
            failed=1,
            output_folder=str(out_dir) if out_dir else "",
            outcomes=[outcome],
        )
