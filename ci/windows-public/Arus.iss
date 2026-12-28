#define MyAppName "Arus Suite 2.50 Preview"
#define MyAppVersion "2.50.0-preview.1"
[Setup]
AppId={{B8A5F68C-733A-4D4A-A1CA-E73641AA2500}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
VersionInfoVersion=2.50.0.0
AppPublisher=Arus Suite
DefaultDirName={localappdata}\Programs\Arus Suite 2.50 Preview
DefaultGroupName=Arus Suite 2.50 Preview
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=Arus-Suite-2.50.0-Preview.1-Windows-x64-Online-Setup
SetupIconFile=..\..\build\windows-public\Arus.ico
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
Source: "..\..\build\windows-public\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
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
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\.tools"

[Code]
var
  DownloadPage: TDownloadWizardPage;
  InstallFailed: Boolean;

function IsRuntimeReady(): Boolean;
begin
  Result := (not InstallFailed) and FileExists(ExpandConstant('{app}\runtime\python.exe'));
end;

function GetCustomSetupExitCode(): Integer;
begin
  if IsRuntimeReady() then Result := 0 else Result := 17;
end;

procedure InitializeWizard();
begin
  DownloadPage := CreateDownloadPage('Preparing Arus', 'Downloading official verified Python and package installer', nil);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if DirExists(ExpandConstant('{app}\runtime')) or DirExists(ExpandConstant('{app}\runtime.pending')) or DirExists(ExpandConstant('{app}\.tools')) then begin
    Result := 'Choose a new installation folder or uninstall this public preview first. Existing projects are not removed.';
    exit;
  end;
  DownloadPage.Clear;
  DownloadPage.Add('https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip', 'python-embed.zip', '4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3');
  DownloadPage.Add('https://files.pythonhosted.org/packages/07/25/ee8c38ae72d66b844ce8eb9711ba905dba21ca1a8a0c960057c41cd23337/pip-26.3-py3-none-any.whl', 'pip-wheel.zip', 'f3b60b20ffaadd4415ed7957212a38ac63fa4c5fa375bd0f4a797777940fad13');
  DownloadPage.Show;
  try
    try DownloadPage.Download;
    except
      Result := 'Download or SHA-256 verification failed: ' + GetExceptionMessage;
    end;
  finally
    DownloadPage.Hide;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var Code: Integer;
begin
  if CurStep = ssPostInstall then begin
    WizardForm.StatusLabel.Caption := 'Installing Python libraries, CAD, MCP and original solver. This may take several minutes.';
    if not Exec(ExpandConstant('{app}\ArusBootstrap.exe'), '"' + ExpandConstant('{tmp}\python-embed.zip') + '" "' + ExpandConstant('{tmp}\pip-wheel.zip') + '"', ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, Code) then begin
      InstallFailed := True;
      RaiseException('Cannot start dependency setup.');
    end;
    if Code <> 0 then begin
      InstallFailed := True;
      RaiseException('Dependency setup failed. See LocalAppData\Arus Suite Data\logs\online-setup.log. Retry using a new installation directory.');
    end;
    if not IsRuntimeReady() then begin
      InstallFailed := True;
      RaiseException('Runtime verification failed after dependency setup.');
    end;
  end;
end;
