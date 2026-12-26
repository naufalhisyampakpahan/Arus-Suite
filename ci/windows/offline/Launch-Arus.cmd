@echo off
setlocal
cd /d "%~dp0"
start "" "%~dp0runtime\pythonw.exe" -m arus.desktop --data "%LOCALAPPDATA%\Arus Suite 1.2 Preview Data\projects"
