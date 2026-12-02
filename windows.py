import ctypes
import os
import functools
import re
from pathlib import Path
import win32api
import win32con as con
import win32gui as gui
import win32process
import win32ui

user = ctypes.windll.user32
user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
TERMINAL = "CASCADIA_HOSTING_WINDOW_CLASS"


def windows():
    found = []
    def collect(h, _):
        if gui.IsWindowVisible(h) and gui.GetWindowText(h):
            found.append(h)
    gui.EnumWindows(collect, None)
    return found


def terminal(saved=0):
    if saved and gui.IsWindow(saved) and gui.GetClassName(saved) == TERMINAL:
        return saved
    candidates = [h for h in windows() if gui.GetClassName(h) == TERMINAL and not gui.IsIconic(h)]
    return next((h for h in candidates if gui.GetWindowText(h).startswith("OC |")), candidates[0] if len(candidates)==1 else 0)


def terminals():
    return [h for h in windows() if gui.GetClassName(h) in {TERMINAL,"org.wezfurlong.wezterm"}]


def workarea(h):
    m = win32api.MonitorFromWindow(h or gui.GetDesktopWindow(), con.MONITOR_DEFAULTTONEAREST)
    return win32api.GetMonitorInfo(m)["Work"]


def move(h, rect):
    if gui.IsIconic(h) or gui.GetWindowPlacement(h)[1] == con.SW_SHOWMAXIMIZED:
        gui.ShowWindow(h, con.SW_RESTORE)
    x,y,r,b = rect
    gui.SetWindowPos(h, 0, x,y,r-x,b-y, con.SWP_NOACTIVATE | con.SWP_NOZORDER)


@functools.lru_cache(maxsize=64)
def _project_arg(pid, hwnd):
    # The 4.3 player registers its top-level window as "Engine", not "Godot".
    import win32com.client
    processes = win32com.client.GetObject("winmgmts:").ExecQuery(
        f"SELECT CommandLine FROM Win32_Process WHERE ProcessId={int(pid)}")
    for process in processes:
        m = re.search(r'(?:^|\s)"?--path"?\s+(?:"([^"]+)"|(\S+))', process.CommandLine or "")
        if m: return Path(m[1] or m[2]).resolve()
    return None


def game(project):
    file = Path(project)
    if not file.is_file(): return 0
    name = re.search(r'^config/name="(.+)"', file.read_text(encoding="utf-8-sig"), re.M)
    if not name: return 0
    for h in windows():
        if gui.GetWindowText(h) not in {name[1], name[1]+" (DEBUG)"}: continue
        if gui.GetClassName(h) == "Engine" and _project_arg(win32process.GetWindowThreadProcessId(h)[1],h)==file.parent.resolve():
            return h
    return 0


def capture(h, dest):
    """Capture client pixels of the selected HWND without including other apps."""
    if not h or gui.IsIconic(h): raise ValueError("窗口不可见")
    _,_,w,height = gui.GetClientRect(h)
    src = gui.GetDC(h)
    dc = win32ui.CreateDCFromHandle(src)
    mem = dc.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap()
    bmp.CreateCompatibleBitmap(dc,w,height)
    old = mem.SelectObject(bmp)
    try:
        if not user.PrintWindow(h, mem.GetSafeHdc(), 3): raise ValueError("窗口截图失败")
        pixels = bmp.GetBitmapBits(True)
        if len(set(pixels[::64])) < 2: raise ValueError("窗口未返回有效画面，请保持窗口可见后重试")
        bmp.SaveBitmapFile(mem, os.fspath(dest))
    finally:
        mem.SelectObject(old)
        gui.DeleteObject(bmp.GetHandle()); mem.DeleteDC(); gui.ReleaseDC(h,src)


def click_client(h, x, y):
    """Coordinates in pixels of the captured client, not the entire screen."""
    if not h or gui.IsIconic(h): raise ValueError("窗口不可见")
    _,_,width,height=gui.GetClientRect(h)
    if not (0<=x<width and 0<=y<height): raise ValueError("点击位置不在当前窗口画面内")
    point=gui.ClientToScreen(h,(x,y))
    at=gui.WindowFromPoint(point)
    if at!=h and not gui.IsChild(h,at): raise ValueError("窗口被遮挡，请先显示窗口再试")
    win32api.SetCursorPos(point)
    win32api.mouse_event(con.MOUSEEVENTF_LEFTDOWN,0,0)
    win32api.mouse_event(con.MOUSEEVENTF_LEFTUP,0,0)


def process_exe(pid):
    k=ctypes.windll.kernel32
    h=k.OpenProcess(0x1000,False,int(pid))
    if not h: return ""
    try:
        buf=ctypes.create_unicode_buffer(1024); n=ctypes.c_ulong(1024)
        return buf.value if k.QueryFullProcessImageNameW(h,0,buf,ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(h)


def info(h):
    pid=win32process.GetWindowThreadProcessId(h)[1]
    return {"hwnd":h,"pid":pid,"exe":process_exe(pid),"cls":gui.GetClassName(h),"title":gui.GetWindowText(h)}


def split_cmd(cmd):
    """Windows-aware argv split (CommandLineToArgvW), returns list or []."""
    shell32=ctypes.windll.shell32
    shell32.CommandLineToArgvW.restype=ctypes.POINTER(ctypes.c_wchar_p)
    shell32.CommandLineToArgvW.argtypes=[ctypes.c_wchar_p,ctypes.POINTER(ctypes.c_int)]
    n=ctypes.c_int(0)
    arr=shell32.CommandLineToArgvW(cmd,ctypes.byref(n))
    if not arr: return []
    try:
        return [arr[i] for i in range(n.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(arr,ctypes.c_void_p))


def all_windows():
    return [info(h) for h in windows()]


def match(entry):
    import windowreg
    return [i["hwnd"] for i in all_windows() if windowreg.matches(entry,i)]


def find_project(name, roots):
    """Locate a Godot project dir whose config/name equals name, near given roots."""
    for root in roots:
        root=Path(root)
        if not root.is_dir(): continue
        stack=[(root,0)]
        while stack:
            d,depth=stack.pop()
            pp=d/"project.godot"
            if pp.is_file():
                m=re.search(r'^config/name="(.+)"', pp.read_text(encoding="utf-8-sig",errors="ignore"), re.M)
                if m and m[1]==name: return d
            if depth<2:
                try: stack.extend((c,depth+1) for c in d.iterdir() if c.is_dir())
                except OSError: pass
    return None
