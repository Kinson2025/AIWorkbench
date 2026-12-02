# Build portable exe (no Python on target). Run on a dev machine with Python+pywin32+PyInstaller.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install pyinstaller 2>$null
python -m PyInstaller --noconfirm GameBench.spec
Write-Host "Portable output: $PSScriptRoot\dist\GameBench\GameBench.exe"
Write-Host "Copy the whole dist\GameBench folder to the target Win10 x64 machine, then run: GameBench.exe --install"
