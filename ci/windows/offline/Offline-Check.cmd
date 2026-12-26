@echo off
setlocal
cd /d "%~dp0"
"%~dp0runtime\python.exe" -m arus.offline_setup --check-only
pause
