@echo off
cd /d "%~dp0"
for %%F in ("%~dp0*.exe") do start "" /wait "%%F" --uninstall
reg query "HKCU\Software\Classes\aiworkbench" >nul 2>&1
if errorlevel 1 (
  echo UNINSTALL OK. Layout/history are kept; you can delete this folder.
) else (
  echo UNINSTALL FAILED - registry key still present.
)
pause
