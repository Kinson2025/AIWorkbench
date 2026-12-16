# AI Workbench

> A Windows tray utility for AI developers: precise notifications from OpenCode / Claude Code, one-click session jump-back, terminal & window layout management, and custom notification sounds.

![Platform](https://img.shields.io/badge/platform-Windows-blue)
![Python](https://img.shields.io/badge/python-3.12-green)
![License](https://img.shields.io/badge/license-MIT-orange)
![Version](https://img.shields.io/badge/version-v1.3-brightgreen)

> **Note:** The application UI is in Chinese. This documentation is written in English for international readers.

![Terminal tab](docs/screenshots/terminal.png)

---

## Features

- **Smart Notifications** — Four event types (task done, waiting for permission, waiting for answer, error stop) with per-source toggles for OpenCode and Claude Code
- **Session Jump-Back** — Click a notification to return to the exact terminal tab and session; supports Windows Terminal (UI Automation) and WezTerm (mux socket)
- **Window Layout Management** — Save and auto-apply positions/sizes for terminals and arbitrary windows; new windows snap into place on first appearance
- **Universal Window Registry** — Register any exe, file, or folder; double-click to launch, right-click to edit the launch path
- **Notification Sounds** — 6 built-in synthesized chimes + custom WAV support + preview
- **Skills Manager** — List OpenCode skills by location, enable/disable/reset via permission rules, no file edits
- **DPI-Aware** — Fonts, row heights, and column widths scale with system DPI; no text clipping
- **Persistent Memory** — Window size/position, column widths, notification history, and layout configs all survive restarts

---

## Quick Start

### Option 1: Download Portable Package (recommended)

1. Go to [Releases](https://github.com/Kinson2025/AIWorkbench/releases/latest) and download `AIWorkbench-v1.3-win-x64-portable.zip`
2. Extract to any directory
3. Double-click `安装.cmd` (Install)
4. Double-click `AIWorkbench.exe` to launch

### Option 2: Build from Source

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt pyinstaller
powershell -ExecutionPolicy Bypass -File build_exe.ps1
```

Output is in `dist\AIWorkbench\`. Double-click `安装.cmd` to install.

### Option 3: Run from Python Source

```bash
git clone https://github.com/Kinson2025/AIWorkbench.git
cd AIWorkbench
pip install -r requirements.txt
python workbench.py --install
python workbench.py
```

> After installing, run `/reload` in any open OpenCode session and restart Claude Code sessions for notifications to take effect.

---

## Documentation

| Document | Description |
|----------|-------------|
| [Installation Guide](docs/INSTALL.md) | Three install paths, SmartScreen handling, uninstall |
| [User Guide](docs/USAGE.md) | Detailed tab-by-tab guide, notification routing, sounds, layout rules, FAQ |
| [Changelog](docs/CHANGELOG.md) | Changes from v1.0 through v1.3 |
| [Contributing](CONTRIBUTING.md) | Dev environment, testing, building |

---

## How Notifications & Jump-Back Work

The workbench receives structured events from the OpenCode V2 TUI plugin and Claude Code hooks — no window binding required. Each notification carries a unique routing credential.

- **Windows Terminal** — Uses UI Automation to select the original tab by a unique marker embedded in the tab title
- **WezTerm** — Locates the pane via mux socket and `WEZTERM_PANE`, verifies the marker, then calls `wezterm cli activate-pane`
- **Other terminals** — Can receive notifications but do not support precise jump-back

---

## Skills Manager

The **Skills** tab lists the skills OpenCode exposes for a chosen location (leave blank for the user directory, or point it at a project). Each row shows the skill's source (built-in / plugin / user-global / compat / project / MCP) and the enable/disable state that *this tool* manages.

- **Disable** writes a `{"action":"skill","resource":"<id>","effect":"deny"}` rule into the global `opencode.jsonc` `permissions` array — the model can no longer see or load that skill.
- **Enable** writes an `allow` rule; **Reset** removes the rule this tool added, handing control back to OpenCode's own rules.
- Only the tool's own rule (marked with a trailing `// aiworkbench` comment) is ever touched. Comments, key order, indentation, line endings, and BOM in your config are preserved byte-for-byte; a `.before-aiworkbench.json` backup is written on first change.
- Changes take effect immediately (the tool calls `opencode reload`) and are **not** reverted by the bottom Cancel — same semantics as deleting history or applying a layout.

## Screenshots

| Terminal | Tools | Skills | Settings |
|----------|-------|--------|----------|
| ![Terminal](docs/screenshots/terminal.png) | ![Tools](docs/screenshots/tools.png) | ![Skills](docs/screenshots/skills.png) | ![Settings](docs/screenshots/settings.png) |

---

## FAQ

- **No notifications?** Confirm OpenCode ran `/reload` and Claude sessions were restarted. Check Windows Focus Assist / notification settings.
- **Click doesn't jump to the right tab?** The session may have been closed or the tab title changed. The default title marker must be preserved.
- **Double-click launches the wrong app?** Right-click the entry → "Edit launch path" → enter the full command with arguments.
- **Not starting at boot?** Go to Settings → check "Start at login" → click Apply or OK.
- **SmartScreen blocks the exe?** Unsigned executables may trigger warnings. Choose "More info" → "Run anyway", or add the folder to your antivirus whitelist.

---

## Development

```bash
python -m unittest discover
python acceptance.py
```

---

## License

[MIT](LICENSE)
