# User Guide

> The application UI is in Chinese. This guide explains each feature in English.

## Launch & Tray

- Double-click `AIWorkbench.exe` or run `python workbench.py` to open the settings window
- Add `--tray` to start silently in the system tray
- **Left-click** tray icon = open settings window
- **Right-click** tray icon = open / quit
- Closing the settings window does not quit the app — it stays in the tray

## Bottom Buttons

| Button | Action |
|--------|--------|
| **确定** (OK) | Save all settings, hide to tray |
| **应用** (Apply) | Save all settings, keep window open |
| **取消** (Cancel) / **×** | Discard unsaved changes, hide window |

> Immediate actions (delete history, apply layout, add window) are not affected by Cancel.

---

## Terminal Tab

![Terminal tab](screenshots/terminal.png)

### Notification Toggles

Two independent switches:
- `OpenCode ☑ 开启通知` (Enable notifications)
- `Claude Code ☑ 开启通知` (Enable notifications)

Turning off a source = silent + no popup, but history is still recorded.

### Four Notification Types

| Type | Trigger |
|------|---------|
| 本轮完成 (Task Done) | OpenCode `session.execution.succeeded` / Claude `Stop` |
| 等待授权 (Permission) | OpenCode `permission.asked` / Claude `PermissionRequest` |
| 等待回答 (Question) | OpenCode `form.created` / Claude `AskUserQuestion` / `Elicitation` |
| 出错停止 (Error) | OpenCode `session.execution.failed` / Claude `StopFailure` |

Auto-retries and subagent completions do not create new entries.

### Notification History

- Five columns: Time, Source, Status, Terminal, Project/Session
- **Double-click** a row = jump back to the original session
- Multi-select delete and clear-all supported
- Column widths are draggable and auto-persisted

### Terminal Window Layout

1. Click **设置布局** (Set Layout) → select a terminal → drag it to the desired position → click **确认** (Confirm) in the panel (confirm = save)
2. Click **应用布局** (Apply Layout) → all Windows Terminal / WezTerm windows move to the saved layout
3. Check **自动套用** (Auto-apply) → newly opened terminals snap into place on first appearance

> Default layout (before any save): bottom-right corner of each monitor. Terminals already open when the panel starts are not moved.

---

## Tools Tab

![Tools tab](screenshots/tools.png)

Universal window layout management.

### Adding a Window

Click **新增** (Add) → select from currently open windows, or click **启动…** (Launch…) to pick an exe, file, or folder.

After registration, the entry records: process / window class / title as the match identity.

### Operations

| Action | Effect |
|--------|--------|
| **Double-click entry** | Launch / show the window |
| **Right-click** | Edit launch path… / Delete |
| **设置布局** (Set Layout) | Select window → drag to position → confirm in panel |
| **应用布局** (Apply Layout) | Apply layout to current matching windows |
| **自动套用** (Auto-apply) | Window snaps into place next time it appears (first appearance only) |
| **截取窗口** (Capture) | Screenshot the selected window's client area |

### Command-Line Capture & Click

```bash
python workbench.py --capture <title keyword>
python workbench.py --click X Y <title keyword>
```

Captures or clicks using client-area coordinates.

---

## Settings Tab

![Settings tab](screenshots/settings.png)

### Auto-Start at Login

Check "开机自启（登录后隐藏到托盘）" to start silently in the tray at Windows login. No windows opened, no terminals launched.

### Notification Sounds

6 built-in chimes (synthesized with Python stdlib, each with a distinct character):

| Name | Style |
|------|-------|
| 清脆铃 (Crisp Bell) | Rising triple bell + harmonic shimmer (default) |
| 柔和钟 (Soft Chime) | Low tones, long sustain |
| 上扬琶音 (Rising Arpeggio) | C-E-G-C, bright |
| 电子叮 (Electronic Ding) | Short, high-frequency |
| 空灵音 (Ethereal Tone) | Soft perfect fifth |
| 低鸣号 (Low Horn) | Deep brass-like swell |

How to use:
1. Select a preset from the dropdown → click **试听** (Preview) to hear it
2. Select **自定义…** (Custom…) to pick your own `.wav` file
3. Click **应用** (Apply) or **确定** (OK) to save

> Turning off "播放提示音" (Play sound) = silent notifications, popup still shown.

---

## Session Jump-Back Mechanism

The workbench receives structured events from the OpenCode V2 TUI plugin and Claude Code hooks. No window binding is required. Each notification carries a unique routing credential.

### Windows Terminal

Uses Windows UI Automation to select the original tab by a unique `[GB:uuid]` marker in the tab title. The app must be allowed to update tab titles. Each AI client should use a separate tab.

### WezTerm

Locates the pane via the instance's mux socket and `WEZTERM_PANE` environment variable. Verifies the `[GB:uuid]` marker, then calls `wezterm cli activate-pane`. Supports tabs and splits. `wezterm.exe` must be in PATH.

If custom titles or Windows foreground policy prevent window confirmation/focus, a prompt is shown instead of opening a new session.

### Other Terminals

Can receive events but do not support precise jump-back. Old notifications without terminal instance records cannot jump back. After the original client exits or the OpenCode plugin reloads, old notifications do not guess a new target.

---

## Window Geometry & Column Width Persistence

- Main window size and position are saved automatically after resizing (~0.7s debounce)
- Also saved on OK / Cancel / Quit
- If the saved position is off-screen, the app resets to a safe position on next launch
- Treeview column widths are saved when you drag them and restored on next launch
- Stretch columns (the last column that follows window width) are not saved to avoid feedback loops

---

## FAQ

**No notifications?**
Confirm OpenCode ran `/reload` and Claude sessions were restarted. Check Windows Focus Assist / notification settings.

**Click doesn't jump to the right tab?**
The session may have been closed or the tab title changed. The default `[GB:...]` marker must be preserved.

**Double-click launches the wrong app?**
Right-click → "Edit launch path" → enter the full command with arguments. Save takes effect immediately.

**Not starting at boot?**
Go to Settings tab → check "Start at login" → click Apply or OK.

**Text clipped on high-DPI?**
Fixed in v1.2 — Treeview fonts, row heights, and column widths now follow system DPI scaling. If issues persist, drag column widths (they auto-persist).

**Window size reverts to default?**
Fixed in v1.2. Make sure you're running the latest version.
