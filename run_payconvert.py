"""Peluncur utama aplikasi desktop PayConvert (mode sumber maupun PyInstaller EXE)."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if SRC_DIR.exists() and str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from payconvert.main import run_app

if __name__ == "__main__":
    run_app()
