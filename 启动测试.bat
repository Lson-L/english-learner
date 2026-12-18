@echo off
rem Double-click to run Daily English from source (no packaging needed).
rem The script cds to its own folder (project root) and starts .venv Python.
rem NOTE: keep this file ASCII-only. Chinese text in a .bat breaks cmd parsing.

cd /d "%~dp0"

echo Starting Daily English from source...
echo.
echo Tip: the app is single-instance. If no new window shows up, an existing
echo       Daily English is already running (incl. the packaged exe).
echo       Close it first, then double-click this script again.
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv\Scripts\python.exe not found. Run "uv sync" first.
    pause
    exit /b 1
)

rem %* passes args through: double-click uses none; CLI can use --version etc.
".venv\Scripts\python.exe" -m english_learner %*
if errorlevel 1 (
    echo.
    echo [FAILED] exit code %errorlevel%. Check %APPDATA%\EnglishLearner\logs\app.log
    pause
)
