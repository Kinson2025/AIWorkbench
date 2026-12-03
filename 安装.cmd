@echo off
cd /d "%~dp0"
for %%F in ("%~dp0*.exe") do "%%F" --install
if errorlevel 1 (
  echo INSTALL FAILED.
) else (
  echo INSTALL OK. Double-click the app exe to start.
  echo Then: in OpenCode run /reload; reopen Claude sessions.
)
pause
