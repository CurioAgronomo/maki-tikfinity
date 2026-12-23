#define AppName "Maki TikFinity"
#define AppVersion "1.6.4"
#define AppPublisher "CurioAgronomo"
#define AppExeName "MakiTikFinity.exe"

[Setup]
AppId={{E1B74419-C91D-42C1-8174-4202F486A830}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\MakiTikFinity
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
WizardStyle=modern
SetupIconFile=maki.ico
UninstallDisplayIcon={app}\{#AppExeName}
OutputDir=dist_v164
OutputBaseFilename=MakiTikFinity-Setup-1.6.4
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes
RestartApplications=no
ChangesAssociations=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; GroupDescription: "Accesos directos:"; Flags: unchecked

[Files]
Source: "dist_v164\MakiTikFinity\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Maki TikFinity"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\Maki TikFinity"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Iniciar Maki TikFinity"; Flags: postinstall nowait skipifsilent


