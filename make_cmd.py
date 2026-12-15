"""Regenerate 安装.cmd / 卸载.cmd as ASCII-only batch files.

Why ASCII: cmd.exe tokenizes on raw bytes, and Chinese (GBK) trail bytes fall in the
ASCII range, so Chinese inside a .bat breaks parsing. The exe is located with a
wildcard so its name never appears in code. `start /wait` makes cmd block until the
GUI-subsystem exe finishes, then we verify the registry key to report the real result.
See docs/USAGE.md for Chinese instructions."""
from pathlib import Path

INSTALL = (
    "@echo off\r\n"
    'cd /d "%~dp0"\r\n'
    'for %%F in ("%~dp0*.exe") do start "" /wait "%%F" --install\r\n'
    'reg query "HKCU\\Software\\Classes\\aiworkbench" >nul 2>&1\r\n'
    "if errorlevel 1 (\r\n"
    "  echo INSTALL FAILED - registry key missing.\r\n"
    ") else (\r\n"
    "  echo INSTALL OK. Double-click the app exe to start.\r\n"
    "  echo Then: in OpenCode run /reload; reopen Claude sessions.\r\n"
    ")\r\n"
    "pause\r\n"
)

UNINSTALL = (
    "@echo off\r\n"
    'cd /d "%~dp0"\r\n'
    'for %%F in ("%~dp0*.exe") do start "" /wait "%%F" --uninstall\r\n'
    'reg query "HKCU\\Software\\Classes\\aiworkbench" >nul 2>&1\r\n'
    "if errorlevel 1 (\r\n"
    "  echo UNINSTALL OK. Layout/history are kept; you can delete this folder.\r\n"
    ") else (\r\n"
    "  echo UNINSTALL FAILED - registry key still present.\r\n"
    ")\r\n"
    "pause\r\n"
)


def write_scripts(folder):
    """Write 安装.cmd and 卸载.cmd into the given folder."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "安装.cmd").write_bytes(INSTALL.encode("ascii"))
    (folder / "卸载.cmd").write_bytes(UNINSTALL.encode("ascii"))


def main():
    root = Path(__file__).resolve().parent
    dist = root / "dist" / "AIWorkbench"
    if not dist.exists():
        print("dist/AIWorkbench not found, skipping")
        return
    write_scripts(dist)
    print("wrote ASCII cmd to", dist)


if __name__ == "__main__":
    main()
