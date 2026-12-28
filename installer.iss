; Inno Setup script for Chomrieng DL Desktop (Windows 10/11 x64)
[Setup]
AppName=Chomrieng DL
AppVersion=1.1.0
AppPublisher=Chomrieng
AppPublisherURL=https://github.com/phenpenh/chomrieng-dl-desktop
DefaultDirName={autopf}\ChomriengDL
DefaultGroupName=Chomrieng DL
OutputDir=installer_out
OutputBaseFilename=ChomriengDL-Setup-v1.1.0
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\ChomriengDL.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest

[Files]
Source: "dist\ChomriengDL\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Chomrieng DL"; Filename: "{app}\ChomriengDL.exe"
Name: "{autodesktop}\Chomrieng DL"; Filename: "{app}\ChomriengDL.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\ChomriengDL.exe"; Description: "Launch Chomrieng DL"; Flags: nowait postinstall skipifsilent
