@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" kontrol_tangan.py --tanpa-jendela %*
) else (
    start "" pythonw kontrol_tangan.py --tanpa-jendela %*
)
