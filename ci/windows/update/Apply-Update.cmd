@echo off
setlocal
cd /d "%~dp0"
set "ARUS_ROOT="
for /f "usebackq delims=" %%I in (`powershell.exe -NoProfile -NonInteractive -Command "$s=New-Object -ComObject WScript.Shell; $p=Join-Path $s.SpecialFolders.Item('Desktop') 'Arus Suite 1.2 Preview.lnk'; if(Test-Path $p){$s.CreateShortcut($p).WorkingDirectory}"`) do set "ARUS_ROOT=%%I"
if not defined ARUS_ROOT if exist "%LOCALAPPDATA%\Programs\Arus Suite 1.2 Preview\runtime\python.exe" set "ARUS_ROOT=%LOCALAPPDATA%\Programs\Arus Suite 1.2 Preview"
if not defined ARUS_ROOT (
 echo Shortcut Arus 1.2 Preview tidak ditemukan. Update hanya untuk paket 1.2 lengkap.
 pause
 exit /b 1
)
"%ARUS_ROOT%\runtime\python.exe" "%~dp0apply_update.py" "%ARUS_ROOT%"
if errorlevel 1 (
 echo Update dibatalkan atau gagal. Sumber lama tidak sengaja ditimpa; lihat pesan di atas.
 pause
 exit /b 1
)
pause
