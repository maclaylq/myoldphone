[Setup]
AppId=PhoneBoxDesk.Malin
AppName=工作屏
AppVersion=0.9.1
VersionInfoVersion=0.9.1.0
DefaultDirName={autopf}\PhoneBoxDesk
DefaultGroupName=工作屏
DisableProgramGroupPage=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
OutputDir=..\dist
OutputBaseFilename=WorkScreen-Setup-0.9.1-x64
SetupIconFile=desk.ico
UninstallDisplayIcon={app}\WorkScreen.exe
AppMutex=Local\PhoneBoxDesk.App
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "zh"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "在桌面创建工作屏快捷方式"
Name: "lan"; Description: "允许同一子网内的安卓设备连接工作屏（仅此程序的 TCP 18765 和 UDP 18767 端口）"

[Files]
Source: "..\dist\desktop\*"; Excludes: "*.pdb"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs
Source: "..\dist\DeskHost\*"; DestDir: "{app}\service"; Flags: ignoreversion recursesubdirs
Source: "..\desk.apk"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\notices\*"; DestDir: "{app}\notices"; Flags: ignoreversion
Source: "..\dist\licenses\*"; DestDir: "{app}\notices"; Flags: ignoreversion recursesubdirs
Source: "widget.html"; DestDir: "{app}\widget"; Flags: ignoreversion
Source: "..\panel\actor.js"; DestDir: "{app}\widget"; Flags: ignoreversion
Source: "..\panel\pilot.js"; DestDir: "{app}\widget"; Flags: ignoreversion
Source: "..\panel\legion.js"; DestDir: "{app}\widget"; Flags: ignoreversion
Source: "..\panel\fluent.js"; DestDir: "{app}\widget"; Flags: ignoreversion
Source: "..\panel\pet.css"; DestDir: "{app}\widget"; Flags: ignoreversion

[Icons]
Name: "{group}\工作屏"; Filename: "{app}\WorkScreen.exe"
Name: "{autodesktop}\工作屏"; Filename: "{app}\WorkScreen.exe"; Tasks: desktopicon

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PhoneBoxDesk-Android"" program=""{app}\service\DeskHost.exe"""; Flags: runhidden
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""PhoneBoxDesk-Android"" dir=in action=allow program=""{app}\service\DeskHost.exe"" protocol=TCP localport=18765 remoteip=LocalSubnet profile=any"; Flags: runhidden; Tasks: lan
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""PhoneBoxDesk-Android"" dir=in action=allow program=""{app}\service\DeskHost.exe"" protocol=UDP localport=18767 remoteip=LocalSubnet profile=any"; Flags: runhidden; Tasks: lan
Filename: "{app}\WorkScreen.exe"; Description: "启动工作屏和桌宠"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PhoneBoxDesk-Android"" program=""{app}\service\DeskHost.exe"""; Flags: runhidden; RunOnceId: "PhoneBoxDesk.Firewall"
