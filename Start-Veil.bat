@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if not exist ".venv\Scripts\python.exe" goto fail
:install
if exist ".venv\veil-v2-ready" goto start
".venv\Scripts\python.exe" -m pip install -r studio\requirements.txt
if errorlevel 1 goto fail
echo ready>".venv\veil-v2-ready"
:start
".venv\Scripts\python.exe" studio\server.py
if not errorlevel 1 exit /b
:fail
echo Check that 64-bit Python 3.12 is installed. See README.md for help.
pause
