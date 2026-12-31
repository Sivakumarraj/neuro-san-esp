@echo off
setlocal
cd /d "%~dp0"
set ESP_NO_DOTENV=1
python -c "import sys;sys.exit(0 if sys.version_info[:2]>=(3,12) else 1)"
if errorlevel 1 (
 echo Python 3.12 or newer must be on PATH. See docs\research\REPRODUCTION_GUIDE.md
 pause
 exit /b 1
)
echo Open http://127.0.0.1:8765 in a browser. Press Ctrl+C here to stop.
python -m esp.review serve --out experiments/allocation
if errorlevel 1 pause
