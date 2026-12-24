[Setup]
AppName=Vel Nanban
AppVersion=5.0.0
AppPublisher=Vel Nanban
DefaultDirName={localappdata}\Programs\VelNanban
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=VelNanban-Setup
UninstallDisplayName=Vel Nanban
SetupIconFile=ui\assets\icon.ico
UninstallDisplayIcon={app}\VelNanban.exe
[Files]
Source: "dist\VelNanban\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall
[InstallDelete]
Type: files; Name: "{userstartup}\Vel Nanban.lnk"
[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "VelNanban"; Flags: dontcreatekey uninsdeletevalue
[Tasks]
Name: desktopicon; Description: "Desktop shortcut"
[Icons]
Name: "{userprograms}\Vel Nanban"; Filename: "{app}\VelNanban.exe"
Name: "{userdesktop}\Vel Nanban"; Filename: "{app}\VelNanban.exe"; Tasks: desktopicon
[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; StatusMsg: "WebView2 install ஆகுது..."; Check: NeedsWebView2
Filename: "{app}\VelNanban.exe"; Description: "இப்போது திற"; Flags: nowait postinstall skipifsilent
[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM VelNanban.exe"; Flags: runhidden; RunOnceId: "StopApp"
[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM VelNanban.exe', '', SW_HIDE, ewWaitUntilTerminated, code);
  Result := '';
end;
function NeedsWebView2: Boolean;
var v: String;
begin
  Result := not (RegQueryStringValue(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v)
    or RegQueryStringValue(HKCU, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v));
end;
