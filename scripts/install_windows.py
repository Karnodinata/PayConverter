"""Installer aplikasi PayConvert ke Windows (%LOCALAPPDATA%, Start Menu, Desktop, Registry)."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import winreg
from pathlib import Path
import win32com.client

APP_NAME = "PayConvert"
APP_VERSION = "1.0.0"
PUBLISHER = "Local Self-Built Tools"
UNINSTALL_REG_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}"

ROOT_DIR = Path(__file__).resolve().parent.parent
DIST_APP_DIR = ROOT_DIR / "dist" / APP_NAME


def get_install_dir() -> Path:
    """Menentukan direktori instalasi standar pengguna Windows tanpa butuh UAC Admin."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        raise RuntimeError("Variabel environment LOCALAPPDATA tidak ditemukan.")
    return Path(local_app_data) / "Programs" / APP_NAME


def stop_running_instance() -> None:
    """Menutup instance PayConvert.exe yang sedang berjalan sebelum mengganti file."""
    subprocess.run(
        ["taskkill", "/F", "/IM", f"{APP_NAME}.exe"],
        capture_output=True,
        check=False,
    )
    time.sleep(0.6)


def copy_app_bundle(install_dir: Path) -> Path:
    """Menyalin paket hasil build PyInstaller ke folder instalasi pengguna."""
    if not DIST_APP_DIR.exists():
        raise RuntimeError(f"Folder build tidak ditemukan di {DIST_APP_DIR}")
    stop_running_instance()
    if install_dir.exists():
        shutil.rmtree(install_dir)
    install_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(DIST_APP_DIR, install_dir)
    return install_dir / f"{APP_NAME}.exe"


def create_shortcut(shortcut_path: Path, target_exe: Path, working_dir: Path) -> None:
    """Membuat file shortcut Windows (.lnk) lengkap dengan ikon aplikasi."""
    shell = win32com.client.Dispatch("WScript.Shell")
    shortcut = shell.CreateShortCut(str(shortcut_path))
    shortcut.Targetpath = str(target_exe)
    shortcut.WorkingDirectory = str(working_dir)
    shortcut.IconLocation = f"{target_exe},0"
    shortcut.Description = "PayConvert — Offline Document Converter"
    shortcut.save()


def create_all_shortcuts(target_exe: Path, install_dir: Path) -> tuple[Path, Path]:
    """Memasang shortcut di Start Menu dan Desktop asli pengguna."""
    shell = win32com.client.Dispatch("WScript.Shell")
    desktop_dir = Path(str(shell.SpecialFolders("Desktop")))
    start_menu_dir = Path(str(shell.SpecialFolders("Programs")))

    desktop_lnk = desktop_dir / f"{APP_NAME}.lnk"
    start_lnk = start_menu_dir / f"{APP_NAME}.lnk"

    create_shortcut(desktop_lnk, target_exe, install_dir)
    create_shortcut(start_lnk, target_exe, install_dir)
    return desktop_lnk, start_lnk


def write_uninstaller_script(install_dir: Path, desktop_lnk: Path, start_lnk: Path) -> Path:
    """Membuat script uninstaller bersih untuk menghapus aplikasi, shortcut, dan registry."""
    uninstall_cmd = install_dir / "Uninstall-PayConvert.cmd"
    lines = [
        "@echo off",
        "echo Menghapus instalasi PayConvert...",
        f'del /f /q "{desktop_lnk}" 2>nul',
        f'del /f /q "{start_lnk}" 2>nul',
        f'reg delete "HKCU\\{UNINSTALL_REG_KEY}" /f >nul 2>nul',
        'cd /d "%LOCALAPPDATA%\\Programs"',
        f'start /b "" cmd /c "timeout /t 1 /nobreak >nul & rmdir /s /q ""{install_dir}"""',
        "echo PayConvert berhasil dihapus.",
    ]
    uninstall_cmd.write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    return uninstall_cmd


def register_installed_app(
    install_dir: Path,
    target_exe: Path,
    uninstall_cmd: Path,
) -> None:
    """Mendaftarkan PayConvert ke daftar Installed Apps Windows (HKCU)."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_REG_KEY) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, PUBLISHER)
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(target_exe))
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(
            key,
            "UninstallString",
            0,
            winreg.REG_SZ,
            f'cmd.exe /c "{uninstall_cmd}"',
        )
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)


def install() -> None:
    """Menjalankan seluruh tahapan instalasi PayConvert ke sistem Windows lokal."""
    install_dir = get_install_dir()
    exe_path = copy_app_bundle(install_dir)
    desktop_lnk, start_lnk = create_all_shortcuts(exe_path, install_dir)
    uninstall_cmd = write_uninstaller_script(install_dir, desktop_lnk, start_lnk)
    register_installed_app(install_dir, exe_path, uninstall_cmd)

    print(f"Terpasang di   : {exe_path}")
    print(f"Start Menu     : {start_lnk}")
    print(f"Desktop        : {desktop_lnk}")
    print(f"Uninstaller    : {uninstall_cmd}")


if __name__ == "__main__":
    install()
