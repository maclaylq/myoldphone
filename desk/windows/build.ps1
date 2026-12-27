param(
    [string]$Iscc = "$PSScriptRoot\..\..\tools\inno\ISCC.exe",
    [string]$Python = "$PSScriptRoot\..\..\.venv\Scripts\python.exe",
    [switch]$SkipHost
)
$ErrorActionPreference = 'Stop'
Set-Location "$PSScriptRoot\.."
if (-not $SkipHost) {
    & $Python -m PyInstaller --noconfirm --onedir --console --name DeskHost --paths . --add-data "www:www" --add-data "panel:panel" --distpath dist --workpath build windows\service.py
    if ($LASTEXITCODE) { throw 'PyInstaller' }
}
Add-Type -AssemblyName System.Drawing
$bitmap = [Drawing.Bitmap]::new(64,64)
$g = [Drawing.Graphics]::FromImage($bitmap)
$g.SmoothingMode = 'AntiAlias'
$g.FillEllipse([Drawing.SolidBrush]::new([Drawing.Color]::FromArgb(9,22,19)),0,0,64,64)
$pen = [Drawing.Pen]::new([Drawing.Color]::FromArgb(141,228,199),5)
$pen.StartCap = 'Round'
$pen.EndCap = 'Round'
$g.DrawArc($pen,11,11,42,42,-29,267)
$g.DrawLine($pen,32,15,32,32)
$g.DrawLine($pen,32,32,44,39)
$ico = [Drawing.Icon]::FromHandle($bitmap.GetHicon())
$file = [IO.File]::Create("$PSScriptRoot\desk.ico")
$ico.Save($file)
$file.Dispose()
$g.Dispose()
$bitmap.Dispose()
dotnet build windows\WorkScreen.csproj -c Release -o dist\desktop --nologo
if ($LASTEXITCODE) { throw 'WorkScreen' }
$licenses = New-Item -Force -Type Directory dist\licenses
$package = "$env:USERPROFILE\.nuget\packages\microsoft.web.webview2\1.0.4258.31"
Copy-Item "$package\LICENSE.txt" "$licenses\WebView2-LICENSE.txt"
Copy-Item "$package\NOTICE.txt" "$licenses\WebView2-NOTICE.txt"
$pythonRoot = & $Python -c "import sys; print(sys.base_prefix)"
Copy-Item "$pythonRoot\LICENSE.txt" "$licenses\Python-LICENSE.txt"
$site = & $Python -c "import sysconfig; print(sysconfig.get_paths()['purelib'])"
foreach ($name in 'cryptography','psutil','cffi','pycparser','pyinstaller') {
    $meta = Get-Item "$site\$name-*.dist-info"
    $folder = New-Item -ItemType Directory -Force "$licenses\$name"
    Copy-Item "$meta\LICENSE*" $folder -Recurse -Force
}
& $Iscc /Qp windows\setup.iss
if ($LASTEXITCODE) { throw 'Inno Setup' }
Get-FileHash dist\WorkScreen-Setup-0.9.1-x64.exe
