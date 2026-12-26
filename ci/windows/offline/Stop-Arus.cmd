@echo off
setlocal
cd /d "%~dp0"
"%~dp0runtime\python.exe" -m arus.desktop --data "%LOCALAPPDATA%\Arus Suite 1.2 Preview Data\projects" --stop --no-browser
pause
