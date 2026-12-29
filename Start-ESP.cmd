@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH="
set "PYTHONUTF8=1"
set "ESP_PYTHON=.venv\Scripts\python.exe"
if exist ".esp-python-path" set /p "ESP_PYTHON="<".esp-python-path"
if exist "%ESP_PYTHON%" goto check
set "ESP_PYTHON=.venv\Scripts\python.exe"
echo First launch requires Python 3.12, Visual Studio C++ Build Tools and vcpkg. See README.md.
set "UV312=%APPDATA%\uv\python\cpython-3.12-windows-x86_64-none\python.exe"
if exist "%UV312%" (
    "%UV312%" -m venv .venv || goto failed
) else (
    py -3.12 -m venv .venv || goto failed
)
:check
"%ESP_PYTHON%" -c "import importlib.util as u; assert all(u.find_spec(m) for m in ('neuro_san','numpy','fastapi','uvicorn','sklearn','langchain_google_genai','langchain_core'))" 2>nul && goto run
if /i not "%ESP_PYTHON%"==".venv\Scripts\python.exe" goto failed
if not defined C_INCLUDE_PATH goto native
if not defined LIBRARY_PATH goto native
if not exist "%C_INCLUDE_PATH%\jpeglib.h" goto native
if not exist "%C_INCLUDE_PATH%\zlib.h" goto native
if not exist "%LIBRARY_PATH%\zlib.lib" goto native
echo Installing ESP dependencies in the project environment...
"%ESP_PYTHON%" -m pip install -r requirements.lock || goto failed
:run
echo Starting your private ESP session...
"%ESP_PYTHON%" scripts\start_reviewer.py %*
if errorlevel 1 goto failed
exit /b 0
:native
echo Pillow requires Visual Studio C++ Build Tools and vcpkg JPEG and zlib.
echo Follow README.md Quick start in Developer PowerShell, then launch this script there.
echo For the recorded demo, open site\index.html without installation.
:failed
echo ESP could not start. Check Python 3.12, internet access and the message above.
if /i not "%~1"=="--check" pause
exit /b 1
