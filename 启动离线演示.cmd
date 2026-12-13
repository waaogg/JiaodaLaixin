@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
python -c "import lxml, pypdf" >nul 2>&1
if not errorlevel 1 goto run
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" goto failed
"%PY%" -c "import lxml, pypdf" >nul 2>&1
if errorlevel 1 goto failed
:run
"%PY%" -X utf8 demo.py --rehearse --port 8790
if not errorlevel 1 exit /b 0
:failed
echo Please install Python 3.10+ with lxml and pypdf with the normal launcher first.
pause
