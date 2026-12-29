; Inno Setup All-in-One Installer for KHUN Download Manager v5.0.0 (Windows 10/11 x64)
; Bundles Desktop App + Chromium Browser + AdBlock + FFmpeg + Deno + curl_cffi + gallery-dl + Extension + Native Messaging Host
[Setup]
AppName=KHUN Download Manager
AppVersion=5.0.0
AppPublisher=KHUN
AppPublisherURL=https://github.com/phenpenh/chomrieng-dl-desktop
DefaultDirName={autopf}\KHUNDownloadManager
DefaultGroupName=KHUN Download Manager
OutputDir=installer_out
OutputBaseFilename=KHUN-Download-Manager-Setup-v5.0.0
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\KHUNDownloadManager.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Files]
Source: "dist\KHUNDownloadManager\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\KHUN Download Manager"; Filename: "{app}\KHUNDownloadManager.exe"
Name: "{group}\Browser Extension Setup Wizard"; Filename: "{app}\KHUNDownloadManager.exe"; Parameters: "--setup-extension"
Name: "{autodesktop}\KHUN Download Manager"; Filename: "{app}\KHUNDownloadManager.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked
Name: "nativehost"; Description: "Register Browser Native Messaging Auto-Pair (Chrome / Edge / Brave / Firefox)"; GroupDescription: "Browser Integration:"
Name: "protocol"; Description: "Register khundm:// URL protocol handler"; GroupDescription: "Browser Integration:"
Name: "extwizard"; Description: "Open Browser Extension Setup Wizard after install"; GroupDescription: "Browser Integration:"

[Registry]
; khundm:// URL protocol handler
Root: HKCU; Subkey: "Software\Classes\khundm"; ValueType: string; ValueName: ""; ValueData: "URL:KHUN Download Manager Protocol"; Flags: uninsdeletekey; Tasks: protocol
Root: HKCU; Subkey: "Software\Classes\khundm"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""; Tasks: protocol
Root: HKCU; Subkey: "Software\Classes\khundm\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\KHUNDownloadManager.exe"" ""%1"""; Tasks: protocol

; Native Messaging Hosts for Chromium browsers + Firefox
Root: HKCU; Subkey: "Software\Google\Chrome\NativeMessagingHosts\com.khun.dm"; ValueType: string; ValueName: ""; ValueData: "{app}\com.khun.dm.json"; Flags: uninsdeletekey; Tasks: nativehost
Root: HKCU; Subkey: "Software\Microsoft\Edge\NativeMessagingHosts\com.khun.dm"; ValueType: string; ValueName: ""; ValueData: "{app}\com.khun.dm.json"; Flags: uninsdeletekey; Tasks: nativehost
Root: HKCU; Subkey: "Software\BraveSoftware\Brave-Browser\NativeMessagingHosts\com.khun.dm"; ValueType: string; ValueName: ""; ValueData: "{app}\com.khun.dm.json"; Flags: uninsdeletekey; Tasks: nativehost
Root: HKCU; Subkey: "Software\Mozilla\NativeMessagingHosts\com.khun.dm"; ValueType: string; ValueName: ""; ValueData: "{app}\com.khun.dm.firefox.json"; Flags: uninsdeletekey; Tasks: nativehost

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ExePathEsc, JsonChrome, JsonFirefox: string;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('nativehost') then
  begin
    ExePathEsc := ExpandConstant('{app}\khun_native_host.exe');
    StringChangeEx(ExePathEsc, '\', '\\', True);

    JsonChrome := '{' + #13#10 +
      '  "name": "com.khun.dm",' + #13#10 +
      '  "description": "KHUN Download Manager Native Messaging Host",' + #13#10 +
      '  "path": "' + ExePathEsc + '",' + #13#10 +
      '  "type": "stdio",' + #13#10 +
      '  "allowed_origins": ["chrome-extension://*/"]' + #13#10 +
      '}' + #13#10;
    SaveStringToFile(ExpandConstant('{app}\com.khun.dm.json'), JsonChrome, False);

    JsonFirefox := '{' + #13#10 +
      '  "name": "com.khun.dm",' + #13#10 +
      '  "description": "KHUN Download Manager Native Messaging Host",' + #13#10 +
      '  "path": "' + ExePathEsc + '",' + #13#10 +
      '  "type": "stdio",' + #13#10 +
      '  "allowed_extensions": ["companion@khundm.app"]' + #13#10 +
      '}' + #13#10;
    SaveStringToFile(ExpandConstant('{app}\com.khun.dm.firefox.json'), JsonFirefox, False);
  end;
end;

[Run]
Filename: "{app}\KHUNDownloadManager.exe"; Parameters: "--setup-extension"; Description: "Launch KHUN Download Manager + Extension Setup Wizard"; Flags: nowait postinstall skipifsilent; Tasks: extwizard
Filename: "{app}\KHUNDownloadManager.exe"; Description: "Launch KHUN Download Manager"; Flags: nowait postinstall skipifsilent; Tasks: not extwizard
