@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if %errorlevel% equ 0 (
  set "MBM_PYTHON=py -3"
) else (
  set "MBM_PYTHON=python"
)

%MBM_PYTHON% -c "import openpyxl" >nul 2>&1
if %errorlevel% neq 0 (
  echo Installing the Excel reader...
  %MBM_PYTHON% -m pip install -r requirements.txt
  if %errorlevel% neq 0 goto :error
)

echo Updating the public building data...
%MBM_PYTHON% tools\export_buildings.py --input private\Control_def.xlsx --output assets\data\buildings-data.js --site-root .
if %errorlevel% neq 0 goto :error

echo.
echo Website updated successfully.
pause
exit /b 0

:error
echo.
echo The website could not be updated. Read the error shown above.
pause
exit /b 1
