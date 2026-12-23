@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH="
set "PYTHONUTF8=1"
echo Local CPU mode uses no provider keys. First run installs packages and downloads 491 MB of weights.
call Start-ESP.cmd --check || goto failed
set "ESP_PYTHON=.venv\Scripts\python.exe"
if exist ".esp-python-path" set /p "ESP_PYTHON="<".esp-python-path"
"%ESP_PYTHON%" -c "import llama_cpp; assert llama_cpp.__version__ == '0.3.38'" 2>nul && goto ready
"%ESP_PYTHON%" -m pip install --only-binary=:all: "llama-cpp-python==0.3.38" --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu/ || goto failed
:ready
"%ESP_PYTHON%" -m scripts.local_setup %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Local setup failed. Check Python 3.12, network access and the error above.
if /i not "%~1"=="--check" pause
exit /b 1
