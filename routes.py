"""Address a live terminal instance; a pane number alone is not a session identity."""
import json
import os
from pathlib import Path
import subprocess
import time
import uuid
import ctypes

ROOT=Path(__file__).resolve().parent

def terminal_origin(env):
    pane=env.get("WEZTERM_PANE","")
    if pane.isdecimal():
        return {"host":"wez","pane":pane,"socket":env.get("WEZTERM_UNIX_SOCKET","")}
    return {"host":"wt" if env.get("WT_SESSION") else "unknown","wt":env.get("WT_SESSION","")}

def bottom_right(area,size):
    x,y,r,b=area
    w,h=[min(1,max(.1,float(v))) for v in size]
    return r-round((r-x)*w),b-round((b-y)*h),r,b

def terminal_rect(cfg,area):
    from core import position
    if cfg.get("terminal_layout"): return position(cfg["terminal_layout"],area)
    return bottom_right(area,cfg.get("terminal_size",[.5,.5]))

def select_pane(rows,pane,marker):
    for row in rows:
        if str(row["pane_id"])==pane and f"[GB:{marker}]" in row["title"]:
            return row["pane_id"]
    raise ValueError("原会话已关闭或标签标记不可见。")

def activate(origin,marker):
    # Only a GUID is allowed in the terminal marker.
    marker=str(uuid.UUID(marker))
    if origin.get("host")=="wt":
        result=subprocess.run(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File",
            str(ROOT/"claude_tab.ps1"),marker],creationflags=subprocess.CREATE_NO_WINDOW,timeout=12,capture_output=True)
        if result.returncode: raise ValueError("未找到唯一的 Windows Terminal 原标签，可能已关闭或被重命名。")
        h=int(result.stdout.strip())
        import windows as win
        if win.gui.GetForegroundWindow()!=h: ctypes.windll.user32.SetForegroundWindow(h)
        if win.gui.GetForegroundWindow()!=h:
            win.gui.FlashWindow(h,True)
            raise ValueError("原 Windows Terminal 标签已选中；请点击闪烁的任务栏窗口。")
    elif origin.get("host")=="wez":
        env=os.environ.copy()
        if origin.get("socket"): env["WEZTERM_UNIX_SOCKET"]=origin["socket"]
        def cli(*args):
            p=subprocess.run(["wezterm","cli","--no-auto-start",*args],capture_output=True,timeout=6,env=env,
                             creationflags=subprocess.CREATE_NO_WINDOW)
            if p.returncode: raise ValueError("WezTerm 实例已关闭或无法连接。")
            return p.stdout
        # The TUI may acknowledge its internal session before OSC 2 propagates
        # to the mux. Wait for the exact marker, never select by number alone.
        for attempt in range(10):
            try:
                pane=select_pane(json.loads(cli("list","--format","json")),origin["pane"],marker)
                break
            except ValueError:
                if attempt==9: raise
                time.sleep(.12)
        cli("activate-pane","--pane-id",str(pane))
        # Some Windows builds change the active pane without raising the native window.
        import windows as win
        for _ in range(10):
            hits=[h for h in win.terminals() if win.gui.GetClassName(h)!=win.TERMINAL and f"[GB:{marker}]" in win.gui.GetWindowText(h)]
            if len(hits)==1:
                h=hits[0]
                if win.gui.IsIconic(h): win.gui.ShowWindow(h,9)
                if win.gui.GetForegroundWindow()!=h:
                    ctypes.windll.user32.SetForegroundWindow(h)
                    for _ in range(6):
                        if win.gui.GetForegroundWindow()==h: break
                        time.sleep(.05)
                    if win.gui.GetForegroundWindow()!=h:
                        win.gui.FlashWindow(h,True)
                        raise ValueError("原 WezTerm 标签已选中；Windows 阻止置前，请点击闪烁的任务栏窗口。")
                return
            time.sleep(.1)
        raise ValueError("已选中 WezTerm pane，但自定义窗口标题未能确认前台窗口。")
    else:
        raise ValueError("此终端可接收通知，暂不支持精确回跳。")
