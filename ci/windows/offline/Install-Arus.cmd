@echo off
setlocal
cd /d "%~dp0"
echo Arus Suite 1.2 Preview - offline installer
echo Checking bundled CAD, mesh, solver and MCP. Please wait...
"%~dp0runtime\python.exe" -m arus.offline_setup
if errorlevel 1 (
  echo Installation stopped. See the error and log above.
  pause
  exit /b 1
)
echo Installation complete. Shortcuts created in Start menu and Desktop.
pause
