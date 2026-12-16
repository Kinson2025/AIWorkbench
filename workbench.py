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
import sound
import skills
from routes import activate,terminal_rect
from integrations import install_hooks, starts_at_login, set_autostart, remove_hooks
from notifications import SOURCES, KINDS, eligible, enabled

ROOT = Path(__file__).resolve().parent
FROZEN = getattr(sys,"frozen",False)
BASE = Path(sys.executable).resolve().parent if FROZEN else ROOT
DATA = Path(os.environ["LOCALAPPDATA"]) / "AIWorkbench"
DATA.mkdir(exist_ok=True)
PLUGIN = Path(os.getenv("XDG_CONFIG_HOME", Path.home()/".config"))/"opencode/plugins/aiworkbench/tui.ts"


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
    return dict(terminal=h, low=low, high=high, sound=True)


def install():
    # Native toast activation is scoped to HKCU; never touch system-wide handlers.
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    command = f'"{sys.executable}" --open "%1"' if FROZEN else f'"{pythonw}" "{Path(__file__).resolve()}" --open "%1"'
    for key, values in {
        r"Software\Classes\aiworkbench":{"":"URL:AI Workbench","URL Protocol":""},
        r"Software\Classes\aiworkbench\shell\open\command":{"":command},
        r"Software\Classes\AppUserModelId\Local.AIWorkbench":{"DisplayName":"AI Workbench"},
    }.items():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key) as k:
            for name,val in values.items(): winreg.SetValueEx(k,name,0,winreg.REG_SZ,val)
    PLUGIN.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(ROOT/"bridge/tui.ts",PLUGIN)
    install_hooks()
    cfg=settings(); save("settings.json",cfg)


def _delkey(path):
    try: k=winreg.OpenKey(winreg.HKEY_CURRENT_USER,path)
    except OSError: return
    names=[]; i=0
    while True:
        try: names.append(winreg.EnumKey(k,i)); i+=1
        except OSError: break
    k.Close()
    for n in names: _delkey(path+"\\"+n)
    try: winreg.DeleteKey(winreg.HKEY_CURRENT_USER,path)
    except OSError: pass


def uninstall():
    # Reverse install(): HKCU only, never touch system-wide handlers or user data.
    set_autostart(False)
    remove_hooks()
    _delkey(r"Software\Classes\aiworkbench")
    _delkey(r"Software\Classes\AppUserModelId\Local.AIWorkbench")
    try: shutil.rmtree(PLUGIN.parent)
    except OSError: pass


def notify(event, sound_path):
    text = notify_text(event.get("kind","done"), str(event.get("title",""))[:140])
    source=event.get("source","opencode")
    env = {**os.environ, "AIWB_SOURCE":SOURCES[source],
           "AIWB_LINK":"aiworkbench:notice/"+event["ticket"],
           "AIWB_MESSAGE":text["message"],
           "AIWB_SILENT":"1"}   # toast stays silent; we play the custom chime below
    proc = subprocess.Popen(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File",str(ROOT/"toast.ps1")],
                            env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    if sound_path:
        try:
            import winsound
            winsound.PlaySound(os.fspath(sound_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception: pass
    return proc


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
        self.recent=read("recent.json",[]); self.pending=[]
        self.results=queue.SimpleQueue(); self.tray_q=queue.Queue()
        self.draft=deepcopy(self.cfg); self.saved_login=starts_at_login()
        self._colw=self.cfg.get("colw",{})
        if "windows" not in self.cfg:
            self.cfg["windows"]=[]; self.draft["windows"]=[]
            save("settings.json",self.cfg)
        changed=False
        for e in self.cfg.get("windows",[]):
            if not e.get("launch"):
                e["launch"]=[e["exe"]] if e.get("exe") else []
                changed=True
        if changed:
            self.draft["windows"]=deepcopy(self.cfg["windows"]); save("settings.json",self.cfg)
        threading.Thread(target=self._poll_windows,daemon=True).start()
        root.title("AI Workbench"); root.minsize(590,460); root.geometry(self._restore_geom())
        # Match the app's default font (same as labels/headings) but derive row height
        # and column widths from its real metrics so rows don't overlap on any DPI.
        import tkinter.font as tkfont
        _f=tkfont.nametofont("TkDefaultFont")
        self._rh=_f.metrics("linespace")+8
        self._cw=lambda t,e=24: _f.measure(t)+e
        st=ttk.Style()
        st.configure("Treeview", rowheight=self._rh)
        root.protocol("WM_DELETE_WINDOW",self.cancel)
        outer=ttk.Frame(root,padding=12);outer.pack(fill="both",expand=True)
        footer=ttk.Frame(outer);footer.pack(side="bottom",fill="x",pady=(10,0))
        self.apply_btn=ttk.Button(footer,text="应用",command=lambda:self.guard(self.persist))
        self.apply_btn.pack(side="right")
        ttk.Button(footer,text="取消",command=self.cancel).pack(side="right",padx=6)
        ttk.Button(footer,text="确定",command=lambda:self.guard(self.ok)).pack(side="right")
        self.tabs=ttk.Notebook(outer);self.tabs.pack(fill="both",expand=True)
        frame,project,skills_page,settings_page=[ttk.Frame(self.tabs,padding=12) for _ in range(4)]
        for page,name in zip((frame,project,skills_page,settings_page),("终端","工具","Skills","设置")): self.tabs.add(page,text=name)
        self._build_skills(skills_page)
        pg=ttk.LabelFrame(project,text="工具",padding=10);pg.pack(fill="x")
        a=ttk.Frame(pg); a.pack(anchor="w")
        self.button(a,"截取窗口",self.shot)
        self.status=ttk.Label(project);self.status.pack(side="bottom",anchor="w")
        wl=ttk.LabelFrame(project,text="窗口布局",padding=10);wl.pack(fill="both",expand=True,pady=10)
        self.wlist=ttk.Treeview(wl,columns=("name","match","auto"),show="headings",height=5,selectmode="browse")
        for key,label,width in zip(self.wlist["columns"],("名称","匹配","自动"),(self._cw("名称"),260,self._cw("自动"))):
            self.wlist.heading(key,text=label);self.wlist.column(key,width=width,minwidth=40,stretch=key=="match")
        self._apply_colw(self.wlist,"wlist")
        wb=ttk.Frame(wl);wb.pack(side="bottom",anchor="w",pady=4)
        self.wlist.pack(side="top",fill="both",expand=True)
        self.wlist.bind("<<TreeviewSelect>>",self.on_wselect)
        self.wlist.bind("<Double-Button-1>",self.on_wdouble)
        self.wlist.bind("<Button-3>",self.on_wright)
        self.button(wb,"新增",self.add_window)
        self.button(wb,"设置布局",self.set_layout)
        self.button(wb,"应用布局",self.apply_layout)
        self.button(wb,"删除",self.del_window)
        self.auto_var=tk.BooleanVar()
        ttk.Checkbutton(wb,text="自动套用",variable=self.auto_var,command=self.toggle_auto).pack(side="left",padx=8)
        self.proj_bar=ttk.Frame(project,padding=6);self.proj_bar.pack_forget()
        self.proj_label=ttk.Label(self.proj_bar,wraplength=470);self.proj_label.pack(side="left",fill="x",expand=True)
        ttk.Button(self.proj_bar,text="确认",command=lambda:self.guard(self.confirm_proj)).pack(side="right")
        ttk.Button(self.proj_bar,text="取消",command=self.cancel_proj).pack(side="right",padx=4)
        group=ttk.LabelFrame(frame,text="通知"); group.pack(fill="x",pady=8)
        self.switches={}
        for i,(source,name) in enumerate(SOURCES.items()):
            v=tk.BooleanVar(value=enabled(self.cfg,source)); self.switches[source]=v
            ttk.Label(group,text=name,width=16).grid(row=i,column=0,sticky="w",padx=8)
            ttk.Checkbutton(group,text="开启通知",variable=v,command=self.changed).grid(row=i,column=1,sticky="w")
        self.login=tk.BooleanVar(value=self.saved_login)
        ttk.Checkbutton(settings_page,text="开机自启（登录后隐藏到托盘）",variable=self.login,command=self.changed).pack(anchor="w")
        snd=ttk.LabelFrame(settings_page,text="提示音",padding=8);snd.pack(fill="x",pady=10)
        self.sound=tk.BooleanVar(value=self.cfg.get("sound",True))
        ttk.Checkbutton(snd,text="播放提示音",variable=self.sound,command=self.changed).pack(anchor="w")
        row=ttk.Frame(snd);row.pack(fill="x",pady=(6,4))
        self.sound_pick=ttk.Combobox(row,width=12,state="readonly",values=list(sound.PRESETS)+["自定义…"])
        self.sound_pick.set(self.cfg.get("sound_kind", sound.DEFAULT) if not self.cfg.get("sound_file") else Path(self.cfg["sound_file"]).name)
        self.sound_pick.pack(side="left")
        self.sound_pick.bind("<<ComboboxSelected>>", self.on_sound_pick)
        self.button(row,"试听",self.preview_sound)
        ttk.Label(snd,text="下拉选内置铃声；选「自定义…」可指定自己的 wav。改完点应用/确定保存。",wraplength=430,foreground="#666").pack(anchor="w",pady=(4,0))
        layout=ttk.LabelFrame(frame,text="终端窗口布局",padding=6);layout.pack(fill="x")
        self.button(layout,"设置布局",self.manual_layout)
        self.button(layout,"应用布局",self.restore)
        self.term_auto=tk.BooleanVar(value=self.cfg.get("terminal_auto",True))
        ttk.Checkbutton(layout,text="自动套用",variable=self.term_auto,command=self.toggle_term_auto).pack(side="left",padx=8)
        self.manual_bar=ttk.Frame(frame,padding=6);self.manual_bar.pack(fill="x");self.manual_bar.pack_forget()
        self.manual_label=ttk.Label(self.manual_bar,wraplength=470);self.manual_label.pack(side="left",fill="x",expand=True)
        ttk.Button(self.manual_bar,text="确认",command=lambda:self.guard(self.confirm_manual)).pack(side="right")
        ttk.Button(self.manual_bar,text="取消",command=self.cancel_manual).pack(side="right",padx=4)
        history=ttk.LabelFrame(frame,text="通知历史 · 双击返回原会话",padding=6);history.pack(fill="both",expand=True,pady=(10,0))
        actions=ttk.Frame(history); actions.pack(side="bottom",anchor="w",pady=4)
        self.list=ttk.Treeview(history,columns=("time","source","kind","host","title"),show="headings",selectmode="extended",height=8)
        for key,label,width in zip(self.list["columns"],("时间","来源","状态","终端","项目 / 会话"),
                (self._cw("12-03 23:59:59"),self._cw("OpenCode"),self._cw("等待授权"),self._cw("Windows Terminal"),220)):
            self.list.heading(key,text=label);self.list.column(key,width=width,minwidth=50,stretch=key=="title")
        self._apply_colw(self.list,"history")
        bar=ttk.Scrollbar(history,orient="vertical",command=self.list.yview);bar.pack(side="right",fill="y")
        self.list.configure(yscrollcommand=bar.set);self.list.pack(fill="both",expand=True)
        self.list.tag_configure("alternate",background="#eef4fa")
        self.list.bind("<Double-Button-1>",lambda ev:self.guard(self.open_selected) if self.list.identify_row(ev.y) else None)
        self.list.bind("<Delete>",lambda _:self.guard(self.delete_selected))
        self.button(actions,"删除选中",self.delete_selected)
        self.button(actions,"清空历史",self.clear_history)
        self.refresh()
        self.changed()
        self._geomjob=None
        root.bind("<Configure>", self._on_configure)
        self.tray()
        self.tick()

    def _restore_geom(self):
        g=self.cfg.get("win") or "740x570+50+80"
        import re
        m=re.match(r"(\d+)x(\d+)([+-]\d+)([+-]\d+)", g)
        if not m: return "740x570+50+80"
        w,h=int(m[1]),int(m[2]); x,y=int(m[3]),int(m[4])
        vx=win32api.GetSystemMetrics(76); vy=win32api.GetSystemMetrics(77)
        vw=win32api.GetSystemMetrics(78); vh=win32api.GetSystemMetrics(79)
        if x<vx-40 or x>vx+vw-80 or y<vy-40 or y>vy+vh-80:  # off-screen -> keep size, reset pos
            return f"{w}x{h}+50+80"
        return f"{w}x{h}{m[3]}{m[4]}"

    def _on_configure(self, ev):
        if ev.widget is not self.root: return
        if self._geomjob: self.root.after_cancel(self._geomjob)
        self._geomjob=self.root.after(700, self._save_geom)

    def _save_geom(self):
        self._geomjob=None
        try:
            if self.root.state() in ("withdrawn","iconic"): return
            self.cfg["win"]=self.root.geometry()
            self.draft["win"]=self.cfg["win"]
            save("settings.json", self.cfg)
        except Exception: pass

    def _apply_colw(self, tree, key):
        saved=self._colw.get(key,{})
        for col in tree["columns"]:
            if col in saved: tree.column(col, width=saved[col])

    def _sync_colw(self):
        # Persist user-dragged widths for non-stretch columns; skip stretch columns
        # (they follow window size) to avoid feedback loops.
        changed=False
        for tree,key in ((self.list,"history"),(self.wlist,"wlist"),(self.skills,"skills")):
            cur=self._colw.setdefault(key,{})
            for col in tree["columns"]:
                if tree.column(col,"stretch"): continue
                w=tree.column(col,"width")
                if cur.get(col)!=w: cur[col]=w; changed=True
        if changed:
            self.cfg["colw"]=self._colw; self.draft["colw"]=self._colw; save("settings.json", self.cfg)

    def add_notice(self, e):
        if not eligible(e.get("kind","done")): return
        e=dict(e,time=e.get("time") or int(time.time()*1000),ticket=str(uuid.uuid4()))
        save("route-"+e["ticket"]+".json",e)
        if enabled(self.cfg,e.get("source","opencode")):
            path = sound.resolve(self.cfg, DATA) if self.cfg.get("sound",True) else None
            self.pending.append(notify(e, path))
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
        except Exception as e: messagebox.showerror("AI Workbench",str(e),parent=self.root)

    def button(self,frame,text,fn):
        ttk.Button(frame,text=text,command=lambda:self.guard(fn)).pack(side="left",padx=(0,5))

    def refresh(self):
        self.refresh_wlist()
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
        # win/colw are live state (kept current in cfg by _save_geom/_sync_colw);
        # merge them into the draft so saving settings never reverts them.
        for k in ("win","colw"):
            if k in self.cfg: self.draft[k]=self.cfg[k]
        save("settings.json",self.draft);self.cfg=deepcopy(self.draft)
        self.saved_login=self.login.get();self.changed()

    def changed(self):
        prefs={s:v.get() for s,v in self.switches.items()}
        if "notify_sources" in self.cfg or not all(prefs.values()): self.draft["notify_sources"]=prefs
        else: self.draft.pop("notify_sources",None)
        self.draft["sound"]=self.sound.get()
        self.apply_btn.configure(state="normal" if self.draft!=self.cfg or self.login.get()!=self.saved_login else "disabled")

    def on_sound_pick(self, _=None):
        v = self.sound_pick.get()
        if v == "自定义…":
            p = filedialog.askopenfilename(parent=self.root, filetypes=[("WAV 声音","*.wav"),("所有文件","*.*")])
            if p:
                self.draft["sound_file"] = p
                self.draft.pop("sound_kind", None)
                self.sound_pick.set(Path(p).name)
            else:
                self.sound_pick.set(self.draft.get("sound_kind", sound.DEFAULT))
        elif v in sound.PRESETS:
            self.draft["sound_kind"] = v
            self.draft.pop("sound_file", None)
        self.changed()

    def preview_sound(self):
        try:
            import winsound
            winsound.PlaySound(os.fspath(sound.resolve(self.draft, DATA)), winsound.SND_FILENAME | winsound.SND_ASYNC)
        except Exception as e:
            messagebox.showerror("AI Workbench", str(e), parent=self.root)

    def ok(self):
        self._save_geom(); self.persist();self.root.withdraw()

    def cancel(self):
        self._save_geom(); self.draft=deepcopy(self.cfg)
        for s,v in self.switches.items(): v.set(enabled(self.cfg,s))
        self.sound.set(self.cfg.get("sound",True))
        self.sound_pick.set(self.cfg.get("sound_kind", sound.DEFAULT) if not self.cfg.get("sound_file") else Path(self.cfg["sound_file"]).name)
        self.login.set(self.saved_login);self.changed();self.refresh();self.root.withdraw()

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

    def toggle_term_auto(self):
        self.cfg["terminal_auto"]=self.term_auto.get()
        self.draft["terminal_auto"]=self.term_auto.get()
        save("settings.json",self.cfg)

    # ---- generic window registry (工具 page) ----
    def entries(self): return self.cfg.setdefault("windows",[])

    def refresh_wlist(self):
        sel=self.wlist.selection()
        self.wlist.delete(*self.wlist.get_children())
        for i,e in enumerate(self.entries()):
            m=" / ".join(x for x in (Path(e["exe"]).name if e.get("exe") else "",e.get("cls",""),e.get("title","")) if x)
            self.wlist.insert("","end",iid=str(i),values=(e.get("name",""),m,"是" if e.get("auto") else "否"))
        if sel and sel[0] in self.wlist.get_children(): self.wlist.selection_set(sel[0])

    def sel_entry(self):
        s=self.wlist.selection()
        return self.entries()[int(s[0])] if s else None

    def on_wselect(self,_=None):
        e=self.sel_entry(); self.auto_var.set(bool(e and e.get("auto")))

    def save_windows(self):
        self.draft["windows"]=deepcopy(self.cfg["windows"])
        save("settings.json",self.cfg); self.refresh_wlist()

    def _window_picker(self,on_pick,title,allow_launch=False):
        dlg=tk.Toplevel(self.root);dlg.title(title);dlg.transient(self.root)
        box=ttk.Frame(dlg);box.pack(fill="both",expand=True)
        def rebuild():
            for w in box.winfo_children(): w.destroy()
            for i in win.all_windows():
                if i["cls"] in ("TkTopLevel","LocalAIWorkbenchTray"): continue
                def pick(i=i):
                    dlg.destroy(); on_pick(i)
                ttk.Button(box,text=i["title"] or i["cls"],command=pick).pack(fill="x",padx=8,pady=2)
        rebuild()
        if allow_launch:
            def launch():
                p=filedialog.askopenfilename(parent=dlg,filetypes=[("所有文件","*.*")])
                if not p: return
                if p.lower().endswith(".exe"): subprocess.Popen([p])
                else: subprocess.Popen(["explorer.exe",os.path.normpath(p)])
                dlg.after(1200,rebuild)
            ttk.Button(dlg,text="启动…",command=launch).pack(pady=4)
        ttk.Button(dlg,text="取消",command=dlg.destroy).pack()
        dlg.update_idletasks()
        w,h=dlg.winfo_reqwidth(),dlg.winfo_reqheight()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-w)//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-h)//2
        dlg.geometry("+%d+%d"%(max(0,x),max(0,y))); dlg.grab_set()

    def add_window(self):
        def create(i):
            e=dict(id=uuid.uuid4().hex,name=i["title"] or i["cls"],exe=i["exe"],cls=i["cls"],
                   title=i["title"],layout=None,auto=True,launch=[i["exe"]] if i.get("exe") else [])
            self.entries().append(e); self.save_windows()
            self.wlist.selection_set(str(len(self.entries())-1)); self.on_wselect()
        self._window_picker(create,"新增窗口",allow_launch=True)

    def set_layout(self):
        e=self.sel_entry()
        if not e: raise ValueError("请先在列表选择一条窗口。")
        hs=win.match(e)
        if not hs: raise ValueError("「%s」当前未打开，请先打开它。"%e["name"])
        self._proj_hwnd=hs[0]
        self.proj_label.config(text="把「%s」拖到想要的位置，然后点「确认」。"%e["name"])
        self.proj_bar.pack(side="bottom",fill="x")

    def confirm_proj(self):
        h=getattr(self,"_proj_hwnd",0); e=self.sel_entry()
        if not e or not h or not gui.IsWindow(h) or gui.IsIconic(h):
            raise ValueError("窗口已关闭或最小化，请重新设置。")
        e["layout"]=normalized(gui.GetWindowRect(h),win.workarea(h))
        self.save_windows(); self.cancel_proj()

    def cancel_proj(self):
        self._proj_hwnd=0; self.proj_bar.pack_forget()

    def apply_layout(self):
        e=self.sel_entry()
        if not e: raise ValueError("请先在列表选择一条窗口。")
        if not e.get("layout"): raise ValueError("该窗口尚未设置布局。")
        hs=win.match(e)
        if not hs: raise ValueError("「%s」当前未打开。"%e["name"])
        for h in hs:
            if not gui.IsIconic(h): win.move(h,position(e["layout"],win.workarea(h)))

    def del_window(self):
        s=self.wlist.selection()
        if not s: return
        del self.entries()[int(s[0])]; self.save_windows()

    def toggle_auto(self):
        e=self.sel_entry()
        if e: e["auto"]=self.auto_var.get(); self.save_windows()

    def on_wdouble(self,ev):
        row=self.wlist.identify_row(ev.y)
        if row: self.wlist.selection_set(row)
        self.guard(self.launch_entry)

    def on_wright(self,ev):
        row=self.wlist.identify_row(ev.y)
        if not row: return
        self.wlist.selection_set(row); self.on_wselect()
        menu=gui.CreatePopupMenu()
        try:
            gui.AppendMenu(menu,wc.MF_STRING,1,"启动 / 显示")
            gui.AppendMenu(menu,wc.MF_STRING,2,"修改启动路径…")
            gui.AppendMenu(menu,wc.MF_STRING,3,"删除")
            x,y=gui.GetCursorPos()
            act=gui.TrackPopupMenu(menu,wc.TPM_RIGHTBUTTON|wc.TPM_RETURNCMD,x,y,0,self.root.winfo_id(),None)
        finally:
            gui.DestroyMenu(menu)
        if act==1: self.guard(self.launch_entry)
        elif act==2: self.guard(self.edit_launch)
        elif act==3: self.guard(self.del_window)

    def launch_entry(self):
        e=self.sel_entry()
        if not e: raise ValueError("请先在列表选择一条窗口。")
        hs=win.match(e)
        if hs:
            h=hs[0]
            if gui.IsIconic(h): gui.ShowWindow(h,wc.SW_RESTORE)
            gui.SetForegroundWindow(h); return
        argv=e.get("launch") or []
        if not argv: raise ValueError("该条目没有启动路径，请右键「修改启动路径」。")
        if Path(argv[0]).name.lower()=="explorer.exe" and len(argv)>1:
            argv=[argv[0],os.path.normpath(argv[1])]+argv[2:]
        subprocess.Popen(argv)

    def edit_launch(self):
        e=self.sel_entry()
        if not e: raise ValueError("请先在列表选择一条窗口。")
        dlg=tk.Toplevel(self.root);dlg.title("修改启动路径");dlg.transient(self.root)
        ttk.Label(dlg,text="完整启动命令（含参数）。选 exe 直接运行；选其它文件或文件夹按系统默认方式打开。",wraplength=420).pack(padx=8,pady=6)
        var=tk.StringVar(value=subprocess.list2cmdline(e.get("launch") or []))
        ent=ttk.Entry(dlg,textvariable=var,width=60);ent.pack(fill="x",padx=8)
        def set_target(p):
            p=os.path.normpath(p)
            argv=win.split_cmd(var.get()) or []
            argv=[p]+argv[1:] if p.lower().endswith(".exe") else ["explorer.exe",p]
            var.set(subprocess.list2cmdline(argv))
        def browse_file():
            p=filedialog.askopenfilename(parent=dlg,filetypes=[("所有文件","*.*")])
            if p: set_target(p)
        def browse_dir():
            p=filedialog.askdirectory(parent=dlg)
            if p: set_target(p)
        def save_cmd():
            argv=win.split_cmd(var.get())
            if not argv: raise ValueError("启动命令为空。")
            e["launch"]=argv; self.save_windows(); dlg.destroy()
        row=ttk.Frame(dlg);row.pack(pady=6)
        ttk.Button(row,text="浏览文件…",command=browse_file).pack(side="left",padx=4)
        ttk.Button(row,text="浏览文件夹…",command=browse_dir).pack(side="left",padx=4)
        ttk.Button(row,text="保存",command=lambda:self.guard(save_cmd)).pack(side="left",padx=4)
        ttk.Button(row,text="取消",command=dlg.destroy).pack(side="left",padx=4)
        dlg.update_idletasks()
        w,h=dlg.winfo_reqwidth(),dlg.winfo_reqheight()
        x=self.root.winfo_rootx()+(self.root.winfo_width()-w)//2
        y=self.root.winfo_rooty()+(self.root.winfo_height()-h)//2
        dlg.geometry("+%d+%d"%(max(0,x),max(0,y))); dlg.grab_set()

    def shot(self):
        e=self.sel_entry(); hs=win.match(e) if e else []
        if hs:
            path=DATA/"window.bmp"; win.capture(hs[0],path); os.startfile(path); return
        def cap(i):
            path=DATA/"window.bmp"; win.capture(i["hwnd"],path); os.startfile(path)
        self._window_picker(cap,"选择要截图的窗口")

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

    # ---- skills (Skills page) ----
    def _build_skills(self, page):
        self.skill_q=queue.SimpleQueue()
        self.skill_rows=[]; self.skill_view=[]
        self._skill_lock=threading.Lock()
        self._skill_busy=False; self._skill_loaded=False
        loc=ttk.Frame(page);loc.pack(side="top",fill="x")
        ttk.Label(loc,text="位置").pack(side="left")
        self.skill_dir_var=tk.StringVar()
        ttk.Entry(loc,textvariable=self.skill_dir_var).pack(side="left",fill="x",expand=True,padx=6)
        self.button(loc,"浏览…",self.skill_browse)
        ttk.Label(page,wraplength=540,foreground="#666",
            text="禁用=模型看不见且拒绝加载；恢复默认=交回 OpenCode 自身规则；本页改动即时生效，不受底部「取消」影响。按住 Ctrl/Shift 可多选后批量启用/禁用/恢复。"
            ).pack(side="top",anchor="w",pady=(4,6))
        flt=ttk.Frame(page);flt.pack(side="top",fill="x",pady=(0,4))
        ttk.Label(flt,text="搜索").pack(side="left")
        self.skill_filter=tk.StringVar()
        self.skill_filter.trace_add("write",lambda *a:self._refresh_skill_table())
        ttk.Entry(flt,textvariable=self.skill_filter).pack(side="left",fill="x",expand=True,padx=6)
        self.skill_status=ttk.Label(page,foreground="#666");self.skill_status.pack(side="bottom",anchor="w")
        row=ttk.Frame(page);row.pack(side="bottom",anchor="w",pady=6)
        def sbtn(text,fn):
            b=ttk.Button(row,text=text,command=lambda:self.guard(fn));b.pack(side="left",padx=(0,5));return b
        self.skill_enable_btn=sbtn("启用",lambda:self.skill_toggle("allow"))
        self.skill_disable_btn=sbtn("禁用",lambda:self.skill_toggle("deny"))
        self.skill_reset_btn=sbtn("恢复默认",lambda:self.skill_toggle(None))
        self.skill_open_btn=sbtn("打开 SKILL.md",self.skill_open_md)
        self.skill_reveal_btn=sbtn("在资源管理器中显示",self.skill_reveal)
        self.button(row,"刷新",self.skill_refresh)
        box=ttk.Frame(page);box.pack(side="top",fill="both",expand=True)
        self.skills=ttk.Treeview(box,columns=("id","name","status","source","scope","desc"),show="headings",height=9,selectmode="extended")
        for key,label,width in zip(self.skills["columns"],("ID","名称","状态","来源","作用域","描述"),
                (self._cw("subagent-driven"),self._cw("名称"),self._cw("已禁用"),self._cw("用户全局"),self._cw("作用"),220)):
            self.skills.heading(key,text=label);self.skills.column(key,width=width,minwidth=48,stretch=key=="desc")
        self._apply_colw(self.skills,"skills")
        sb=ttk.Scrollbar(box,orient="vertical",command=self.skills.yview);sb.pack(side="right",fill="y")
        self.skills.configure(yscrollcommand=sb.set);self.skills.pack(side="left",fill="both",expand=True)
        self.skills.tag_configure("alternate",background="#eef4fa")
        self.skills.bind("<<TreeviewSelect>>",self.on_skill_select)
        self.skills.bind("<Double-Button-1>",self.on_skill_double)
        self.tabs.bind("<<NotebookTabChanged>>",self._on_tab_changed)

    def _skill_buttons(self,state):
        for b in (self.skill_enable_btn,self.skill_disable_btn,self.skill_reset_btn): b.configure(state=state)
        self.on_skill_select()

    def _read_config_text(self):
        try:
            with open(skills.config_path(),encoding="utf-8",newline="") as f: return f.read()
        except OSError: return ""

    def _on_tab_changed(self,_=None):
        try:
            if self.tabs.tab(self.tabs.select(),"text")=="Skills" and not self._skill_loaded:
                self.skill_refresh()
        except Exception: pass

    def skill_browse(self):
        p=filedialog.askdirectory(parent=self.root)
        if p: self.skill_dir_var.set(os.path.normpath(p)); self.skill_refresh()

    def skill_refresh(self):
        if self._skill_busy: return
        self._skill_busy=True
        self.skill_status.config(text="正在读取 OpenCode 服务…")
        directory=self.skill_dir_var.get().strip() or None
        def worker():
            try:
                raw=skills.fetch_skills(directory)
                text=self._read_config_text()
                rows=skills.build_rows(raw,skills.load_cfg_dirs(text,directory),text)
                self.skill_q.put(("ok",rows))
            except Exception as e:
                self.skill_q.put(("err",str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def _apply_skill_msg(self,msg):
        if msg[0]=="ok":
            self.skill_rows=msg[1]; self._skill_busy=False; self._skill_loaded=True
            self._skill_buttons("normal"); self._refresh_skill_table()
        else:
            self.skill_rows=[]; self._skill_busy=False
            self._refresh_skill_table(); self._skill_buttons("disabled")
            self.skill_status.config(text=msg[1])

    def _refresh_skill_table(self):
        self.skills.delete(*self.skills.get_children())
        flt=self.skill_filter.get().strip().lower()
        self.skill_view=[r for r in self.skill_rows if not flt or flt in (r["id"]+" "+r["name"]+" "+r["desc"]).lower()]
        for i,r in enumerate(self.skill_view):
            self.skills.insert("","end",iid=str(i),values=(r["id"],r["name"],r["status"],r["source"],r["scope"],r["desc"]),tags=("alternate",) if i%2 else ())
        dis=sum(1 for r in self.skill_rows if r["status"].startswith("已禁用"))
        hid=sum(1 for r in self.skill_rows if r["status"].startswith("已隐藏"))
        self.skill_status.config(text="共 %d 条 · 禁用 %d · 隐藏 %d · 刷新 %s"%(len(self.skill_rows),dis,hid,time.strftime("%H:%M:%S")))
        self.on_skill_select()

    def _skill_selected(self):
        s=self.skills.selection()
        return self.skill_view[int(s[0])] if s else None

    def _skill_selected_rows(self):
        return [self.skill_view[int(i)] for i in self.skills.selection() if int(i)<len(self.skill_view)]

    def on_skill_select(self,_=None):
        rows=self._skill_selected_rows()
        one=rows[0] if len(rows)==1 else None
        ok=bool(one) and one["path"] and not one["path"].startswith("skill://")
        st="normal" if ok else "disabled"
        self.skill_open_btn.configure(state=st); self.skill_reveal_btn.configure(state=st)

    def on_skill_double(self,ev):
        row=self.skills.identify_row(ev.y)
        if row: self.skills.selection_set(row)
        self.guard(self.skill_open_md)

    def skill_open_md(self):
        r=self._skill_selected()
        if not r: raise ValueError("请先选择一个 skill。")
        p=r["path"]
        if not p or p.startswith("skill://"): raise ValueError("内置来源，没有本地 SKILL.md 可打开。")
        if not Path(p).is_file(): raise ValueError("文件不存在：%s"%p)
        os.startfile(p)

    def skill_reveal(self):
        r=self._skill_selected()
        if not r: raise ValueError("请先选择一个 skill。")
        p=r["path"]
        if not p or p.startswith("skill://"): raise ValueError("内置来源，没有本地文件。")
        subprocess.Popen(["explorer.exe","/select,",os.path.normpath(p)],creationflags=subprocess.CREATE_NO_WINDOW)

    def skill_toggle(self,effect):
        rows=self._skill_selected_rows()
        if not rows: raise ValueError("请先选择至少一个 skill。")
        path=skills.config_path(); text=self._read_config_text()
        if not text.strip(): raise ValueError("未找到或无法读取 OpenCode 全局配置：%s"%path)
        ops=[(r["id"],effect) for r in rows]
        new,diffs,changed=skills.apply_toggles(text,ops)
        if not changed:
            messagebox.showinfo("AI Workbench","所选 skill 均无需改动。",parent=self.root); return
        preview="\n".join("· "+d for _,_,d in diffs)
        if not messagebox.askyesno("确认修改全局配置","目标文件：%s\n\n将对 %d 个 skill 写入规则：\n\n%s\n\n确认写入？"%(path,len(diffs),preview),parent=self.root): return
        with self._skill_lock:
            text=self._read_config_text()
            new,diffs,changed=skills.apply_toggles(text,ops)
            if not changed: self._after_skill_change(); return
            backup=path.with_name(path.name+".before-aiworkbench.json")
            if path.exists() and not backup.exists(): shutil.copy2(path,backup)
            tmp=path.with_name(path.name+".aiworkbench.tmp")
            with open(tmp,"w",encoding="utf-8",newline="") as f: f.write(new)
            tmp.replace(path)
            expect=None if effect is None else effect
            after=self._read_config_text()
            if any(skills.managed_rule(after,sid)["effect"]!=expect for sid,_ in ops):
                with open(path,"w",encoding="utf-8",newline="") as f: f.write(text)
                raise ValueError("写入校验失败，已还原原配置。")
        skills.reload_opencode()
        self._after_skill_change()

    def _after_skill_change(self):
        self.root.after(1200,self.skill_refresh)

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
                    gui.AppendMenu(menu,wc.MF_STRING,1,"打开AI Workbench")
                    gui.AppendMenu(menu,wc.MF_STRING,2,"退出AI Workbench")
                    try: gui.SetForegroundWindow(h)
                    except Exception: pass
                    x,y=gui.GetCursorPos()
                    action=gui.TrackPopupMenu(menu,wc.TPM_RIGHTBUTTON|wc.TPM_RETURNCMD,x,y,0,h,None)
                    if action==1: self.tray_q.put("show")
                    elif action==2: self.tray_q.put("quit")
                finally: gui.DestroyMenu(menu)
            return 0
        cls=gui.WNDCLASS(); cls.lpszClassName="LocalAIWorkbenchTray"; cls.lpfnWndProc={msg:clicked}
        cls.hInstance=win32api.GetModuleHandle(None); atom=gui.RegisterClass(cls)
        h=gui.CreateWindow(atom,"AIWorkbenchTray",0,0,0,0,0,0,0,cls.hInstance,None)
        self.icon=(h,1)
        gui.Shell_NotifyIcon(gui.NIM_ADD,(h,1,gui.NIF_ICON|gui.NIF_MESSAGE|gui.NIF_TIP,msg,
             gui.LoadIcon(0,wc.IDI_APPLICATION),"AI Workbench"))
        gui.PumpMessages()

    def show(self):
        self.root.deiconify(); self.root.lift()

    def _poll_windows(self):
        import pythoncom, windowreg
        pythoncom.CoInitialize()
        applied=set()
        # Terminals already open at startup are left alone; auto-apply targets
        # windows that open afterwards (first appearance).
        applied_term=set(win.terminals())
        while True:
            try:
                infos=win.all_windows()
                live={i["hwnd"] for i in infos}
                applied &= live
                for e,h in windowreg.due(self.cfg.get("windows",[]),infos,applied):
                    if gui.IsIconic(h): continue
                    win.move(h,position(e["layout"],win.workarea(h)))
                    applied.add(h)
                applied_term &= live
                if self.cfg.get("terminal_auto",True) and self.cfg.get("terminal_layout"):
                    for h in win.terminals():
                        if h in applied_term or gui.IsIconic(h): continue
                        win.move(h,terminal_rect(self.cfg,win.workarea(h)))
                        applied_term.add(h)
            except Exception: pass
            time.sleep(1.0)

    def tick(self):
        try:
            while not self.tray_q.empty():
                act=self.tray_q.get()
                if act=="show": self.show()
                elif act=="quit": self._save_geom(); self.root.destroy(); return
            if not self.results.empty(): messagebox.showinfo("AI Workbench",self.results.get(),parent=self.root)
            while not self.skill_q.empty(): self._apply_skill_msg(self.skill_q.get())
            for path in sorted(DATA.glob("notify-*.json")):
                e=read(path.name)
                if e: self.add_notice(e)
                path.unlink()
            self.pending=[p for p in self.pending if p.poll() is None]
            if (DATA/"show").exists(): (DATA/"show").unlink(); self.show()
            self.status.config(text="已注册 %d 个窗口布局"%len(self.cfg.get("windows",[])))
            self._sync_colw()
        except Exception as e:
            with (DATA/"error.log").open("a",encoding="utf8") as f: f.write(traceback.format_exc()+"\n")
            self.status.config(text=str(e))
        self.root.after(750,self.tick)


def main():
    if sys.argv[1:]==["--claude-hook"]:
        import claude_hook; claude_hook.main(); return
    if sys.argv[1:]==["--install"]: install(); return
    if sys.argv[1:]==["--uninstall"]: uninstall(); return
    if len(sys.argv)==3 and sys.argv[1]=="--open":
        if sys.argv[2].startswith("aiworkbench:notice/"):
            ticket=str(uuid.UUID(sys.argv[2].split("/",1)[1]));focus(read("route-"+ticket+".json"))
        else: raise ValueError("旧通知没有记录来源终端，无法准确定位。")
        return
    if len(sys.argv)>1 and sys.argv[1]=="--capture":
        sub=sys.argv[2] if len(sys.argv)>2 else ""
        hs=win.by_title(sub) if sub else []
        if not hs: raise ValueError("用法：--capture <窗口标题关键字>")
        dst=DATA/"window.bmp"; win.capture(hs[0],dst); print(dst); return
    if len(sys.argv)>=4 and sys.argv[1]=="--click":
        sub=sys.argv[4] if len(sys.argv)>4 else ""
        hs=win.by_title(sub) if sub else []
        if not hs: raise ValueError("用法：--click X Y <窗口标题关键字>")
        win.click_client(hs[0],int(sys.argv[2]),int(sys.argv[3])); return
    mutex=win32event.CreateMutex(None,False,"Local\\AI.Workbench.Panel")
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
        if Path(sys.executable).stem.lower()=="pythonw": messagebox.showerror("AI Workbench",str(error))
        else: raise
