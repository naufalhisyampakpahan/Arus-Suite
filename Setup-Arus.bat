@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where py >nul 2>nul
if not errorlevel 1 (
 py -3.12 ci\install.py %*
) else (
 python ci\install.py %*
)
if errorlevel 1 (
 echo Setup gagal. Pastikan Python 3.12 64-bit terpasang.
 exit /b 1
)
