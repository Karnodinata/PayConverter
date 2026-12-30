"""Jembatan API Python <-> JavaScript untuk jendela desktop PyWebView."""

from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path
from typing import Any
import webview

from payconvert.engine import execute_batch
from payconvert.models import (
    CONVERSION_MATRIX,
    ConversionRequest,
    get_category_label,
    get_common_targets,
    get_supported_targets,
)
from payconvert.utils import format_file_size

FILE_DIALOG_TYPES = (
    "Semua Dokumen (*.pdf;*.docx;*.doc;*.rtf;*.odt;*.xlsx;*.xls;*.csv;*.tsv;"
    "*.json;*.pptx;*.ppt;*.txt;*.md;*.html;*.htm;*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tiff;*.tif)",
    "Dokumen PDF (*.pdf)",
    "Word dan Teks (*.docx;*.doc;*.rtf;*.odt;*.txt;*.md;*.html;*.htm)",
    "Excel dan Data (*.xlsx;*.xls;*.csv;*.tsv;*.json)",
    "Presentasi (*.pptx;*.ppt)",
    "Gambar (*.png;*.jpg;*.jpeg;*.webp;*.bmp;*.tiff;*.tif)",
    "Semua File (*.*)",
)


class PayConvertApi:
    """API publik yang diekspos ke frontend JavaScript melalui window.pywebview.api."""

    def __init__(self) -> None:
        self._window: webview.Window | None = None

    def bind_window(self, window: webview.Window) -> None:
        """Menyimpan referensi jendela aktif untuk dialog file dan notifikasi progres."""
        self._window = window

    def pick_files(self) -> list[dict[str, Any]]:
        """Membuka dialog pilih banyak file asli Windows dan mengembalikan metadatanya."""
        if self._window is None:
            return []
        selected = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            allow_multiple=True,
            file_types=FILE_DIALOG_TYPES,
        )
        if not selected:
            return []
        paths = [str(item) for item in selected]
        return self.inspect_paths(paths)

    def pick_output_folder(self) -> str:
        """Membuka dialog pilih folder output asli Windows."""
        if self._window is None:
            return ""
        selected = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if not selected:
            return ""
        folder = selected[0] if isinstance(selected, (list, tuple)) else str(selected)
        return str(folder)

    def inspect_paths(self, raw_paths: list[str]) -> list[dict[str, Any]]:
        """Memvalidasi daftar path file dan menyiapkan informasi tampilan kartu UI."""
        items: list[dict[str, Any]] = []
        for raw in raw_paths:
            info = _build_file_item(raw)
            if info is not None:
                items.append(info)
        return items

    def get_target_options(self, extensions: list[str]) -> list[str]:
        """Menghitung daftar format output yang valid untuk kumpulan ekstensi input."""
        return get_common_targets(extensions)

    def start_conversion(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Menjalankan proses konversi batch dan mengirim pembaruan progres ke UI."""
        req = ConversionRequest(
            input_paths=[str(p) for p in payload.get("input_paths", [])],
            target_format=str(payload.get("target_format", "")).lower(),
            output_dir=(str(payload["output_dir"]) if payload.get("output_dir") else None),
            mode=str(payload.get("mode", "convert")),
            page_range=str(payload.get("page_range", "")),
        )
        summary = execute_batch(req, on_progress=self._push_progress)
        return asdict(summary)

    def open_folder(self, folder_path: str) -> bool:
        """Membuka folder hasil konversi di Windows Explorer secara aman."""
        if not folder_path:
            return False
        target = Path(folder_path).resolve()
        if target.is_file():
            target = target.parent
        if not target.exists() or not target.is_dir():
            return False
        os.startfile(str(target))
        return True

    def notify_dropped_paths(self, paths: list[str]) -> None:
        """Mengirim daftar file hasil drag-and-drop dari event native ke state UI."""
        if self._window is None or not paths:
            return
        items = self.inspect_paths(paths)
        if not items:
            return
        encoded = json.dumps(items, ensure_ascii=False)
        self._window.evaluate_js(f"window.__onNativeFilesDropped({encoded});")

    def _push_progress(self, current: int, total: int, label: str) -> None:
        """Memperbarui indikator progres di antarmuka selama batch berjalan."""
        if self._window is None:
            return
        packet = json.dumps(
            {"current": current, "total": total, "label": label},
            ensure_ascii=False,
        )
        try:
            self._window.evaluate_js(f"window.__onConvertProgress({packet});")
        except Exception:
            pass


def _build_file_item(raw_path: str) -> dict[str, Any] | None:
    """Membaca metadata satu file jika didukung oleh matriks konversi."""
    try:
        path = Path(raw_path).resolve()
        if not path.exists() or not path.is_file():
            return None
        ext = path.suffix.lower().lstrip(".")
        size_bytes = path.stat().st_size
        supported = ext in CONVERSION_MATRIX
        return {
            "path": str(path),
            "name": path.name,
            "ext": ext,
            "category": get_category_label(ext),
            "size_bytes": size_bytes,
            "size_label": format_file_size(size_bytes),
            "supported": supported,
            "targets": get_supported_targets(ext),
        }
    except Exception:
        return None
