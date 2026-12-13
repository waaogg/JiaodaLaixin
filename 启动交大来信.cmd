@echo off
cd /d "%~dp0"
set "PY=python"
python -c "import lxml, pypdf" >nul 2>&1
if not errorlevel 1 goto run
if not exist ".venv\Scripts\python.exe" python -m venv .venv
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import lxml, pypdf" >nul 2>&1
if not errorlevel 1 goto run
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:run
"%PY%" -X utf8 demo.py
if not errorlevel 1 exit /b 0
:failed
echo Check Python 3.10+ with lxml and pypdf.
pause
