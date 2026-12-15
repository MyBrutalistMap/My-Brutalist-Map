@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python "tools\actualizar_listado.py"
) else (
  py -3 "tools\actualizar_listado.py"
)
if errorlevel 1 (
  echo No publiques los cambios. Revisa el error anterior y comprueba que Python 3 este instalado.
  pause
  exit /b 1
)
echo Ejecuta previsualizar_web.bat para ver el resultado.
pause
exit /b 0
