@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONPATH=%~dp0.deps;%PYTHONPATH%"
set "ARUS_PYTHON=python"
if exist "%~dp0.venv\Scripts\python.exe" set "ARUS_PYTHON=%~dp0.venv\Scripts\python.exe"
"%ARUS_PYTHON%" -m arus.preflight
if errorlevel 1 (
 echo.
 echo Arus tidak diluncurkan karena dependensi belum lengkap.
 pause
 exit /b 1
)
"%ARUS_PYTHON%" -m arus.server %*
if errorlevel 1 pause
