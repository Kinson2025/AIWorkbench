"""Generate documentation screenshots from a temporary panel instance."""
import os
import sys
import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import windows as win
import sound


def _bmp_to_png(bmp_path, png_path):
    """Convert BMP to PNG using PowerShell System.Drawing."""
    ps = f"""
Add-Type -AssemblyName System.Drawing
$img = [System.Drawing.Image]::FromFile('{bmp_path.as_posix()}')
$img.Save('{png_path.as_posix()}', [System.Drawing.Imaging.ImageFormat]::Png)
$img.Dispose()
"""
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-Command", ps],
        capture_output=True, check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def _populate_history(panel):
    """Add generic sample entries to the history table."""
    now = int(__import__("time").time() * 1000)
    samples = [
        {"kind": "done", "source": "opencode", "title": "sample-project-a", "time": now - 120000, "origin": {"host": "wt"}},
        {"kind": "permission", "source": "claude", "title": "sample-project-b", "time": now - 60000, "origin": {"host": "wez"}},
        {"kind": "question", "source": "opencode", "title": "sample-project-c", "time": now - 30000, "origin": {"host": "wt"}},
        {"kind": "error", "source": "claude", "title": "sample-project-a", "time": now, "origin": {"host": "wt"}},
    ]
    panel.recent = samples
    panel.refresh()


def _populate_windows(panel):
    """Add generic sample entries to the window list."""
    panel.cfg["windows"] = [
        {"name": "sample-project-a", "match": "sample-project-a", "exe": "C:\\sample\\app.exe", "launch": ["C:\\sample\\app.exe"], "auto": True, "layout": [0.0, 0.0, 0.5, 1.0]},
        {"name": "sample-project-b", "match": "sample-project-b", "exe": "C:\\sample\\tool.exe", "launch": ["C:\\sample\\tool.exe"], "auto": False, "layout": [0.5, 0.0, 1.0, 0.5]},
    ]
    panel.draft = panel.cfg
    panel.refresh_wlist()


def make_screenshots(output_dir):
    """Create three PNG screenshots from a temporary panel instance."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        import workbench as b

        # Pre-generate sound file so settings page shows it
        sound.ensure(tmp_path, "清脆铃")

        root = tk.Tk()
        root.withdraw()
        root.update()

        with patch.object(b.Panel, "tray"), patch.object(b.Panel, "_poll_windows"), \
             patch.object(b.Panel, "tick", lambda self: None), patch.object(b, "DATA", tmp_path):
            panel = b.Panel(root)

        root.title("AI Workbench")
        root.geometry("740x570+100+100")
        root.deiconify()
        for _ in range(10):
            root.update()

        hwnd = root.winfo_id()

        # Terminal tab
        panel.tabs.select(0)
        _populate_history(panel)
        for _ in range(10):
            root.update()
        bmp = tmp_path / "terminal.bmp"
        win.capture(hwnd, bmp)
        png = output_dir / "terminal.png"
        _bmp_to_png(bmp, png)
        bmp.unlink(missing_ok=True)
        results.append(png)

        # Tools tab
        panel.tabs.select(1)
        _populate_windows(panel)
        for _ in range(10):
            root.update()
        bmp = tmp_path / "tools.bmp"
        win.capture(hwnd, bmp)
        png = output_dir / "tools.png"
        _bmp_to_png(bmp, png)
        bmp.unlink(missing_ok=True)
        results.append(png)

        # Settings tab
        panel.tabs.select(2)
        for _ in range(10):
            root.update()
        bmp = tmp_path / "settings.bmp"
        win.capture(hwnd, bmp)
        png = output_dir / "settings.png"
        _bmp_to_png(bmp, png)
        bmp.unlink(missing_ok=True)
        results.append(png)

        root.destroy()

    return results


def main():
    if len(sys.argv) < 2:
        print("Usage: python tools/make_screenshots.py <output_dir>")
        sys.exit(1)
    out = Path(sys.argv[1])
    paths = make_screenshots(out)
    for p in paths:
        print(f"  {p}  ({p.stat().st_size:,} bytes)")
    print(f"Generated {len(paths)} screenshots in {out}")


if __name__ == "__main__":
    main()
