# Changelog

## v1.4 — Skills Manager

- New **Skills** tab: list OpenCode skills for a chosen location (user dir or project), with source classification (built-in / plugin / user-global / compat / project / MCP) and cold-location retry
- Enable / disable / reset a skill by writing a single `// aiworkbench`-marked permission rule into the global `opencode.jsonc`
- Multi-select (Ctrl/Shift) for batch enable / disable / reset in one confirmed write
- Byte-preserving JSONC editing: comments, key order, indentation, CRLF/LF, and BOM survive a disable→enable→reset round-trip; atomic write + backup + post-write validation
- Search box, double-click to open `SKILL.md`, reveal in Explorer; graceful "not connected" handling when OpenCode is unavailable
- Action rows and status bars stay visible when the window is shortened (bottom-anchored layout)

## v1.3 — Notification Sounds

- 6 built-in synthesized chimes selectable via dropdown (Crisp Bell, Soft Chime, Rising Arpeggio, Electronic Ding, Ethereal Tone, Low Horn)
- Custom WAV file support
- Preview button
- Toast switched to silent; sound played by the app via `winsound`
- Removed redundant description text

## v1.2 — DPI Scaling & Layout Memory

- Renamed to English: AIWorkbench / AI Workbench
- Treeview fonts, row heights, and column widths scale with system DPI
- Main window size and position persisted (with off-screen reset)
- Column widths draggable and auto-persisted
- Fixed geometry/column-width being reverted by `persist()`
- Reliable self-check in 安装.cmd / 卸载.cmd

## v1.1 — Remove Default Godot

- Godot no longer pre-registered as a window entry

## v1.0 — Three-Tab Workbench

- Terminal tab: independent OpenCode / Claude Code notification toggles, four event types
- Terminal window layout: set / apply / auto-apply
- Tools tab: universal window layout registry, double-click launch, right-click edit path
- Settings tab: auto-start at login
- Stable tray: left-click to open, right-click menu to quit
- Session jump-back: Windows Terminal (UI Automation), WezTerm (mux socket)
- Notification history: multi-select delete, clear, double-click to jump
- Portable package: PyInstaller onedir, no Python required on target
