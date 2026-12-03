# Build portable exe (no Python on target). Run on a dev machine with Python+pywin32+PyInstaller.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install pyinstaller 2>$null 1>$null
python -m PyInstaller --noconfirm AIWorkbench.spec
Copy-Item 安装.cmd,卸载.cmd dist\AIWorkbench\ -Force
Write-Host "Portable output: $PSScriptRoot\dist\AIWorkbench\  (双击 安装.cmd / 卸载.cmd)"
