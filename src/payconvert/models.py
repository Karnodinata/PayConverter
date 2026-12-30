"""Definisi model data dan matriks format konversi dokumen."""

from __future__ import annotations

from dataclasses import dataclass, field

# Pemetaan ekstensi sumber ke daftar format target yang didukung secara offline
CONVERSION_MATRIX: dict[str, list[str]] = {
    "pdf": ["docx", "txt", "md", "html", "xlsx", "csv", "png", "jpg", "webp"],
    "docx": ["pdf", "txt", "md", "html", "rtf", "odt", "doc"],
    "doc": ["pdf", "docx", "txt", "rtf", "odt", "html"],
    "rtf": ["pdf", "docx", "txt", "odt", "html"],
    "odt": ["pdf", "docx", "txt", "rtf", "html"],
    "txt": ["pdf", "docx", "md", "html"],
    "md": ["pdf", "docx", "html", "txt"],
    "html": ["pdf", "docx", "md", "txt"],
    "htm": ["pdf", "docx", "md", "txt"],
    "xlsx": ["pdf", "csv", "tsv", "json", "html", "md"],
    "xls": ["xlsx", "pdf", "csv", "tsv", "json", "html", "md"],
    "csv": ["xlsx", "pdf", "tsv", "json", "html", "md"],
    "tsv": ["xlsx", "csv", "pdf", "json", "html", "md"],
    "json": ["xlsx", "csv", "tsv", "md", "html", "pdf"],
    "pptx": ["pdf", "png", "jpg", "md", "txt"],
    "ppt": ["pdf", "pptx", "png", "jpg"],
    "png": ["pdf", "docx", "jpg", "webp", "bmp", "ico"],
    "jpg": ["pdf", "docx", "png", "webp", "bmp", "ico"],
    "jpeg": ["pdf", "docx", "png", "webp", "bmp", "ico"],
    "webp": ["pdf", "docx", "png", "jpg", "bmp", "ico"],
    "bmp": ["pdf", "docx", "png", "jpg", "webp", "ico"],
    "tiff": ["pdf", "docx", "png", "jpg", "webp"],
    "tif": ["pdf", "docx", "png", "jpg", "webp"],
}

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {"png", "jpg", "jpeg", "webp", "bmp", "tiff", "tif"}
)

CATEGORY_LABELS: dict[str, str] = {
    "pdf": "DOKUMEN PDF",
    "docx": "WORD",
    "doc": "WORD LAMA",
    "rtf": "RICH TEXT",
    "odt": "OPENDOC",
    "txt": "TEKS",
    "md": "MARKDOWN",
    "html": "WEB HTML",
    "htm": "WEB HTML",
    "xlsx": "EXCEL",
    "xls": "EXCEL LAMA",
    "csv": "DATA CSV",
    "tsv": "DATA TSV",
    "json": "DATA JSON",
    "pptx": "POWERPOINT",
    "ppt": "PPT LAMA",
}


def get_supported_targets(ext: str) -> list[str]:
    """Mengambil daftar format tujuan berdasarkan ekstensi file sumber."""
    clean = ext.lower().lstrip(".")
    return list(CONVERSION_MATRIX.get(clean, []))


def get_common_targets(extensions: list[str]) -> list[str]:
    """Menghitung irisan format tujuan yang valid untuk kumpulan file batch."""
    if not extensions:
        return []
    first_targets = get_supported_targets(extensions[0])
    common_set = set(first_targets)
    for ext in extensions[1:]:
        common_set &= set(get_supported_targets(ext))
    # Pertahankan urutan prioritas dari file pertama
    return [fmt for fmt in first_targets if fmt in common_set]


def get_category_label(ext: str) -> str:
    """Mengembalikan label singkat kategori file untuk tampilan badge UI."""
    clean = ext.lower().lstrip(".")
    if clean in IMAGE_EXTENSIONS:
        return "GAMBAR"
    return CATEGORY_LABELS.get(clean, clean.upper() or "FILE")


@dataclass(frozen=True)
class ConversionRequest:
    """Parameter tugas konversi tunggal atau operasi khusus PDF."""

    input_paths: list[str]
    target_format: str
    output_dir: str | None = None
    mode: str = "convert"  # "convert" | "merge_pdf" | "split_pdf" | "compress_pdf"
    page_range: str = ""


@dataclass
class FileOutcome:
    """Hasil konversi per file sumber."""

    source_path: str
    source_name: str
    success: bool
    output_paths: list[str] = field(default_factory=list)
    message: str = ""


@dataclass
class BatchSummary:
    """Ringkasan hasil eksekusi batch untuk dikirim kembali ke antarmuka."""

    total: int
    succeeded: int
    failed: int
    output_folder: str
    outcomes: list[FileOutcome] = field(default_factory=list)
