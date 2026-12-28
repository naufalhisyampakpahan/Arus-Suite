#define MyAppName "Arus Suite 2.50 Preview"
#ifdef OfflineQA
#define MyAppVersion "2.50.0-offline-qa"
#define SetupFilename "Arus-Suite-2.50.0-Offline-QA-Windows-x64-Setup"
#else
#define MyAppVersion "2.50.0-preview.2"
#define SetupFilename "Arus-Suite-2.50.0-Preview.2-Windows-x64-Online-Setup"
#endif
#define OwnerMarker "ARUS-SUITE-PUBLIC-SETUP-B8A5F68C-733A-4D4A-A1CA-E73641AA2500"
[Setup]
AppId={{B8A5F68C-733A-4D4A-A1CA-E73641AA2500}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
VersionInfoVersion=2.50.0.0
AppPublisher=Arus Suite
DefaultDirName={localappdata}\Programs\Arus Suite 2.50 Preview
DefaultGroupName=Arus Suite 2.50 Preview
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename={#SetupFilename}
SetupIconFile=..\..\build\windows-public\Arus.ico
UninstallDisplayIcon={app}\Arus.exe
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
RestartApplications=no
DisableWelcomePage=no
#ifdef OfflineQA
InfoBeforeFile=WelcomeOfflineQA.txt
#else
InfoBeforeFile=Welcome.txt
#endif
SetupLogging=yes
SetupMutex=ArusSuitePublicSetup
[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
[Files]
; These files are extracted to Inno's private temporary setup directory only.
Source: "..\..\build\windows-bootstrap\validate_runtime.py"; Flags: dontcopy
#ifndef OfflineQA
Source: "..\..\build\windows-bootstrap\ArusBootstrap.exe"; Flags: dontcopy
Source: "..\..\build\windows-bootstrap\bootstrap_runtime.py"; Flags: dontcopy
Source: "..\..\build\windows-bootstrap\setup-preflight.py"; Flags: dontcopy
Source: "..\..\build\windows-bootstrap\requirements-lock.txt"; Flags: dontcopy
Source: "..\..\build\windows-bootstrap\requirements-cad-lock.txt"; Flags: dontcopy
Source: "..\..\build\windows-bootstrap\requirements-mcp.txt"; Flags: dontcopy
#endif
; Record ownership first so interrupted copying can be repaired on the next run.
Source: "..\..\build\windows-public\arus-install-owner.txt"; DestDir: "{app}"; Flags: ignoreversion
; Known runtime and solver are downloaded and verified BEFORE modifying the app directory.
#ifdef OfflineQA
; Verified prebuilt runtime is embedded; no network or command line during setup.
Source: "..\..\build\windows-public\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: NeedRuntime
Source: "..\..\build\windows-public\.tools\*"; DestDir: "{app}\.tools"; Flags: ignoreversion recursesubdirs createallsubdirs; Check: NeedRuntime
#else
Source: "{tmp}\runtime\*"; DestDir: "{app}\runtime"; Flags: external ignoreversion recursesubdirs createallsubdirs; ExternalSize: 1_500_000_000; Check: NeedRuntime
Source: "{tmp}\.tools\*"; DestDir: "{app}\.tools"; Flags: external ignoreversion recursesubdirs createallsubdirs; ExternalSize: 30_000_000; Check: NeedRuntime
#endif
Source: "..\..\build\windows-public\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "arus-install-owner.txt,\runtime\*,\.tools\*"
[InstallDelete]
; Used only for a recognized owned directory after a complete replacement has been prepared.
Type: filesandordirs; Name: "{app}\runtime"; Check: NeedRuntime
Type: filesandordirs; Name: "{app}\.tools"; Check: NeedRuntime
Type: filesandordirs; Name: "{app}\runtime.pending"
[Icons]
Name: "{group}\Arus Suite"; Filename: "{app}\Arus.exe"; WorkingDir: "{app}"
Name: "{group}\Arus CAD"; Filename: "{app}\Arus.exe"; Parameters: "--module cad"; WorkingDir: "{app}"; IconFilename: "{app}\icons\cad.ico"
Name: "{group}\Arus Mesh"; Filename: "{app}\Arus.exe"; Parameters: "--module mesh"; WorkingDir: "{app}"; IconFilename: "{app}\icons\mesh.ico"
Name: "{group}\Arus Flow"; Filename: "{app}\Arus.exe"; Parameters: "--module flow"; WorkingDir: "{app}"; IconFilename: "{app}\icons\flow.ico"
Name: "{group}\Arus Post"; Filename: "{app}\Arus.exe"; Parameters: "--module post"; WorkingDir: "{app}"; IconFilename: "{app}\icons\post.ico"
Name: "{group}\Stop Arus engine"; Filename: "{app}\Arus.exe"; Parameters: "--stop"; WorkingDir: "{app}"
Name: "{group}\Uninstall Arus Suite"; Filename: "{uninstallexe}"
Name: "{userdesktop}\Arus Suite 2.50 Preview"; Filename: "{app}\Arus.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\Arus.exe"; Description: "Open Arus Suite"; Flags: nowait postinstall skipifsilent; Check: IsRuntimeReady
[UninstallDelete]
; Program-owned runtime/cache only, never LocalAppData project directories.
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\runtime.pending"
Type: filesandordirs; Name: "{app}\.tools"
Type: filesandordirs; Name: "{app}\arus\__pycache__"
Type: dirifempty; Name: "{app}\arus"
Type: dirifempty; Name: "{app}"

[Code]
var
  DownloadPage: TDownloadWizardPage;
  InstallFailed, ReplaceRuntime, StageReady, Extracted: Boolean;

function NeedRuntime(): Boolean;
begin
  Result := ReplaceRuntime;
end;

function IsRuntimeReady(): Boolean;
begin
  Result := (not InstallFailed) and FileExists(ExpandConstant('{app}\runtime\python.exe'));
end;

function GetCustomSetupExitCode(): Integer;
begin
  if IsRuntimeReady() then Result := 0 else Result := 17;
end;

function RegisteredDir(const Dir: String): Boolean;
var Saved: String;
begin
  Result := False;
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{B8A5F68C-733A-4D4A-A1CA-E73641AA2500}_is1', 'InstallLocation', Saved) then
    Result := CompareText(RemoveBackslash(Saved), RemoveBackslash(Dir)) = 0;
end;

function IsManagedDir(const Dir: String): Boolean;
var Marker: AnsiString; FindRec: TFindRec;
begin
  Result := True;
  if not DirExists(Dir) then exit;
  if RegisteredDir(Dir) then exit;
  if LoadStringFromFile(AddBackslash(Dir) + 'arus-install-owner.txt', Marker) then
    if Marker = '{#OwnerMarker}' then exit;
  { Empty unregistered directories are safe; refuse unrelated existing data. }
  if FindFirst(AddBackslash(Dir) + '*', FindRec) then
    try
      repeat
        if (FindRec.Name <> '.') and (FindRec.Name <> '..') then begin
          Result := False; exit;
        end;
      until not FindNext(FindRec);
    finally FindClose(FindRec); end;
end;

function StopDataRoot(const Dir, DataRoot: String): Boolean;
var Code: Integer; Launcher: String;
begin
  Result := True;
  if not FileExists(AddBackslash(DataRoot) + '.suite-instance.json') then exit;
  Launcher := AddBackslash(Dir) + 'Arus.exe';
  if not FileExists(Launcher) then begin Result := False; exit; end;
  if not Exec(Launcher, '--wait --no-browser --stop --data "' + DataRoot + '"', Dir, SW_HIDE, ewWaitUntilTerminated, Code) then begin Result := False; exit; end;
  Result := Code = 0;
end;

function StopExistingEngines(const Dir: String): Boolean;
begin
  { Missing runtime cannot launch its own engine. Other versions remain separate. }
  if not FileExists(AddBackslash(Dir) + 'runtime\python.exe') then begin Result := True; exit; end;
  Result := StopDataRoot(Dir, ExpandConstant('{localappdata}\Arus Suite Data\projects')) and
            StopDataRoot(Dir, ExpandConstant('{localappdata}\Arus Suite 1.2 Preview Data\projects'));
end;

function VerifyRuntime(const Dir: String): Boolean;
var Code: Integer;
begin
  Result := False;
  if not FileExists(AddBackslash(Dir) + 'runtime\python.exe') then exit;
  if not Exec(AddBackslash(Dir) + 'runtime\python.exe', '"' + ExpandConstant('{tmp}\validate_runtime.py') + '" "' + Dir + '"', Dir, SW_HIDE, ewWaitUntilTerminated, Code) then exit;
  Result := Code = 0;
end;

procedure InitializeWizard();
begin
  ReplaceRuntime := True;
#ifndef OfflineQA
  DownloadPage := CreateDownloadPage('Preparing Arus', 'Downloading hash-verified Python and package installer', nil);
#endif
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Dir, Temp: String; Code: Integer;
begin
  Result := '';
  Dir := ExpandConstant('{app}');
  Temp := ExpandConstant('{tmp}');
  if not IsManagedDir(Dir) then begin
    Result := 'This directory contains files not owned by Arus. Choose a new empty program folder.'; exit;
  end;
  if not StopExistingEngines(Dir) then begin
    Result := 'An Arus engine is active or its state cannot be verified. Finish simulations and stop it before setup.'; exit;
  end;
  try
    if not Extracted then begin
      ExtractTemporaryFile('validate_runtime.py');
#ifndef OfflineQA
      ExtractTemporaryFile('ArusBootstrap.exe');
      ExtractTemporaryFile('bootstrap_runtime.py');
      ExtractTemporaryFile('setup-preflight.py');
      ExtractTemporaryFile('requirements-lock.txt');
      ExtractTemporaryFile('requirements-cad-lock.txt');
      ExtractTemporaryFile('requirements-mcp.txt');
      if not ForceDirectories(AddBackslash(Temp) + 'arus') then RaiseException('Cannot prepare temporary source directory.');
      if not FileCopy(AddBackslash(Temp) + 'setup-preflight.py', AddBackslash(Temp) + 'arus\preflight.py', False) then RaiseException('Cannot prepare temporary runtime check.');
#endif
      Extracted := True;
    end;
    if VerifyRuntime(Dir) then begin
      ReplaceRuntime := False;
      Log('Arus lifecycle: verified and reusing installed runtime; no downloads.');
      exit;
    end;
    ReplaceRuntime := True;
#ifdef OfflineQA
    Log('Arus offline QA: verified runtime is embedded in this installer. No downloads.');
    exit;
#else
    if StageReady then exit;
    { Clean only this instance's temporary staging directories on a retry. }
    DelTree(AddBackslash(Temp) + 'runtime.pending', True, True, True);
    DelTree(AddBackslash(Temp) + 'runtime', True, True, True);
    DelTree(AddBackslash(Temp) + '.tools', True, True, True);
    DownloadPage.Clear;
    DownloadPage.Add('https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip', 'python-embed.zip', '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3');
    DownloadPage.Add('https://files.pythonhosted.org/packages/07/25/ee8c38ae72d66b844ce8eb9711ba905dba21ca1a8a0c960057c41cd23337/pip-26.3-py3-none-any.whl', 'pip-wheel.zip', 'f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13');
    DownloadPage.Show;
    try DownloadPage.Download;
    finally DownloadPage.Hide; end;
    WizardForm.StatusLabel.Caption := 'Preparing official Python libraries, CAD, MCP and solver. Follow the setup console.';
    if not Exec(AddBackslash(Temp) + 'ArusBootstrap.exe', '"' + AddBackslash(Temp) + 'python-embed.zip" "' + AddBackslash(Temp) + 'pip-wheel.zip"', Temp, SW_SHOW, ewWaitUntilTerminated, Code) then
      RaiseException('Cannot start dependency setup.');
    if Code <> 0 then RaiseException('Dependency setup failed. See LocalAppData\Arus Suite Data\logs\online-setup.log.');
    if not VerifyRuntime(Temp) then RaiseException('Temporary runtime validation failed.');
    StageReady := True;
    Log('Arus lifecycle: completed temporary runtime before installing program.');
#endif
  except
    Result := GetExceptionMessage + ' Existing program files and projects have not been changed. Retry setup.';
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not VerifyRuntime(ExpandConstant('{app}')) then begin
      InstallFailed := True;
      RaiseException('Installed runtime validation failed. Run setup again to repair; projects remain separate.');
    end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := StopExistingEngines(ExpandConstant('{app}'));
  if not Result then SuppressibleMsgBox('Finish all simulations and stop Arus before uninstalling. No project data is removed.', mbError, MB_OK, IDOK);
end;

procedure DeinitializeSetup();
begin
  { Only cleanup the dedicated temporary setup workspace; never project data. }
  if Extracted then begin
    DelTree(ExpandConstant('{tmp}\runtime.pending'), True, True, True);
    DelTree(ExpandConstant('{tmp}\runtime'), True, True, True);
    DelTree(ExpandConstant('{tmp}\.tools'), True, True, True);
    DelTree(ExpandConstant('{tmp}\arus'), True, True, True);
  end;
end;
