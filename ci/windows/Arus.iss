#define MyAppName "Arus Suite"
#define MyAppVersion "1.0.0"
[Setup]
AppId={{BFB603C3-F854-403C-A11D-126996447A41}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Arus Suite
DefaultDirName={localappdata}\Programs\Arus Suite
DefaultGroupName=Arus Suite
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=Arus-Suite-1.0.0-Windows-x64-Setup
SetupIconFile=..\..\build\windows-app\Arus.ico
UninstallDisplayIcon={app}\Arus.exe
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
RestartApplications=no
DisableWelcomePage=no
InfoBeforeFile=Welcome.txt
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
[Files]
Source: "..\..\build\windows-app\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Arus Suite"; Filename: "{app}\Arus.exe"; WorkingDir: "{app}"
Name: "{group}\Arus CAD"; Filename: "{app}\Arus.exe"; Parameters: "--module cad"; WorkingDir: "{app}"
Name: "{group}\Arus Mesh"; Filename: "{app}\Arus.exe"; Parameters: "--module mesh"; WorkingDir: "{app}"
Name: "{group}\Arus Flow"; Filename: "{app}\Arus.exe"; Parameters: "--module flow"; WorkingDir: "{app}"
Name: "{group}\Arus Post"; Filename: "{app}\Arus.exe"; Parameters: "--module post"; WorkingDir: "{app}"
Name: "{group}\Install optional CAD add-on"; Filename: "{app}\Arus.exe"; Parameters: "--install-cad"; WorkingDir: "{app}"
Name: "{group}\Stop Arus engine"; Filename: "{app}\Arus.exe"; Parameters: "--stop"; WorkingDir: "{app}"
Name: "{group}\Uninstall Arus Suite"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Arus Suite"; Filename: "{app}\Arus.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\Arus.exe"; Description: "Open Arus Suite"; Flags: nowait postinstall skipifsilent
[UninstallDelete]
Type: filesandordirs; Name: "{app}\runtime\Lib\cad-packages"
Type: filesandordirs; Name: "{app}\runtime\Lib\cad-packages-backup-*"
