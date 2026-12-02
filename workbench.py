"""Windows 11 game workbench. State and the local TUI mailbox belong to the current user."""
import json
import os
import shutil
import queue
import subprocess
import sys
import threading
import time
import traceback
import uuid
import winreg
from copy import deepcopy
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import win32event
import win32api
import win32gui as gui
import win32con as wc
from core import normalized, position, session_link, notify_text
import windows as win
from routes import activate,terminal_rect
from integrations import install_hooks, starts_at_login, set_autostart
from notifications import SOURCES, KINDS, eligible, enabled

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ["LOCALAPPDATA"]) / "AI-GameWorkbench"
DATA.mkdir(exist_ok=True)
PROJECT = ROOT.parent / "Xiangqi/project.godot"
ENGINE = ROOT.parent.parent / "Games/godot-4.3/Godot_v4.3-stable_win64.exe"
PLUGIN = Path(os.getenv("XDG_CONFIG_HOME", Path.home()/".config"))/"opencode/plugins/gamebench/tui.ts"


def read(name, default=None):
    try: return json.loads((DATA/name).read_text(encoding="utf8"))
    except (OSError, ValueError): return default


def save(name, value):
    tmp = DATA/(uuid.uuid4().hex+".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")
    tmp.replace(DATA/name)


def settings():
    config = read("settings.json")
    if config: return config
    h = win.terminal()
    area = win.workarea(h)
    low = normalized(gui.GetWindowRect(h), area) if h else [.5,.5,1,1]
    folders = [w for w in win.windows() if gui.GetClassName(w)=="CabinetWClass" and not gui.IsIconic(w)]
    high = [.5,0,1,.5]
    for f in folders:
        box = normalized(gui.GetWindowRect(f), area)
        if .3 < box[0] < .85 and -.05 < box[1] < .25 and box[3]<.8:
            high=box; break
    return dict(terminal=h, low=low, high=high, project=str(PROJECT), sound=True)


def install():
    # Native toast activation is scoped to HKCU; never touch system-wide handlers.
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    command = f'"{pythonw}" "{Path(__file__).resolve()}" --open "%1"'
    for key, values in {
        r"Software\Classes\gamebench":{"":"URL:AI Game Workbench","URL Protocol":""},
        r"Software\Classes\gamebench\shell\open\command":{"":command},
        r"Software\Classes\AppUserModelId\Local.AIGameWorkbench":{"DisplayName":"AI工作台"},
    }.items():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key) as k:
            for name,val in values.items(): winreg.SetValueEx(k,name,0,winreg.REG_SZ,val)
    PLUGIN.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/"bridge/tui.ts",PLUGIN)
    install_hooks()
    cfg=settings(); save("settings.json",cfg)


def notify(event, sound):
    text = notify_text(event.get("kind","done"), str(event.get("title",""))[:140])
    source=event.get("source","opencode")
    env = {**os.environ, "GAMEBENCH_SOURCE":SOURCES[source],
           "GAMEBENCH_LINK":"gamebench:notice/"+event["ticket"],
           "GAMEBENCH_MESSAGE":text["message"],
           "GAMEBENCH_SILENT":"0" if sound and not text["silent"] else "1"}
    return subprocess.Popen(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File",str(ROOT/"toast.ps1")],
                            env=env, creationflags=subprocess.CREATE_NO_WINDOW)


def focus(event):
    if not event or "origin" not in event:
        raise ValueError("旧通知没有记录来源终端，无法准确定位。")
    if event["source"]=="opencode":
        id_=event["id"]; session_link(id_)
        client=str(uuid.UUID(event["client"]))
        if time.time()*1000-read(f"client-{client}.json",{}).get("time",0)>10000:
            raise ValueError("发出通知的 OpenCode 实例已关闭或已重新加载。")
        nonce=uuid.uuid4().hex
        save(f"focus-{client}.json",dict(id=id_,time=int(time.time()*1000),nonce=nonce))
        for _ in range(40):
            if read(f"ack-{client}.json",{}).get("nonce")==nonce: break
            time.sleep(.1)
        else: raise ValueError("原 OpenCode 没有确认切换到该会话。")
    activate(event["origin"],event["marker"])


class Panel:
    def __init__(self,root):
        self.root=root; self.cfg=settings()
        self.game=0; self.recent=read("recent.json",[]); self.pending=[]
        self._found=0; self.results=queue.SimpleQueue(); self.tray_q=queue.Queue()
        threading.Thread(target=self._poll_game,daemon=True).start()
        self.draft=deepcopy(self.cfg); self.saved_login=starts_at_login()
        root.title("AI工作台"); root.geometry("740x570+50+80");root.minsize(590,460)
        root.protocol("WM_DELETE_WINDOW",self.cancel)
        outer=ttk.Frame(root,padding=12);outer.pack(fill="both",expand=True)
        footer=ttk.Frame(outer);footer.pack(side="bottom",fill="x",pady=(10,0))
        self.apply_btn=ttk.Button(footer,text="应用",command=lambda:self.guard(self.persist))
        self.apply_btn.pack(side="right")
        ttk.Button(footer,text="取消",command=self.cancel).pack(side="right",padx=6)
        ttk.Button(footer,text="确定",command=lambda:self.guard(self.ok)).pack(side="right")
        self.tabs=ttk.Notebook(outer);self.tabs.pack(fill="both",expand=True)
        frame,project,settings_page=[ttk.Frame(self.tabs,padding=12) for _ in range(3)]
        for page,name in zip((frame,project,settings_page),("终端","项目","设置")): self.tabs.add(page,text=name)
        pg=ttk.LabelFrame(project,text="游戏项目",padding=10);pg.pack(fill="x")
        self.project=ttk.Label(pg,wraplength=530); self.project.pack(anchor="w",pady=5)
        a=ttk.Frame(pg); a.pack(anchor="w")
        self.button(a,"选择项目",self.pick); self.button(a,"启动 / 显示游戏",self.launch)
        self.button(a,"截取游戏窗口",self.shot)
        gl=ttk.LabelFrame(project,text="游戏窗口布局",padding=10);gl.pack(fill="x",pady=10)
        self.button(gl,"应用布局",self.restore_game); self.button(gl,"设置布局",self.manual_game)
        self.game_bar=ttk.Frame(project,padding=6);self.game_bar.pack(fill="x");self.game_bar.pack_forget()
        self.game_label=ttk.Label(self.game_bar,wraplength=470);self.game_label.pack(side="left",fill="x",expand=True)
        ttk.Button(self.game_bar,text="确认",command=lambda:self.guard(self.confirm_game)).pack(side="right")
        ttk.Button(self.game_bar,text="取消",command=self.cancel_game).pack(side="right",padx=4)
        group=ttk.LabelFrame(frame,text="通知"); group.pack(fill="x",pady=8)
        self.switches={}
        for i,(source,name) in enumerate(SOURCES.items()):
            v=tk.BooleanVar(value=enabled(self.cfg,source)); self.switches[source]=v
            ttk.Label(group,text=name,width=16).grid(row=i,column=0,sticky="w",padx=8)
            ttk.Checkbutton(group,text="开启通知",variable=v,command=self.changed).grid(row=i,column=1,sticky="w")
        self.login=tk.BooleanVar(value=self.saved_login)
        ttk.Checkbutton(settings_page,text="开机自启（登录后隐藏到托盘）",variable=self.login,command=self.changed).pack(anchor="w")
        layout=ttk.LabelFrame(frame,text="终端窗口布局",padding=6);layout.pack(fill="x")
        self.button(layout,"应用布局",self.restore)
        self.button(layout,"设置布局",self.manual_layout)
        self.manual_bar=ttk.Frame(frame,padding=6);self.manual_bar.pack(fill="x");self.manual_bar.pack_forget()
        self.manual_label=ttk.Label(self.manual_bar,wraplength=470);self.manual_label.pack(side="left",fill="x",expand=True)
        ttk.Button(self.manual_bar,text="确认",command=lambda:self.guard(self.confirm_manual)).pack(side="right")
        ttk.Button(self.manual_bar,text="取消",command=self.cancel_manual).pack(side="right",padx=4)
        history=ttk.LabelFrame(frame,text="通知历史 · 双击返回原会话",padding=6);history.pack(fill="both",expand=True,pady=(10,0))
        actions=ttk.Frame(history); actions.pack(side="bottom",anchor="w",pady=4)
        self.list=ttk.Treeview(history,columns=("time","source","kind","host","title"),show="headings",selectmode="extended",height=8)
        for key,label,width in zip(self.list["columns"],("时间","来源","状态","终端","项目 / 会话"),(112,87,82,85,200)):
            self.list.heading(key,text=label);self.list.column(key,width=width,minwidth=50,stretch=key=="title")
        bar=ttk.Scrollbar(history,orient="vertical",command=self.list.yview);bar.pack(side="right",fill="y")
        self.list.configure(yscrollcommand=bar.set);self.list.pack(fill="both",expand=True)
        self.list.tag_configure("alternate",background="#eef4fa")
        self.list.bind("<Double-Button-1>",lambda ev:self.guard(self.open_selected) if self.list.identify_row(ev.y) else None)
        self.list.bind("<Delete>",lambda _:self.guard(self.delete_selected))
        self.button(actions,"删除选中",self.delete_selected)
        self.button(actions,"清空历史",self.clear_history)
        self.refresh()
        self.status=ttk.Label(project);self.status.pack(anchor="w")
        self.changed()
        self.tray()
        self.tick()

    def add_notice(self, e):
        if not eligible(e.get("kind","done")): return
        e=dict(e,time=e.get("time") or int(time.time()*1000),ticket=str(uuid.uuid4()))
        save("route-"+e["ticket"]+".json",e)
        if enabled(self.cfg,e.get("source","opencode")):
            self.pending.append(notify(e, self.cfg.get("sound",True)))
        # Merge with the on-disk list (not our in-memory copy) so restarts or
        # overlapping instances can never drop entries from recent.json.
        disk = read("recent.json", []) or []
        fresh = [x for x in disk
                 if not (x.get("id") == e.get("id") and x.get("time") == e.get("time")
                         and x.get("source","opencode") == e.get("source","opencode")
                         and x.get("kind") == e.get("kind"))]
        self.recent = ([e] + fresh)[:40]
        save("recent.json", self.recent)
        self.refresh()

    def guard(self,fn):
        try: fn()
        except Exception as e: messagebox.showerror("AI工作台",str(e),parent=self.root)

    def button(self,frame,text,fn):
        ttk.Button(frame,text=text,command=lambda:self.guard(fn)).pack(side="left",padx=(0,5))

    def refresh(self):
        self.project.config(text="项目："+str(Path(self.draft["project"]).parent))
        self.list.delete(*self.list.get_children())
        for i,e in enumerate(self.recent):
            ts=e.get("time");stamp=time.strftime("%m-%d %H:%M:%S",time.localtime(ts/1000)) if ts else "—"
            host={"wt":"Windows Terminal","wez":"WezTerm"}.get(e.get("origin",{}).get("host"),"—")
            self.list.insert("","end",iid=str(i),values=(stamp,SOURCES.get(e.get("source","opencode"),"未知"),
                KINDS.get(e.get("kind","done"),{"retry":"自动重试","subagent":"子任务完成"}.get(e.get("kind"),"历史")),host,e["title"]),
                tags=("alternate",) if i%2 else ())

    def persist(self):
        self.changed()
        if self.login.get()!=self.saved_login: set_autostart(self.login.get())
        save("settings.json",self.draft);self.cfg=deepcopy(self.draft)
        self.saved_login=self.login.get();self.changed()

    def changed(self):
        prefs={s:v.get() for s,v in self.switches.items()}
        if "notify_sources" in self.cfg or not all(prefs.values()): self.draft["notify_sources"]=prefs
        else: self.draft.pop("notify_sources",None)
        self.apply_btn.configure(state="normal" if self.draft!=self.cfg or self.login.get()!=self.saved_login else "disabled")

    def ok(self):
        self.persist();self.root.withdraw()

    def cancel(self):
        self.draft=deepcopy(self.cfg)
        for s,v in self.switches.items(): v.set(enabled(self.cfg,s))
        self.login.set(self.saved_login);self.changed();self.refresh();self.root.withdraw()

    def pick(self):
        p=filedialog.askopenfilename(filetypes=[("Godot 项目","project.godot")])
        if p: self.draft["project"]=p; self.changed(); self.refresh()

    def manual_layout(self):
        dlg=tk.Toplevel(self.root);dlg.title("选择要摆放的终端");dlg.transient(self.root)
        ttk.Label(dlg,text="选一个终端，把它拖到想要的位置，再回工作台点「确认」。",wraplength=360).pack(padx=8,pady=6)
        for h in win.terminals():
            if gui.IsIconic(h): continue
            def pick(h=h):
                self._manual=h;dlg.destroy()
                self.manual_label.config(text="已选「%s」：拖到目标位置后点「确认」。"%gui.GetWindowText(h))
                self.manual_bar.pack(fill="x",before=self.list.master)
            ttk.Button(dlg,text=gui.GetWindowText(h),command=pick).pack(fill="x",padx=8,pady=3)
        ttk.Button(dlg,text="取消",command=dlg.destroy).pack()
        dlg.update_idletasks()
        w,h=dlg.winfo_reqwidth(),dlg.winfo_reqheight()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-w)//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-h)//2
        dlg.geometry("+%d+%d"%(max(0,x),max(0,y)))
        dlg.grab_set()

    def confirm_manual(self):
        h=getattr(self,"_manual",0)
        if not h or not gui.IsWindow(h) or gui.IsIconic(h):
            raise ValueError("所选终端已关闭或最小化，请重新选择。")
        rect=normalized(gui.GetWindowRect(h),win.workarea(h))
        # Layout is an immediate action (like delete-history): persist now so
        # 应用布局 works without needing the bottom 应用/确定.
        self.cfg["terminal_layout"]=rect; self.draft["terminal_layout"]=rect
        save("settings.json",self.cfg)
        self.changed();self.cancel_manual()

    def cancel_manual(self):
        self._manual=0;self.manual_bar.pack_forget()

    def restore(self):
        for h in win.terminals(): win.move(h,terminal_rect(self.cfg,win.workarea(h)))

    def restore_game(self):
        if self.game: win.move(self.game,position(self.cfg["high"],win.workarea(self.game)))

    def manual_game(self):
        if not self.game or not gui.IsWindow(self.game) or gui.IsIconic(self.game):
            raise ValueError("请先启动并显示游戏窗口。")
        self.game_label.config(text="把游戏窗口拖到想要的位置，然后点「确认」。")
        self.game_bar.pack(fill="x",before=self.status)

    def confirm_game(self):
        if not self.game or not gui.IsWindow(self.game) or gui.IsIconic(self.game):
            raise ValueError("游戏窗口已关闭或最小化，请重新设置。")
        rect=normalized(gui.GetWindowRect(self.game),win.workarea(self.game))
        self.cfg["high"]=rect; self.draft["high"]=rect
        save("settings.json",self.cfg)
        self.changed();self.cancel_game()

    def cancel_game(self):
        self.game_bar.pack_forget()

    def launch(self):
        if self.cfg["project"]!=self.draft["project"]: raise ValueError("请先应用新的项目选择。")
        if self.game and gui.IsWindow(self.game):
            if gui.IsIconic(self.game): gui.ShowWindow(self.game,wc.SW_RESTORE)
            gui.SetForegroundWindow(self.game); return
        if not Path(self.cfg["project"]).is_file(): raise ValueError("请先选择 project.godot")
        if not ENGINE.is_file(): raise ValueError(f"未找到指定 Godot 4.3：{ENGINE}")
        project=Path(self.cfg["project"]).parent
        # The reference project already has a verified prepare/import launcher.
        if project.resolve()==PROJECT.parent.resolve():
            subprocess.Popen(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(project/"tools/start_game.ps1")],creationflags=subprocess.CREATE_NO_WINDOW)
        else: subprocess.Popen([str(ENGINE),"--path",str(project)])

    def shot(self):
        path=DATA/"game-window.bmp"; win.capture(self.game,path); os.startfile(path)

    def open_selected(self):
        if not self.list.selection(): return
        event=self.recent[int(self.list.selection()[0])]
        def worker():
            try: focus(event)
            except Exception as exc: self.results.put(str(exc))
        threading.Thread(target=worker,daemon=True).start()

    def delete_selected(self):
        selected=set(map(int,self.list.selection()))
        if not selected: return
        self.recent=[e for i,e in enumerate(self.recent) if i not in selected]
        save("recent.json",self.recent); self.refresh()

    def clear_history(self):
        if self.recent and messagebox.askyesno("清空通知历史","仅清除工作台记录，不删除会话。继续？",parent=self.root):
            self.recent=[]; save("recent.json",[]); self.refresh()

    def tray(self):
        # The tray HWND + its message pump live on a dedicated Python thread.
        # Running the WNDPROC inside Tk's pump re-enters Tcl and crashes the GIL.
        self.tray_q=queue.Queue()
        threading.Thread(target=self._tray_loop,daemon=True).start()

    def _tray_loop(self):
        import pythoncom
        pythoncom.CoInitialize()
        msg=wc.WM_USER+21
        def clicked(h,m,w,l):
            if l==wc.WM_LBUTTONUP:
                self.tray_q.put("show")
            elif l==wc.WM_RBUTTONUP:
                menu=gui.CreatePopupMenu()
                try:
                    gui.AppendMenu(menu,wc.MF_STRING,1,"打开AI工作台")
                    gui.AppendMenu(menu,wc.MF_STRING,2,"退出AI工作台")
                    try: gui.SetForegroundWindow(h)
                    except Exception: pass
                    x,y=gui.GetCursorPos()
                    action=gui.TrackPopupMenu(menu,wc.TPM_RIGHTBUTTON|wc.TPM_RETURNCMD,x,y,0,h,None)
                    if action==1: self.tray_q.put("show")
                    elif action==2: self.tray_q.put("quit")
                finally: gui.DestroyMenu(menu)
            return 0
        cls=gui.WNDCLASS(); cls.lpszClassName="LocalGameBenchTray"; cls.lpfnWndProc={msg:clicked}
        cls.hInstance=win32api.GetModuleHandle(None); atom=gui.RegisterClass(cls)
        h=gui.CreateWindow(atom,"GameWorkbenchTray",0,0,0,0,0,0,0,cls.hInstance,None)
        self.icon=(h,1)
        gui.Shell_NotifyIcon(gui.NIM_ADD,(h,1,gui.NIF_ICON|gui.NIF_MESSAGE|gui.NIF_TIP,msg,
             gui.LoadIcon(0,wc.IDI_APPLICATION),"AI工作台"))
        gui.PumpMessages()

    def show(self):
        self.root.deiconify(); self.root.lift()

    def _poll_game(self):
        import pythoncom
        pythoncom.CoInitialize()
        while True:
            try: self._found=win.game(self.cfg["project"])
            except Exception: self._found=0
            time.sleep(1.0)

    def tick(self):
        try:
            while not self.tray_q.empty():
                act=self.tray_q.get()
                if act=="show": self.show()
                elif act=="quit": self.root.destroy(); return
            if not self.results.empty(): messagebox.showinfo("AI工作台",self.results.get(),parent=self.root)
            found=self._found
            if found!=self.game:
                self.game=found
                if found: self.restore_game()
            for path in sorted(DATA.glob("notify-*.json")):
                e=read(path.name)
                if e: self.add_notice(e)
                path.unlink()
            self.pending=[p for p in self.pending if p.poll() is None]
            if (DATA/"show").exists(): (DATA/"show").unlink(); self.show()
            self.status.config(text="游戏运行中" if found else "等待游戏窗口")
        except Exception as e:
            with (DATA/"error.log").open("a",encoding="utf8") as f: f.write(traceback.format_exc()+"\n")
            self.status.config(text=str(e))
        self.root.after(750,self.tick)


def main():
    if sys.argv[1:]==["--install"]: install(); return
    if len(sys.argv)==3 and sys.argv[1]=="--open":
        if sys.argv[2].startswith("gamebench:notice/"):
            ticket=str(uuid.UUID(sys.argv[2].split("/",1)[1]));focus(read("route-"+ticket+".json"))
        else: raise ValueError("旧通知没有记录来源终端，无法准确定位。")
        return
    if sys.argv[1:]==["--capture"]:
        dst=DATA/"game-window.bmp"; win.capture(win.game(settings()["project"]),dst); print(dst); return
    if len(sys.argv)==4 and sys.argv[1]=="--click":
        win.click_client(win.game(settings()["project"]),int(sys.argv[2]),int(sys.argv[3])); return
    mutex=win32event.CreateMutex(None,False,"Local\\AI.GameWorkbench.Panel")
    if win32api.GetLastError()==183:
        if "--tray" not in sys.argv: (DATA/"show").touch()
        return
    root=tk.Tk()
    if "--tray" in sys.argv: root.withdraw()
    panel=Panel(root)
    try: root.mainloop()
    finally: gui.Shell_NotifyIcon(gui.NIM_DELETE,panel.icon); mutex.Close()


if __name__=="__main__":
    try: main()
    except Exception as error:
        (DATA/"error.log").write_text(traceback.format_exc(), encoding="utf8")
        if Path(sys.executable).stem.lower()=="pythonw": messagebox.showerror("AI工作台",str(error))
        else: raise
