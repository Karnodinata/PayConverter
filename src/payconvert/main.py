"""Titik masuk utama aplikasi desktop PayConvert berbasis PyWebView."""

from __future__ import annotations

from typing import Any
import webview
from webview.dom import DOMEventHandler

from payconvert import __app_name__, __version__
from payconvert.api import PayConvertApi
from payconvert.utils import resolve_resource_path


def _attach_drag_and_drop(window: webview.Window, api: PayConvertApi) -> None:
    """Memasang listener drag-and-drop native agar path penuh file terbaca di Windows."""

    def on_dragover(_event: dict[str, Any]) -> None:
        return None

    def on_drop(event: dict[str, Any]) -> None:
        transfer = event.get("dataTransfer") or {}
        files = transfer.get("files") or []
        paths: list[str] = []
        for item in files:
            full_path = item.get("pywebviewFullPath")
            if full_path:
                paths.append(str(full_path))
        if paths:
            api.notify_dropped_paths(paths)

    doc_events = window.dom.document.events
    doc_events.dragover += DOMEventHandler(on_dragover, True, True)
    doc_events.drop += DOMEventHandler(on_drop, True, True)


def run_app() -> None:
    """Membuka jendela utama aplikasi PayConvert secara lokal (100% offline)."""
    api = PayConvertApi()
    index_path = resolve_resource_path("ui/index.html")
    icon_path = resolve_resource_path("ui/assets/icon.ico")

    window = webview.create_window(
        title=f"{__app_name__} v{__version__} — Offline Document Converter",
        url=str(index_path),
        js_api=api,
        width=920,
        height=740,
        min_size=(760, 620),
        background_color="#F4EFE1",
        text_select=False,
    )
    if window is None:
        raise RuntimeError("Gagal menginisialisasi jendela desktop PayConvert.")

    api.bind_window(window)
    webview.start(
        func=_attach_drag_and_drop,
        args=(window, api),
        debug=False,
        private_mode=True,
        icon=str(icon_path) if icon_path.exists() else None,
    )


if __name__ == "__main__":
    run_app()
