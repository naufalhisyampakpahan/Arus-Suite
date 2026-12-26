#define MyAppName "Arus Suite 1.2 Preview"
#define MyAppVersion "1.2.0-preview"
[Setup]
AppId={{C7581711-992B-4AB0-8D97-EB1B7DA9A213}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Arus Suite
DefaultDirName={localappdata}\Programs\Arus Suite 1.2 Preview
DefaultGroupName=Arus Suite 1.2 Preview
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=Arus-Suite-1.2.0-Preview-Windows-x64-Setup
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
Name: "{group}\Arus CAD"; Filename: "{app}\Arus.exe"; Parameters: "--module cad"; WorkingDir: "{app}"; IconFilename: "{app}\icons\cad.ico"
Name: "{group}\Arus Mesh"; Filename: "{app}\Arus.exe"; Parameters: "--module mesh"; WorkingDir: "{app}"; IconFilename: "{app}\icons\mesh.ico"
Name: "{group}\Arus Flow"; Filename: "{app}\Arus.exe"; Parameters: "--module flow"; WorkingDir: "{app}"; IconFilename: "{app}\icons\flow.ico"
Name: "{group}\Arus Post"; Filename: "{app}\Arus.exe"; Parameters: "--module post"; WorkingDir: "{app}"; IconFilename: "{app}\icons\post.ico"
Name: "{group}\Stop Arus engine"; Filename: "{app}\Arus.exe"; Parameters: "--stop"; WorkingDir: "{app}"
Name: "{group}\Uninstall Arus Suite"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Arus Suite 1.2 Preview"; Filename: "{app}\Arus.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\Arus.exe"; Description: "Open Arus Suite"; Flags: nowait postinstall skipifsilent
[UninstallDelete]
Type: filesandordirs; Name: "{app}\runtime\Lib\cad-packages"
Type: filesandordirs; Name: "{app}\runtime\Lib\cad-packages-backup-*"
