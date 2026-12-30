@echo off
cd /d "%~dp0"
echo Memasang PayConvert ke Windows...
".venv\Scripts\python.exe" "scripts\install_windows.py"
if %ERRORLEVEL% EQU 0 (
    echo.
    echo Instalasi selesai! PayConvert sudah tersedia di Desktop dan Start Menu.
) else (
    echo.
    echo Instalasi gagal. Pastikan build sudah dijalankan.
)
pause
