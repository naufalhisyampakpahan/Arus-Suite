@echo off
setlocal
cd /d "%~dp0"
echo Arus Studio setup. Only installs official PyPI packages into local .venv.
echo Optional CAD packages require substantial additional disk space.
if not exist ".venv\Scripts\python.exe" python -m venv --system-site-packages .venv
if errorlevel 1 (pause & exit /b 1)
".venv\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple --only-binary=:all: -r requirements.txt
if errorlevel 1 (pause & exit /b 1)
".venv\Scripts\python.exe" -m arus.preflight
if errorlevel 1 (pause & exit /b 1)
echo.
choice /M "Install optional CAD mesher (CadQuery and Gmsh)?"
if errorlevel 2 goto done
".venv\Scripts\python.exe" -m pip --isolated install --index-url https://pypi.org/simple --only-binary=:all: -r requirements-cad.txt
if errorlevel 1 (pause & exit /b 1)
".venv\Scripts\python.exe" -c "import cadquery,gmsh; gmsh.initialize(); gmsh.finalize(); print('CAD worker OK')"
if errorlevel 1 (pause & exit /b 1)
:done
echo Setup complete. Open Launch-Arus.bat.
pause
