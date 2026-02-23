@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"
set ROOT=%~dp0..

:: ── Generate icon if missing ────────────────────────────────────────────────
if not exist "app_icon.ico" (
    echo Generating icon...
    if exist "%ROOT%\.venv\Scripts\python.exe" (
        "%ROOT%\.venv\Scripts\python.exe" generate_icon.py
    ) else (
        python generate_icon.py 2>nul
    )
)

:: ── Virtual environment ──────────────────────────────────────────────────────
if not exist "%ROOT%\.venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv "%ROOT%\.venv"
)

echo Installing dependencies...
"%ROOT%\.venv\Scripts\pip.exe" install -q -r requirements.txt

:: ── Create shortcut with custom icon at the root folder ─────────────────────
set "LNK=%ROOT%\Video Converter.lnk"
set "PYW=%ROOT%\.venv\Scripts\pythonw.exe"
set "SCR=%~dp0converter.py"
set "ICO=%~dp0app_icon.ico"

powershell -NoProfile -WindowStyle Hidden -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$sc = $ws.CreateShortcut('%LNK%');" ^
  "$sc.TargetPath = '%PYW%';" ^
  "$sc.Arguments = '\""%SCR%\"';" ^
  "$sc.WorkingDirectory = '%~dp0';" ^
  "$sc.IconLocation = '%ICO%';" ^
  "$sc.Description = 'Universal Video Converter';" ^
  "$sc.Save()"

:: ── Launch silently (no console window) ─────────────────────────────────────
start "" "%ROOT%\.venv\Scripts\pythonw.exe" "%~dp0converter.py"
