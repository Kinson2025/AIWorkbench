# Build portable exe (no Python on target). Run on a dev machine with Python+pywin32+PyInstaller.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install pyinstaller 2>$null
python -m PyInstaller --noconfirm AI工作台.spec
Write-Host "Portable output: $PSScriptRoot\dist\AI工作台\AI工作台.exe"
Write-Host "Copy the whole dist\AI工作台 folder to the target Win10 x64 machine, then run: AI工作台.exe --install"
