@echo off
setlocal
cd /d "%~dp0"
echo MY BRUTALIST MAP - CATALOGO COMPLETO
echo Se incluyen todas las obras, incluso las pendientes y las marcadas NO en Map.
echo Este paso solo genera la web local. No modifica el Excel ni publica en GitHub.
echo.
where py >nul 2>nul
if errorlevel 1 (
  python "tools\actualizar_todos.py"
) else (
  py -3 "tools\actualizar_todos.py"
)
if errorlevel 1 (
  echo.
  echo No publiques los cambios. Revisa el error anterior.
  pause
  exit /b 1
)
echo.
echo Usa previsualizar_web.bat para comprobar el resultado.
pause
exit /b 0
