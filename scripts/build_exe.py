"""Script pembangun executable Windows (PayConvert.exe) menggunakan PyInstaller."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
UI_SRC = ROOT_DIR / "src" / "payconvert" / "ui"
ICON_PATH = UI_SRC / "assets" / "icon.ico"
ENTRY_SCRIPT = ROOT_DIR / "run_payconvert.py"


def build_application() -> Path:
    """Memaketkan PayConvert menjadi folder aplikasi native Windows berkecepatan tinggi."""
    for folder_name in ("build", "dist"):
        target = ROOT_DIR / folder_name
        if target.exists():
            shutil.rmtree(target)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--name",
        "PayConvert",
        "--paths",
        str(ROOT_DIR / "src"),
        "--icon",
        str(ICON_PATH),
        "--add-data",
        f"{UI_SRC};payconvert/ui",
        "--hidden-import",
        "pythoncom",
        "--hidden-import",
        "pywintypes",
        "--hidden-import",
        "win32com.client",
        "--hidden-import",
        "clr_loader",
        "--exclude-module",
        "pytest",
        "--exclude-module",
        "onnxruntime",
        "--exclude-module",
        "pymupdf4llm",
        "--exclude-module",
        "pymupdf_layout",
        str(ENTRY_SCRIPT),
    ]
    subprocess.run(cmd, cwd=str(ROOT_DIR), check=True)
    exe_path = ROOT_DIR / "dist" / "PayConvert" / "PayConvert.exe"
    if not exe_path.exists():
        raise RuntimeError("Build selesai tetapi PayConvert.exe tidak ditemukan.")
    return exe_path


if __name__ == "__main__":
    built = build_application()
    print(f"Build sukses: {built}")
