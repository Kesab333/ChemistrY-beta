#define MyAppName "ChemistrY"
#define MyAppPublisher "ChemistrY"
#define MyAppExeName "ChemistrY.exe"

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

#ifndef AppVersionSafe
  #define AppVersionSafe AppVersion
#endif

#ifndef SourceExe
  #define SourceExe "..\\dist\\ChemistrY.exe"
#endif

[Setup]
AppId={{2D17E7A8-1F0C-4A87-AEBA-92BEA98EBD98}
AppName={#MyAppName}
AppVersion={#AppVersion}
AppVerName={#MyAppName} {#AppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\ChemistrY_License.txt
OutputDir=..\release
OutputBaseFilename=ChemistrY_Setup_{#AppVersionSafe}
SetupIconFile=..\app_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\ChemistrY"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\Uninstall ChemistrY"; Filename: "{uninstallexe}"
Name: "{autodesktop}\ChemistrY"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch ChemistrY"; Flags: nowait postinstall skipifsilent

