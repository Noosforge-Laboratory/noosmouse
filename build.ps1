# Test, build noosmouse.exe, install it for this user and start it.
# Run: powershell -ExecutionPolicy Bypass -File build.ps1
$ErrorActionPreference = 'Stop'
$version = '1.2.0'
Set-Location $PSScriptRoot
function Test-Exit { if ($LASTEXITCODE) { throw "failed with exit code $LASTEXITCODE" } }

python test_noosmouse.py; Test-Exit
if (-not (Test-Path .venv\Scripts\pyinstaller.exe)) {
    python -m venv .venv; Test-Exit
    .venv\Scripts\python -m pip install --quiet --disable-pip-version-check pyinstaller==6.22.3; Test-Exit
}
New-Item -ItemType Directory -Force build | Out-Null
$numbers = $version.Replace('.', ', ') + ', 0'
@"
VSVersionInfo(
  ffi=FixedFileInfo(filevers=($numbers), prodvers=($numbers)),
  kids=[StringFileInfo([StringTable('040904B0', [
      StringStruct('FileDescription', 'noosmouse'), StringStruct('ProductName', 'noosmouse'),
      StringStruct('FileVersion', '$version'), StringStruct('ProductVersion', '$version'),
      StringStruct('OriginalFilename', 'noosmouse.exe')])]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])])
"@ | Set-Content build\version.txt -Encoding ascii
.venv\Scripts\pyinstaller --noconfirm --clean --log-level ERROR --onefile --windowed --name noosmouse `
    --add-data "$PSScriptRoot\noosmouse.ico;." --icon "$PSScriptRoot\noosmouse.ico" --version-file "$PSScriptRoot\build\version.txt" `
    --specpath build noosmouse.py; Test-Exit

$app = "$env:LOCALAPPDATA\Programs\noosmouse"
# The exe runs as two processes; when the newer one stops, the older cleans up and ends.
$running = Get-Process noosmouse -ErrorAction SilentlyContinue |
    Where-Object Path -eq "$app\noosmouse.exe" | Sort-Object StartTime
if ($running) { Stop-Process $running[-1] -Force; $running | Wait-Process -Timeout 15 }
if (Test-Path $app) { Remove-Item -Recurse -Force $app }
New-Item -ItemType Directory $app | Out-Null
Copy-Item dist\noosmouse.exe $app
$shell = New-Object -ComObject WScript.Shell
foreach ($folder in 'Programs', 'Startup') {
    $link = $shell.CreateShortcut("$([Environment]::GetFolderPath($folder))\noosmouse.lnk")
    $link.TargetPath = "$app\noosmouse.exe"
    $link.Arguments = ''
    $link.WorkingDirectory = $app
    $link.IconLocation = "$app\noosmouse.exe,0"
    $link.Save()
}
Start-Process "$app\noosmouse.exe"
"noosmouse $version is installed in $app and running"
