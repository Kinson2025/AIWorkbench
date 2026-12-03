import re

SOURCES = {"opencode":"OpenCode", "claude":"Claude Code"}
KINDS = {"done":"本轮完成", "permission":"等待授权", "question":"等待回答", "error":"出错停止"}
UUID = r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"


def eligible(kind):
    return kind in KINDS


def enabled(cfg, source):
    return source in SOURCES and cfg.get("notify_sources", {}).get(source, True)


def claude_link(sid):
    if not re.fullmatch(UUID,sid): raise ValueError("Claude 会话 ID 无效")
    return "aiworkbench:claude/"+sid


def claude_id(link):
    match=re.fullmatch("aiworkbench:claude/("+UUID+")",link)
    return match[1] if match else None


def claude_kind(event):
    name=event.get("hook_event_name")
    if name in ("Stop","StopFailure"):
        if event.get("agent_id"): return None
        return "done" if name=="Stop" else "error"
    if name=="PreToolUse" and event.get("tool_name")=="AskUserQuestion": return "question"
    if name=="PermissionRequest" and event.get("tool_name")!="AskUserQuestion": return "permission"
    if name=="Elicitation": return "question"
    return None
