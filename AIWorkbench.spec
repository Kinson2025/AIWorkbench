# -*- mode: python ; coding: utf-8 -*-
# Portable (onedir) build: dist/AIWorkbench/ contains AIWorkbench.exe + _internal.
# Copy that whole folder to another Win10 x64 machine; no Python needed.
a = Analysis(
    ['workbench.py'],
    pathex=[],
    binaries=[],
    datas=[('toast.ps1', '.'), ('claude_tab.ps1', '.'), ('bridge/tui.ts', 'bridge')],
    hiddenimports=[
        'win32gui', 'win32api', 'win32con', 'win32process', 'win32ui', 'win32event',
        'win32com', 'win32com.client', 'pythoncom', 'pywintypes',
        'claude_hook', 'windowreg', 'routes', 'notifications', 'integrations', 'windows', 'core', 'skills',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name='AIWorkbench',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='AIWorkbench')
