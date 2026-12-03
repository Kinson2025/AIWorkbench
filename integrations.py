import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import winreg

ROOT=Path(__file__).resolve().parent
FROZEN=getattr(sys,"frozen",False)
RUN_KEY=r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME="Local.AIWorkbench"


def self_cmd(*extra):
    """Command line that re-invokes this app (exe when frozen, pythonw otherwise)."""
    if FROZEN: return [sys.executable,*extra]
    return [str(Path(sys.executable).with_name("pythonw.exe")),str(ROOT/"workbench.py"),*extra]


def hook_cmd():
    if FROZEN: return {"type":"command","command":sys.executable,"args":["--claude-hook"],"timeout":5}
    return {"type":"command","command":str(Path(sys.executable).with_name("python.exe")),
            "args":[str(ROOT/"claude_hook.py")],"timeout":5}


def starts_at_login():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as key:
            return bool(winreg.QueryValueEx(key,RUN_NAME)[0])
    except FileNotFoundError: return False


def set_autostart(value):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,RUN_KEY) as key:
        if value:
            cmd=subprocess.list2cmdline(self_cmd("--tray"))
            winreg.SetValueEx(key,RUN_NAME,0,winreg.REG_SZ,cmd)
        else:
            try: winreg.DeleteValue(key,RUN_NAME)
            except FileNotFoundError: pass


def install_hooks():
    settings=Path(os.environ.get("CLAUDE_CONFIG_DIR",Path.home()/".claude"))/"settings.json"
    settings.parent.mkdir(parents=True,exist_ok=True)
    obj=json.loads(settings.read_text(encoding="utf-8-sig")) if settings.exists() else {}
    groups=obj.setdefault("hooks",{})
    hook=hook_cmd()
    changed=False
    for event,matcher in [("SessionStart","startup|resume|fork|clear"),("Stop",None),("StopFailure",None),
                           ("PreToolUse","AskUserQuestion"),("PermissionRequest",None),("Elicitation",None)]:
        rows=groups.setdefault(event,[])
        entry={"hooks":[hook]}
        if matcher: entry["matcher"]=matcher
        if entry not in rows: rows.append(entry); changed=True
    if changed:
        backup=settings.with_name("settings.before-aiworkbench.json")
        if settings.exists() and not backup.exists(): shutil.copy2(settings,backup)
        tmp=settings.with_suffix(".aiworkbench.tmp")
        tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        tmp.replace(settings)


def remove_hooks():
    settings=Path(os.environ.get("CLAUDE_CONFIG_DIR",Path.home()/".claude"))/"settings.json"
    if not settings.exists(): return
    obj=json.loads(settings.read_text(encoding="utf-8-sig"))
    groups=obj.get("hooks")
    if not isinstance(groups,dict): return
    def ours(h):
        blob=json.dumps(h)
        return "claude_hook.py" in blob or "--claude-hook" in blob
    changed=False
    for ev in list(groups):
        kept=[]
        for entry in groups[ev]:
            hs=[h for h in entry.get("hooks",[]) if not ours(h)]
            if len(hs)!=len(entry.get("hooks",[])): changed=True
            if hs: kept.append({**entry,"hooks":hs})
        if kept: groups[ev]=kept
        else: groups.pop(ev,None)
    if changed:
        tmp=settings.with_suffix(".aiworkbench.tmp")
        tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
        tmp.replace(settings)
