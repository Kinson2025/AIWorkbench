"""Stable-identity window registry: match rules and auto-apply scheduling (pure)."""


def matches(entry, info):
    exe = entry.get("exe") or ""
    if exe and (info.get("exe") or "").lower() != exe.lower():
        return False
    cls = entry.get("cls") or ""
    if cls and info.get("cls") != cls:
        return False
    title = entry.get("title") or ""
    if title and title not in (info.get("title") or ""):
        return False
    return bool(exe or cls or title)


def due(entries, infos, applied):
    """(entry, hwnd) pairs whose saved layout should be applied once now."""
    out = []
    for e in entries:
        if not e.get("auto") or not e.get("layout"):
            continue
        for i in infos:
            if i["hwnd"] in applied:
                continue
            if matches(e, i):
                out.append((e, i["hwnd"]))
    return out
