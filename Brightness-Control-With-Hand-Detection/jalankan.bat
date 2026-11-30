@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" kontrol_tangan.py %*
) else (
    python kontrol_tangan.py %*
)
pause
