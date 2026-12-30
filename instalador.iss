#define NombreApp "Organizador de Archivos"
#define ArchivoVersion FileOpen("version.txt")
#define VersionApp Trim(FileRead(ArchivoVersion))
#expr FileClose(ArchivoVersion)
#define AutorApp "Diego Arroyo Palacios"
#define EjecutableApp "OrganizadorArchivos.exe"
#define CarpetaDatosLocal "OrganizadorArchivos"

[Setup]
AppId={{8F3B9A12-4C6D-4E21-9A7B-3D5E8F1C2A90}
AppName={#NombreApp}
AppVersion={#VersionApp}
AppPublisher={#AutorApp}
DefaultDirName={autopf}\{#NombreApp}
DefaultGroupName={#NombreApp}
DisableProgramGroupPage=yes
OutputDir=salida_instalador
OutputBaseFilename=OrganizadorArchivos_{#VersionApp}
SetupIconFile=iconos\app.ico
UninstallDisplayIcon={app}\{#EjecutableApp}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear un icono en el escritorio"; GroupDescription: "Iconos Adicionales:"; Flags: unchecked

[Files]
Source: "dist\OrganizadorArchivos\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#NombreApp}"; Filename: "{app}\{#EjecutableApp}"
Name: "{autodesktop}\{#NombreApp}"; Filename: "{app}\{#EjecutableApp}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#EjecutableApp}"; Description: "Ejecutar {#NombreApp}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Elimina la carpeta de caché, logs y configuración en LocalAppData
Type: filesandordirs; Name: "{localappdata}\{#CarpetaDatosLocal}"
; Limpia residuos temporales en la carpeta de instalación
Type: filesandordirs; Name: "{app}"