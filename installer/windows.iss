; Inno Setup script: builds WriteWise-Setup.exe from dist\WriteWise.exe
#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif

[Setup]
AppId={{7B3E2B9C-5C1A-4E8F-9A0D-3F2C1B7E6A41}
AppName=WriteWise
AppVersion={#AppVersion}
AppPublisher=Rahul Chandra
AppPublisherURL=https://github.com/RahulChandra99/WriteWise
DefaultDirName={localappdata}\Programs\WriteWise
DefaultGroupName=WriteWise
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=WriteWise-Setup-{#AppVersion}
SetupIconFile=..\build\WriteWise.ico
UninstallDisplayIcon={app}\WriteWise.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "startup"; Description: "Start WriteWise when I sign in"

[Files]
Source: "..\dist\WriteWise.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\WriteWise"; Filename: "{app}\WriteWise.exe"
Name: "{autodesktop}\WriteWise"; Filename: "{app}\WriteWise.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "WriteWise"; \
  ValueData: """{app}\WriteWise.exe"""; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\WriteWise.exe"; Description: "Launch WriteWise"; Flags: nowait postinstall skipifsilent
; In-app updates run the installer silently: start the new version afterwards.
Filename: "{app}\WriteWise.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "taskkill"; Parameters: "/F /IM WriteWise.exe"; Flags: runhidden; RunOnceId: "KillWriteWise"
