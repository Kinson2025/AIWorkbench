"""Claude Code command hook: observes structured events; never makes permission decisions."""
import json
import os
import re
import sys
import time
import uuid
from pathlib import Path
from notifications import UUID, claude_kind
from routes import terminal_origin


def main():
    event=json.load(sys.stdin.buffer)
    sid=event.get("session_id","")
    if not re.fullmatch(UUID,sid): return
    origin=terminal_origin(os.environ)
    marker=str(uuid.uuid5(uuid.NAMESPACE_URL,sid+json.dumps(origin,sort_keys=True)))
    cwd=Path(event.get("cwd") or ".")
    label=cwd.name or "Claude Code"
    if event.get("hook_event_name")=="SessionStart":
        # Claude writes its session name to the live terminal tab. Preserve any
        # existing name and append a unique marker to distinguish same-project tabs.
        title=re.sub(r" \[GB:[0-9a-f-]+\]$","",event.get("session_title") or label)
        print(json.dumps({"hookSpecificOutput":{"hookEventName":"SessionStart",
                         "sessionTitle":f"{title} [GB:{marker}]"}}))
        return
    kind=claude_kind(event)
    if not kind: return
    folder=Path(os.environ["LOCALAPPDATA"])/"AI-GameWorkbench"
    folder.mkdir(exist_ok=True)
    token=uuid.uuid4().hex
    payload=dict(source="claude",id=sid,kind=kind,title=label,time=time.time_ns()//1000000,origin=origin,marker=marker)
    tmp=folder/(token+".tmp")
    tmp.write_text(json.dumps(payload,ensure_ascii=False),encoding="utf8")
    tmp.replace(folder/("notify-"+token+".json"))


if __name__=="__main__": main()
