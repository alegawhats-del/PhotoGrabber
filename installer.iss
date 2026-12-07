; Inno Setup script. Build:
;   ISCC /DAppVer=4.1.0 installer.iss          -> out\PhotoGrabber-Setup-4.1.0.exe      (with license key)
;   ISCC /DAppVer=4.1.0 /DFree installer.iss   -> out\PhotoGrabberFree-Setup-4.1.0.exe  (no key)
; Installs per-user (no admin rights), so the program can update itself silently.

#define AppName "Photo Grabber PRO"
#define ExeName "Photo Grabber PRO.exe"
#ifndef AppVer
  #define AppVer "0.0.0"
#endif
#ifdef Free
  #define AppId "{{6E0C0B5B-6B0C-4C6B-9B1D-PG00FREE0001}"
  #define SrcDir "dist\PhotoGrabberFree"
  #define OutName "PhotoGrabberFree-Setup-" + AppVer
  #define DirName "Photo Grabber PRO Free"
#else
  #define AppId "{{6E0C0B5B-6B0C-4C6B-9B1D-PG000PRO0001}"
  #define SrcDir "dist\PhotoGrabber"
  #define OutName "PhotoGrabber-Setup-" + AppVer
  #define DirName "Photo Grabber PRO"
#endif

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVer}
AppPublisher=alegawhats-del
DefaultDirName={autopf}\{#DirName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
OutputDir=out
OutputBaseFilename={#OutName}
SetupIconFile=icon_luxury_car.ico
UninstallDisplayIcon={app}\{#ExeName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
; remove files of the previous version so stale modules never mix with new ones
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SrcDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#ExeName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#ExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#ExeName}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
; silent run = self-update started by the program: start the new version right away
Filename: "{app}\{#ExeName}"; Flags: nowait; Check: WizardSilent
