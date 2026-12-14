#ifndef BundleDir
  #error BundleDir is required
#endif
#ifndef OutputFolder
  #error OutputFolder is required
#endif
#ifndef AppIcon
  #error AppIcon is required
#endif
[Setup]
AppId={{8D8C28F1-93A7-4E8B-9DC1-1F20A6A78DE3}
AppName=IPPLIAP Desktop
AppVersion=1.0.1
AppPublisher=IPPLIAP
DefaultDirName={localappdata}\Programs\IPPLIAP Desktop
DefaultGroupName=IPPLIAP Desktop
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
OutputDir={#OutputFolder}
OutputBaseFilename=IPPLIAP_Setup_1.0.1
SetupIconFile={#AppIcon}
UninstallDisplayIcon={app}\IPPLIAP.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
AppMutex=IPPLIAPDesktopPanelV1,IPPLIAPDesktopServerV1
CloseApplications=no
RestartApplications=no
AllowNoIcons=yes
[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; Flags: unchecked
[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\IPPLIAP Desktop"; Filename: "{app}\IPPLIAP.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\IPPLIAP Desktop"; Filename: "{app}\IPPLIAP.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\IPPLIAP.exe"; Description: "Abrir IPPLIAP Desktop"; Flags: nowait postinstall skipifsilent
