"""Fungsi utilitas validasi file, pembacaan teks aman, dan penamaan path output."""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path


class ConversionError(Exception):
    """Kesalahan terkendali selama validasi atau proses konversi dokumen."""


def resolve_resource_path(relative_path: str) -> Path:
    """Menentukan lokasi file aset baik saat mode dev maupun frozen PyInstaller."""
    base_dir = getattr(sys, "_MEIPASS", None)
    if base_dir:
        return Path(base_dir) / "payconvert" / relative_path
    return Path(__file__).resolve().parent / relative_path


def validate_input_file(raw_path: str) -> Path:
    """Memastikan path sumber valid, benar-benar ada, dan tidak kosong."""
    if not raw_path or not raw_path.strip():
        raise ConversionError("Path file kosong.")
    path = Path(raw_path).resolve()
    if not path.exists():
        raise ConversionError(f"File tidak ditemukan: {path.name}")
    if not path.is_file():
        raise ConversionError(f"Bukan file reguler: {path.name}")
    if path.stat().st_size == 0:
        raise ConversionError(f"File kosong (0 byte): {path.name}")
    return path


def sanitize_stem(stem: str) -> str:
    """Membersihkan karakter ilegal Windows pada nama dasar file output."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", stem).strip(" .")
    return cleaned or "dokumen_hasil"


def build_unique_output_path(
    source: Path,
    target_ext: str,
    output_dir: Path | None = None,
    suffix: str = "",
) -> Path:
    """Membuat path file output unik agar tidak pernah menimpa file yang sudah ada."""
    dest_folder = (output_dir.resolve() if output_dir else source.parent.resolve())
    dest_folder.mkdir(parents=True, exist_ok=True)

    clean_ext = target_ext.lower().lstrip(".")
    base_stem = sanitize_stem(f"{source.stem}{suffix}")
    candidate = dest_folder / f"{base_stem}.{clean_ext}"

    counter = 1
    while candidate.exists() or candidate.resolve() == source.resolve():
        candidate = dest_folder / f"{base_stem}_{counter}.{clean_ext}"
        counter += 1
    return candidate


def build_unique_output_folder(
    source: Path,
    output_dir: Path | None,
    folder_suffix: str,
) -> Path:
    """Membuat sub-folder output unik untuk konversi multi-halaman (misal PDF ke PNG)."""
    parent_dir = (output_dir.resolve() if output_dir else source.parent.resolve())
    parent_dir.mkdir(parents=True, exist_ok=True)

    base_name = sanitize_stem(f"{source.stem}_{folder_suffix}")
    candidate = parent_dir / base_name
    counter = 1
    while candidate.exists():
        candidate = parent_dir / f"{base_name}_{counter}"
        counter += 1
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def read_text_with_fallback(path: Path) -> str:
    """Membaca teks dari berbagai encoding umum Windows tanpa gagal decode."""
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def detect_csv_delimiter(sample_text: str) -> str:
    """Mendeteksi pemisah kolom CSV (; atau , atau tab) secara otomatis."""
    preview = "\n".join(sample_text.splitlines()[:15])
    if not preview.strip():
        return ","
    try:
        dialect = csv.Sniffer().sniff(preview, delimiters=",;\t|")
        return dialect.delimiter
    except csv.Error:
        counts = {delim: preview.count(delim) for delim in (";", ",", "\t")}
        best = max(counts, key=lambda key: counts[key])
        return best if counts[best] > 0 else ","


def format_file_size(size_bytes: int) -> str:
    """Memformat ukuran byte menjadi string ringkas KB/MB."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"
