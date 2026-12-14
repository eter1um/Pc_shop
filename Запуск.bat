@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3.13 -m venv .venv
  )
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" -c "from PyQt6 import QtCharts; import psycopg2, openpyxl" 2>nul
if errorlevel 1 (
  if exist "win64\*.whl" (
    ".venv\Scripts\python.exe" -m pip install --no-index --find-links=win64 -r requirements.txt
  ) else (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  )
  if errorlevel 1 goto error
)
".venv\Scripts\python.exe" demo.py %*
if not errorlevel 1 exit /b 0
:error
echo Check Python 3.13 and PostgreSQL 16+ installation.
pause
exit /b 1
