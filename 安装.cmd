@echo off
cd /d "%~dp0"
for %%F in ("%~dp0*.exe") do start "" /wait "%%F" --install
reg query "HKCU\Software\Classes\aiworkbench" >nul 2>&1
if errorlevel 1 (
  echo INSTALL FAILED - registry key missing.
) else (
  echo INSTALL OK. Double-click the app exe to start.
  echo Then: in OpenCode run /reload; reopen Claude sessions.
)
pause
