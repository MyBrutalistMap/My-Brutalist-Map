@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel% equ 0 (
  set "MBM_PYTHON=py -3"
) else (
  set "MBM_PYTHON=python"
)

echo Opening My Brutalist Map without browser caching...
%MBM_PYTHON% tools\preview_server.py
if %errorlevel% neq 0 (
  echo.
  echo The preview could not be started. Read the error shown above.
  pause
)
