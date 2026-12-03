# Local Windows build: dist\WriteWise.exe (+ dist\WriteWise-Setup-x.y.z.exe if Inno Setup 6 is installed).
# Release builds for Windows and macOS run automatically on GitHub when a v* tag is pushed.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path .venv)) { python -m venv .venv }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -q -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

& $py scripts\make_icons.py
& $py -m PyInstaller --noconfirm WriteWise.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (Test-Path $iscc) {
    $ver = & $py -c "from writewise import __version__; print(__version__)"
    & $iscc "/DAppVersion=$ver" installer\windows.iss
    Write-Host "Installer: dist\WriteWise-Setup-$ver.exe"
} else {
    Write-Host "Inno Setup not found - skipped the installer. Portable app: dist\WriteWise.exe"
}
