# Build portable exe (no Python on target). Run on a dev machine with Python+pywin32+PyInstaller.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install pyinstaller 2>$null 1>$null
python -m PyInstaller --noconfirm AIWorkbench.spec
python make_cmd.py
Write-Host "Portable output: $PSScriptRoot\dist\AIWorkbench\"
