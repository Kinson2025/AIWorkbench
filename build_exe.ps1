# Build portable exe (no Python on target). Run on a dev machine with Python+pywin32+PyInstaller.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install pyinstaller 2>$null 1>$null
python -m PyInstaller --noconfirm AI工作台.spec
Copy-Item 安装.cmd,卸载.cmd dist\AI工作台\ -Force
Write-Host "Portable output: $PSScriptRoot\dist\AI工作台\  (双击 安装.cmd / 卸载.cmd)"
