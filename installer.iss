; Inno Setup script for KHUN Download Manager (Windows 10/11 x64)
[Setup]
AppName=KHUN Download Manager
AppVersion=3.0.0
AppPublisher=KHUN
AppPublisherURL=https://github.com/phenpenh/chomrieng-dl-desktop
DefaultDirName={autopf}\KHUNDownloadManager
DefaultGroupName=KHUN Download Manager
OutputDir=installer_out
OutputBaseFilename=KHUN-Download-Manager-Setup-v3.0.0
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
Name: "{autodesktop}\KHUN Download Manager"; Filename: "{app}\KHUNDownloadManager.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\KHUNDownloadManager.exe"; Description: "Launch KHUN Download Manager"; Flags: nowait postinstall skipifsilent
