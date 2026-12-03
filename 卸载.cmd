@echo off
cd /d "%~dp0"
for %%F in ("%~dp0*.exe") do "%%F" --uninstall
if errorlevel 1 (
  echo UNINSTALL FAILED.
) else (
  echo UNINSTALL OK. Layout/history are kept; you can delete this folder.
)
pause
