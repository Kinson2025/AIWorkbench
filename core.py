"""Pure layout and notification identifiers."""
import re


def normalized(rect, work):
    x, y, right, bottom = work
    return [(rect[i] - (x, y)[i % 2]) / (right-x, bottom-y)[i % 2] for i in range(4)]


def position(box, work):
    x, y, right, bottom = work
    return tuple(round((x, y)[i % 2] + v * (right-x, bottom-y)[i % 2]) for i, v in enumerate(box))


def session_link(session):
    if not re.fullmatch(r"ses_[A-Za-z0-9_-]{1,128}", session):
        raise ValueError("Invalid session ID")
    return "aiworkbench:open/" + session


def parse_link(link):
    m = re.fullmatch(r"aiworkbench:open/(ses_[A-Za-z0-9_-]{1,128})", link)
    return m.group(1) if m else None


KIND_TEXT = {
    "done": "本轮已完成，点击返回会话",
    "permission": "等待你的授权，点击去处理",
    "question": "AI 在等你回答，点击去作答",
    "error": "本轮出错已停止，点击查看",
    "retry": "模型重试中（可能限流），点击查看",
    "subagent": "子任务已完成，点击查看结果",
}


def notify_text(kind, title):
    """Toast body + sound choice for one notification kind."""
    if kind not in KIND_TEXT:
        raise ValueError(f"Unknown kind: {kind}")
    return {"message": f"{title} · {KIND_TEXT[kind]}", "silent": False}


def pending_key(entry):
    """Identity of one pending request; the same ask notifies only once."""
    return f"{entry['id']}@{entry['kind']}@{entry['time']}"
