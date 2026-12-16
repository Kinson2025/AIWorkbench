# Installation Guide

## Option 1: Download Portable Package (recommended)

Best for users who don't want to install Python.

1. Go to [Releases](https://github.com/Kinson2025/AIWorkbench/releases/latest)
2. Download `AIWorkbench-v1.3-win-x64-portable.zip`
3. Extract to any directory (a short path like `D:\Tools\AIWorkbench` is recommended)
4. Double-click **安装.cmd** (Install)
5. Double-click **AIWorkbench.exe** to launch

> First run may trigger Windows SmartScreen. Choose "More info" → "Run anyway". If your antivirus blocks it, add the folder to the whitelist.

After installation:
- Run `/reload` in any open **OpenCode** session
- Restart any open **Claude Code** sessions

Notifications will then take effect.

## Option 2: Build Portable Package from Source

Best for developers or users with a Python environment.

### Requirements

- Windows 10/11 x64
- Python 3.12 (with tkinter)
- pywin32
- PyInstaller

### Steps

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

Output is in `dist\AIWorkbench\`, containing `AIWorkbench.exe`, `_internal\`, `安装.cmd`, and `卸载.cmd`.

Copy the entire `dist\AIWorkbench` folder to the target machine.

## Option 3: Run from Python Source

Best for development and debugging.

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt
python workbench.py --install
python workbench.py          # open settings window
python workbench.py --tray   # start silently in tray
```

## Auto-Start at Login

After installation, open the settings window → **Settings** tab → check "Start at login (hide to tray)" → click **Apply** or **OK**.

This sets a per-user registry Run key. No admin privileges required.

## Uninstall

Double-click **卸载.cmd** (Uninstall) in the portable package directory, or run:

```bash
python workbench.py --uninstall
```

This removes:
- Registry protocol `aiworkbench:`
- Auto-start entry
- OpenCode plugin
- Claude Code hooks

**Preserved**: window layouts, notification history, sound configuration. You can then delete the folder.

## Data Directory

All configuration, history, and temporary files are stored in `%LOCALAPPDATA%\AIWorkbench`. Uninstalling does not delete this directory.
