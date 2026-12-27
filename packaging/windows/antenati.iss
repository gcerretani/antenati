; SPDX-FileCopyrightText: 2018 Giovanni Cerretani
; SPDX-License-Identifier: GPL-3.0-or-later
; Installer for Windows, made with Inno Setup 6.4 or later:
;   ISCC /DVersion=8.0 /DSource=dist\antenati packaging\windows\antenati.iss
; It installs for the current user, so no administrator password is needed.

#ifndef Version
  #error Give the version: /DVersion=8.0
#endif
#ifndef Source
  #define Source "..\..\dist\antenati"
#endif

[Setup]
; Never change this: it is how an update finds the version already installed.
AppId={{6B0F4B62-3E5B-4C0C-9C0D-6E1E2A7C5B11}
AppName=Antenati
AppVersion={#Version}
AppVerName=Antenati {#Version}
AppPublisher=Giovanni Cerretani
AppPublisherURL=https://github.com/gcerretani/antenati
AppSupportURL=https://github.com/gcerretani/antenati/issues
AppUpdatesURL=https://github.com/gcerretani/antenati/releases
DefaultDirName={autopf}\Antenati
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=commandline
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes
OutputBaseFilename=Antenati-{#Version}-windows-x64-setup
SetupIconFile=..\icons\antenati.ico
UninstallDisplayIcon={app}\AntenatiApp.exe
UninstallDisplayName=Antenati
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
CloseApplications=yes
RestartApplications=no
ChangesEnvironment=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"

[CustomMessages]
en.CommandLine=Also use the "antenati" command in the terminal
it.CommandLine=Usa anche il comando "antenati" nel terminale
fr.CommandLine=Utiliser aussi la commande « antenati » dans le terminal
es.CommandLine=Usar también el comando «antenati» en el terminal
en.WebView=Installing Microsoft Edge WebView2, which draws the window...
it.WebView=Installazione di Microsoft Edge WebView2, che disegna la finestra...
fr.WebView=Installation de Microsoft Edge WebView2, qui dessine la fenêtre...
es.WebView=Instalando Microsoft Edge WebView2, que dibuja la ventana...
en.WebViewFailed=Microsoft Edge WebView2 could not be installed, and Antenati needs it to open its window. You can install it later from https://go.microsoft.com/fwlink/p/?LinkId=2124703
it.WebViewFailed=Non è stato possibile installare Microsoft Edge WebView2, che serve ad Antenati per aprire la finestra. Puoi installarlo più tardi da https://go.microsoft.com/fwlink/p/?LinkId=2124703
fr.WebViewFailed=Microsoft Edge WebView2 n’a pas pu être installé, et Antenati en a besoin pour ouvrir sa fenêtre. Vous pouvez l’installer plus tard depuis https://go.microsoft.com/fwlink/p/?LinkId=2124703
es.WebViewFailed=No se ha podido instalar Microsoft Edge WebView2, que Antenati necesita para abrir su ventana. Puedes instalarlo más tarde desde https://go.microsoft.com/fwlink/p/?LinkId=2124703
en.DeleteData=Also delete the list of registers, the results and your judgements?%n%nThe downloaded images are not touched. Choose "No" if you may use Antenati again.
it.DeleteData=Eliminare anche l'elenco dei registri, i risultati e i tuoi giudizi?%n%nLe immagini scaricate non vengono toccate. Scegli «No» se pensi di usare ancora Antenati.
fr.DeleteData=Supprimer aussi la liste des registres, les résultats et vos jugements ?%n%nLes images téléchargées ne sont pas touchées. Choisissez « Non » si vous pensez réutiliser Antenati.
es.DeleteData=¿Eliminar también la lista de registros, los resultados y tus valoraciones?%n%nLas imágenes descargadas no se tocan. Elige «No» si piensas volver a usar Antenati.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"
Name: "path"; Description: "{cm:CommandLine}"; Flags: unchecked

[InstallDelete]
; What an older version had and this one has not
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Antenati"; Filename: "{app}\AntenatiApp.exe"
Name: "{autodesktop}\Antenati"; Filename: "{app}\AntenatiApp.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AntenatiApp.exe"; Description: "{cm:LaunchProgram,Antenati}"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebViewKey = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebViewUrl = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703';

function HasWebView: Boolean;
var
  Found: String;
begin
  Result := (RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\' + WebViewKey, 'pv', Found) or RegQueryStringValue(HKCU, 'Software\' + WebViewKey, 'pv', Found))
    and (Found <> '') and (Found <> '0.0.0.0');
end;

// Windows 11 has it; some Windows 10 do not.
procedure InstallWebView;
var
  Code: Integer;
  Done: Boolean;
begin
  WizardForm.StatusLabel.Caption := CustomMessage('WebView');
  Done := False;
  try
    DownloadTemporaryFile(WebViewUrl, 'webview2.exe', '', nil);
    Done := Exec(ExpandConstant('{tmp}\webview2.exe'), '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
  except
    Log(GetExceptionMessage);
  end;
  if not Done then
    SuppressibleMsgBox(CustomMessage('WebViewFailed'), mbError, MB_OK, IDOK);
end;

function PathWithout(Folder: String): String;
var
  Parts: TStringList;
  Index: Integer;
  Path: String;
begin
  if not RegQueryStringValue(HKCU, 'Environment', 'Path', Path) then
    Path := '';
  Parts := TStringList.Create;
  try
    Parts.StrictDelimiter := True;
    Parts.Delimiter := ';';
    Parts.QuoteChar := #0;
    Parts.DelimitedText := Path;
    for Index := Parts.Count - 1 downto 0 do
      if (CompareText(Parts[Index], Folder) = 0) or (Parts[Index] = '') then
        Parts.Delete(Index);
    Result := Parts.DelimitedText;
  finally
    Parts.Free;
  end;
end;

procedure SetPath(Folder: String; Wanted: Boolean);
var
  Before, After: String;
begin
  RegQueryStringValue(HKCU, 'Environment', 'Path', Before);
  // Untouched, if there is nothing to add or to take away
  if Wanted = (Pos(';' + Lowercase(Folder) + ';', ';' + Lowercase(Before) + ';') > 0) then
    exit;
  After := PathWithout(Folder);
  if Wanted then begin
    if After <> '' then
      After := After + ';';
    After := After + Folder;
  end;
  RegWriteExpandStringValue(HKCU, 'Environment', 'Path', After);
end;

procedure CurStepChanged(Step: TSetupStep);
begin
  if Step = ssPostInstall then begin
    SetPath(ExpandConstant('{app}'), WizardIsTaskSelected('path'));
    if not HasWebView then
      InstallWebView;
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Data: String;
begin
  if Step <> usPostUninstall then
    exit;
  SetPath(ExpandConstant('{app}'), False);
  Data := ExpandConstant('{localappdata}\antenati');
  if DirExists(Data) and (SuppressibleMsgBox(CustomMessage('DeleteData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES) then
    DelTree(Data, True, True, True);
end;
