; Instal·lador de Noto per a Windows (Inno Setup 6). El crida construeix.ps1.
; S'instal·la per a l'usuari, sense permisos d'administrador.

#define Nom "Noto"
#define Versio "0.17.0"

[Setup]
AppId={{6E0B3B52-7C1A-4E7E-9D2F-5A0C1B8F3D41}
AppName={#Nom}
AppVersion={#Versio}
AppPublisher=asolans
AppPublisherURL=https://github.com/asolans/noto
; Les dades de versió de l'instal·lador (Propietats → Detalls): sense, els antivirus en desconfien més.
VersionInfoVersion={#Versio}
VersionInfoCompany=asolans
VersionInfoDescription=Instal·lador de Noto
VersionInfoProductName={#Nom}
VersionInfoProductVersion={#Versio}
VersionInfoCopyright=GPL-3.0-or-later
DefaultDirName={autopf}\{#Nom}
DefaultGroupName={#Nom}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Qt 6 demana Windows 10 1809 (compilació 17763) o posterior: en un de més antic, l'instal·lador ho diu i s'atura.
MinVersion=10.0.17763
OutputDir=..\..\dist\instal-lador
OutputBaseFilename=noto-{#Versio}-windows-x64
SetupIconFile=..\..\build\icona\noto.ico
UninstallDisplayIcon={app}\noto.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "ca"; MessagesFile: "compiler:Languages\Catalan.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "escriptori"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\noto\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#Nom}"; Filename: "{app}\noto.exe"
Name: "{autodesktop}\{#Nom}"; Filename: "{app}\noto.exe"; Tasks: escriptori

[Run]
Filename: "{app}\noto.exe"; Description: "{cm:LaunchProgram,{#Nom}}"; Flags: nowait postinstall skipifsilent
