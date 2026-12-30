"""Otomasi Microsoft Office COM terisolasi (DispatchEx) tanpa mengganggu aplikasi user."""

from __future__ import annotations

from pathlib import Path
from typing import Any

WORD_FORMAT_MAP: dict[str, int] = {
    "doc": 0,
    "rtf": 6,
    "txt": 7,
    "html": 8,
    "docx": 16,
    "pdf": 17,
    "odt": 23,
}

PPT_FORMAT_MAP: dict[str, int] = {
    "jpg": 17,
    "png": 18,
    "pptx": 24,
    "pdf": 32,
}


def _init_com() -> tuple[Any, Any]:
    """Menginisialisasi COM pada thread aktif dan mengembalikan modul pythoncom & win32com."""
    import pythoncom
    import win32com.client

    pythoncom.CoInitialize()
    return pythoncom, win32com.client


def word_convert(source: Path, dest: Path, target_ext: str) -> bool:
    """Mengonversi dokumen teks via instance Microsoft Word terisolasi."""
    fmt_code = WORD_FORMAT_MAP.get(target_ext.lower())
    if fmt_code is None:
        return False

    pythoncom = None
    word_app = None
    doc = None
    try:
        pythoncom, client = _init_com()
        word_app = client.DispatchEx("Word.Application")
        word_app.Visible = False
        word_app.DisplayAlerts = 0
        doc = word_app.Documents.Open(
            str(source.resolve()),
            ConfirmConversions=False,
            ReadOnly=True,
            AddToRecentFiles=False,
        )
        doc.SaveAs2(str(dest.resolve()), FileFormat=fmt_code)
        return dest.exists()
    except Exception:
        return False
    finally:
        _safe_close_com(doc, word_app, pythoncom, save_changes_arg=0)


def excel_export_pdf(source: Path, dest: Path) -> bool:
    """Mengekspor spreadsheet Excel ke PDF rapi (fit lebar halaman) via COM terisolasi."""
    pythoncom = None
    excel_app = None
    workbook = None
    try:
        pythoncom, client = _init_com()
        excel_app = client.DispatchEx("Excel.Application")
        excel_app.Visible = False
        excel_app.DisplayAlerts = False
        workbook = excel_app.Workbooks.Open(str(source.resolve()), ReadOnly=True)
        for sheet in workbook.Worksheets:
            sheet.PageSetup.Zoom = False
            sheet.PageSetup.FitToPagesWide = 1
            sheet.PageSetup.FitToPagesTall = False
        workbook.ExportAsFixedFormat(0, str(dest.resolve()))
        return dest.exists()
    except Exception:
        return False
    finally:
        _safe_close_com(workbook, excel_app, pythoncom, save_changes_arg=False)


def powerpoint_convert(source: Path, dest: Path, target_ext: str) -> list[Path]:
    """Mengonversi file PPT/PPTX ke PDF, PPTX, atau kumpulan gambar slide."""
    ext = target_ext.lower()
    fmt_code = PPT_FORMAT_MAP.get(ext)
    if fmt_code is None:
        return []

    pythoncom = None
    ppt_app = None
    presentation = None
    try:
        pythoncom, client = _init_com()
        ppt_app = client.DispatchEx("PowerPoint.Application")
        presentation = ppt_app.Presentations.Open(
            str(source.resolve()),
            ReadOnly=1,
            Untitled=0,
            WithWindow=0,
        )
        presentation.SaveAs(str(dest.resolve()), fmt_code)
        if ext in ("png", "jpg") and dest.is_dir():
            return sorted(p for p in dest.iterdir() if p.is_file())
        return [dest] if dest.exists() else []
    except Exception:
        return []
    finally:
        _safe_close_ppt(presentation, ppt_app, pythoncom)


def _safe_close_com(doc_obj: Any, app_obj: Any, pythoncom_mod: Any, save_changes_arg: Any) -> None:
    """Menutup dokumen dan melepas proxy COM Word/Excel sebelum CoUninitialize."""
    import gc

    if doc_obj is not None:
        try:
            doc_obj.Close(save_changes_arg)
        except Exception:
            pass
    if app_obj is not None:
        try:
            app_obj.Quit()
        except Exception:
            pass
    del doc_obj
    del app_obj
    gc.collect()
    if pythoncom_mod is not None:
        try:
            pythoncom_mod.CoUninitialize()
        except Exception:
            pass


def _safe_close_ppt(pres_obj: Any, app_obj: Any, pythoncom_mod: Any) -> None:
    """Menutup presentasi dan melepas proxy COM PowerPoint dengan aman."""
    import gc

    if pres_obj is not None:
        try:
            pres_obj.Close()
        except Exception:
            pass
    if app_obj is not None:
        try:
            app_obj.Quit()
        except Exception:
            pass
    del pres_obj
    del app_obj
    gc.collect()
    if pythoncom_mod is not None:
        try:
            pythoncom_mod.CoUninitialize()
        except Exception:
            pass
