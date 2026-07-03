; ============================================================
; Gestionnaire de Projets - Installateur Windows (Inno Setup 6)
; ============================================================
; Compilation : "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" GP-installer.iss
; Genere : installer\output\GP-Setup-1.0.0.exe

#define MyAppName "Gestionnaire de Projets"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "lpmaker-be"
#define MyAppExeName "start.bat"

[Setup]
AppId={{8F3B2C1A-7D4E-4A9B-9C2D-1E5F6A7B8C9D}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\GestionnaireProjets
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=output
OutputBaseFilename=GP-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\favicon.ico
UninstallDisplayIcon={app}\favicon.ico

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Files]
Source: "..\server.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\app.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\index.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\styles.css"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\theme.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\sw.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\morphdom.min.js"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\aide.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\presentation.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\favicon.svg"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\favicon.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\start.bat"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\favicon.ico"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\favicon.ico"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\venv"
Type: filesandordirs; Name: "{app}\__pycache__"

[Run]
Filename: "{code:GetPythonExePath}"; Parameters: "-m venv ""{app}\venv"""; WorkingDir: "{app}"; StatusMsg: "Configuration de l'environnement Python..."; Flags: runhidden waituntilterminated
Filename: "{app}\venv\Scripts\python.exe"; Parameters: "-m pip install -r ""{app}\requirements.txt"""; WorkingDir: "{app}"; StatusMsg: "Installation des dependances Python..."; Flags: runhidden waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer {#MyAppName}"; Flags: postinstall nowait skipifsilent shellexec

[Code]
const
  PythonDownloadURL = 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe';
  // SHA256 officiel de python-3.11.9-amd64.exe, verifie par calcul direct
  // sur le fichier telecharge depuis python.org (integrite anti-alteration)
  PythonDownloadSHA256 = '5ee42c4eee1e6b4464bb23722f90b45303f79442df63083f05322f1785f5fdde';

var
  PythonExePath: String;
  NeedsPythonInstall: Boolean;
  DownloadProgressPage: TOutputProgressWizardPage;

// Rappel invoque periodiquement par DownloadTemporaryFile pour afficher
// une vraie barre de progression pendant le telechargement de Python.
function OnDownloadProgress(const Url, FileName: String; const Progress, ProgressMax: Int64): Boolean;
begin
  if ProgressMax <> 0 then
    DownloadProgressPage.SetProgress(Progress, ProgressMax);
  Result := True;
end;

// Detection robuste via le registre Windows (fiable, contrairement a "python
// --version" qui peut etre piege par l'alias App Execution du Windows Store)
function FindPythonInRegistry(RootKey: Integer): String;
var
  Names: TArrayOfString;
  I: Integer;
  InstallPath: String;
  Candidate: String;
begin
  Result := '';
  if RegGetSubkeyNames(RootKey, 'SOFTWARE\Python\PythonCore', Names) then
  begin
    for I := 0 to GetArrayLength(Names) - 1 do
    begin
      if RegQueryStringValue(RootKey, 'SOFTWARE\Python\PythonCore\' + Names[I] + '\InstallPath', '', InstallPath) then
      begin
        Candidate := AddBackslash(InstallPath) + 'python.exe';
        if FileExists(Candidate) then
        begin
          Result := Candidate;
          Exit;
        end;
      end;
    end;
  end;
end;

function FindPython(): String;
begin
  Result := FindPythonInRegistry(HKEY_CURRENT_USER);
  if Result = '' then
    Result := FindPythonInRegistry(HKEY_LOCAL_MACHINE);
end;

function GetPythonExePath(Param: String): String;
begin
  Result := PythonExePath;
end;

function InitializeSetup(): Boolean;
var
  Answer: Integer;
begin
  Result := True;
  NeedsPythonInstall := False;

  PythonExePath := FindPython();
  if PythonExePath <> '' then
    Exit;

  Answer := MsgBox(
    'Python n''est pas detecte sur cette machine.' + #13#10 +
    'Il est necessaire pour faire fonctionner Gestionnaire de Projets.' + #13#10#13#10 +
    'Voulez-vous que l''installateur telecharge et installe Python 3.11 maintenant ?' + #13#10#13#10 +
    '(Le telechargement et l''installation se feront apres le choix du dossier' + #13#10 +
    'd''installation, avec une fenetre de progression -- ca peut prendre 1 a 2 minutes.)',
    mbConfirmation, MB_YESNO);

  if Answer <> IDYES then
  begin
    MsgBox('Installation annulee : Python est necessaire pour continuer.' + #13#10 +
      'Installez-le depuis https://www.python.org puis relancez cet installateur.',
      mbInformation, MB_OK);
    Result := False;
    Exit;
  end;

  NeedsPythonInstall := True;
end;

// Le telechargement/installation de Python se fait ici (pendant l'etape
// d'installation, ssInstall) et non dans InitializeSetup(), car
// CreateOutputProgressPage() a besoin que la fenetre de l'assistant existe
// deja -- ce qui n'est pas encore le cas au moment d'InitializeSetup().
procedure CurStepChanged(CurStep: TSetupStep);
var
  DownloadedFile: String;
  ResultCode: Integer;
begin
  if (CurStep <> ssInstall) or (not NeedsPythonInstall) then
    Exit;

  DownloadProgressPage := CreateOutputProgressPage('Installation de Python', 'Merci de patienter...');
  DownloadProgressPage.Show;
  try
    DownloadProgressPage.SetText('Telechargement de Python 3.11 (environ 25 Mo)...', '');
    DownloadProgressPage.SetProgress(0, 100);
    DownloadedFile := ExpandConstant('{tmp}\python-installer.exe');
    try
      DownloadTemporaryFile(PythonDownloadURL, 'python-installer.exe', PythonDownloadSHA256, @OnDownloadProgress);
    except
      MsgBox('Le telechargement de Python a echoue, ou le fichier telecharge ne correspond' + #13#10 +
        'pas a celui attendu (verification d''integrite echouee).' + #13#10 +
        'Installez Python manuellement depuis https://www.python.org puis relancez cet installateur.',
        mbError, MB_OK);
      Abort;
    end;

    // Barre indeterminee (animation va-et-vient) pendant l'installation :
    // on ne connait pas sa progression reelle, une barre figee a 100%
    // donnerait a tort l'impression que l'installateur est plante.
    DownloadProgressPage.ProgressBar.Style := npbstMarquee;
    DownloadProgressPage.SetText('Installation de Python en cours (peut prendre une minute)...',
      'Une invite Windows peut apparaitre en arriere-plan (icone clignotante dans la barre des taches) : cliquez dessus pour autoriser l''installation.');
    if not Exec(DownloadedFile, '/quiet InstallAllUsers=0 PrependPath=1 Include_test=0',
       '', SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode) then
    begin
      MsgBox('Impossible de lancer l''installateur Python.', mbError, MB_OK);
      Abort;
    end;

    if ResultCode <> 0 then
    begin
      MsgBox('L''installation de Python a echoue (code ' + IntToStr(ResultCode) + ').' + #13#10 +
        'Installez Python manuellement depuis https://www.python.org puis relancez cet installateur.',
        mbError, MB_OK);
      Abort;
    end;

    DownloadProgressPage.SetText('Verification de l''installation...', '');
  finally
    DownloadProgressPage.Hide;
  end;

  // Le registre est mis a jour immediatement par l'installateur Python
  // (contrairement au PATH, qui necessite une nouvelle session) -> pas besoin
  // de redemarrer pour continuer l'installation.
  PythonExePath := FindPython();
  if PythonExePath = '' then
  begin
    MsgBox('Python vient d''etre installe mais n''est toujours pas detecte.' + #13#10 +
      'Relancez cet installateur ; si le probleme persiste, installez Python manuellement.',
      mbInformation, MB_OK);
    Abort;
  end;
end;
