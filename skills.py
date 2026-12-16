"""Pure logic for the Skills tab: JSONC editing, source classification, frontmatter.
No tkinter here. All config reads/writes are byte-preserving (comments, order,
indentation, CRLF/LF, BOM) via minimal line edits, never a full json.dumps rewrite."""
import json
import os
import re
import subprocess
import time
from pathlib import Path

MARKER = "aiworkbench"
COMPAT = (".claude\\skills", ".agents\\skills")


def _mask(text):
    """Return a same-length copy with comment characters blanked to spaces.
    String contents and newlines are preserved so indices line up with the
    original text (used for structural scanning)."""
    out = list(text)
    i, n = 0, len(text)
    instr = False
    while i < n:
        c = text[i]
        if instr:
            if c == "\\":
                i += 2; continue
            if c == '"':
                instr = False
            i += 1; continue
        if c == '"':
            instr = True; i += 1; continue
        if c == "/" and i + 1 < n:
            if text[i + 1] == "/":
                j = i
                while j < n and text[j] != "\n":
                    out[j] = " "; j += 1
                i = j; continue
            if text[i + 1] == "*":
                j = i
                while j < n and not (text[j] == "*" and j + 1 < n and text[j + 1] == "/"):
                    if text[j] != "\n":
                        out[j] = " "
                    j += 1
                end = min(j + 2, n)
                for k in range(j, end):
                    if text[k] != "\n":
                        out[k] = " "
                i = end; continue
        i += 1
    return "".join(out)


def read_jsonc(text):
    """Parse JSONC (// and /* */ comments outside strings stripped) into a dict."""
    if text.startswith("\ufeff"):
        text = text[1:]
    return json.loads(_mask(text))


def _match_bracket(masked, open_i):
    depth = 0; i = open_i; n = len(masked); instr = False; esc = False
    while i < n:
        c = masked[i]
        if instr:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': instr = False
            i += 1; continue
        if c == '"': instr = True; i += 1; continue
        if c in "[{": depth += 1
        elif c in "]}":
            depth -= 1
            if depth == 0: return i
        i += 1
    return None


def _permissions_span(masked):
    """Return (open_i, close_i) of the top-level permissions array, or None."""
    for m in re.finditer(r'"permissions"\s*:', masked):
        j = m.end()
        while j < len(masked) and masked[j] in " \t\r\n":
            j += 1
        if j < len(masked) and masked[j] == "[":
            close = _match_bracket(masked, j)
            if close is not None:
                return (j, close)
    return None


def _root_close(masked):
    """Index of the closing brace of the top-level object."""
    start = masked.find("{")
    if start < 0:
        return None
    return _match_bracket(masked, start)


def _line_of(masked, idx):
    """(line_start, indent) for the physical line containing idx."""
    ls = masked.rfind("\n", 0, idx) + 1
    ws = ls
    while ws < len(masked) and masked[ws] in " \t":
        ws += 1
    return ls, masked[ls:ws]


def _detect_nl(text):
    return "\r\n" if "\r\n" in text else "\n"


def _managed_line_index(text, skill_id):
    """Return the physical line index of this tool's rule for skill_id, or None."""
    res = re.compile(r'"resource"\s*:\s*"' + re.escape(skill_id) + r'"')
    for i, line in enumerate(text.splitlines()):
        if MARKER in line and res.search(line):
            return i
    return None


def classify_source(path, cfg_dirs):
    """Infer a skill's origin from its path (the API gives no source field)."""
    if not path:
        return "MCP"
    if path.startswith("skill://"):
        return "内置"
    norm = path.replace("/", "\\").lower()
    for d in cfg_dirs.get("plugins", []) or []:
        dn = str(d).replace("/", "\\").lower().rstrip("\\")
        if dn and (dn + "\\") in norm:
            return "插件"
    for key in ("user_skills", "project_skills"):
        d = cfg_dirs.get(key)
        if d:
            dn = str(d).replace("/", "\\").lower().rstrip("\\")
            if norm.startswith(dn + "\\"):
                return "用户全局" if key == "user_skills" else "项目"
    for c in COMPAT:
        if c in norm:
            return "兼容目录"
    return "未知"


def _scalar(v):
    return v.strip().strip('"').strip("'").strip().lower()


def hidden_from_frontmatter(md_text):
    """True if SKILL.md frontmatter marks the skill as not auto-invocable."""
    if not md_text.startswith("---"):
        return False
    end = md_text.find("\n---", 3)
    if end < 0:
        return False
    fm = md_text[3:end]
    for line in fm.splitlines():
        m = re.match(r"\s*autoinvoke\s*:\s*(.+)$", line)
        if m and _scalar(m.group(1)) in ("false", "no", "0", "off"):
            return True
        m = re.match(r"\s*disable-model-invocation\s*:\s*(.+)$", line)
        if m and _scalar(m.group(1)) in ("true", "yes", "1", "on"):
            return True
    return False


def _count_resource_rules(text, skill_id):
    """How many skill rules in the parsed config target this resource id."""
    try:
        cfg = read_jsonc(text)
    except Exception:
        return 0
    perms = cfg.get("permissions")
    if not isinstance(perms, list):
        return 0
    return sum(1 for r in perms
               if isinstance(r, dict) and r.get("action") == "skill" and r.get("resource") == skill_id)


def managed_rule(text, skill_id):
    """This tool's managed effect for skill_id, plus whether an external
    rule for the same resource also exists (which may override ours)."""
    effect = None
    idx = _managed_line_index(text, skill_id)
    if idx is not None:
        line = text.splitlines()[idx]
        m = re.search(r'"effect"\s*:\s*"(\w+)"', line)
        effect = m.group(1) if m else None
    total = _count_resource_rules(text, skill_id)
    external = total - (1 if idx is not None else 0) > 0
    return {"effect": effect, "external": external}


def _rule_json(skill_id, effect):
    return '{"action": "skill", "resource": "%s", "effect": "%s"}' % (skill_id, effect)


def _first_member_indent(text, masked, openb):
    """Indentation of the first member after the opening brace, or '  '."""
    k = openb + 1
    while k < len(text) and text[k] in " \t\r\n":
        k += 1
    if k >= len(text) or masked[k] == "}":
        return "  "
    return _line_of(text, k)[1]


def _insert_rule(text, skill_id, effect):
    """Insert a managed rule as the first permissions element (or create the array
    as the first key so no existing line's bytes change)."""
    masked = _mask(text)
    nl = _detect_nl(text)
    rule = _rule_json(skill_id, effect)
    span = _permissions_span(masked)
    if span is None:
        openb = masked.find("{")
        if openb < 0:
            raise ValueError("配置不是合法的 JSON 对象。")
        ind = _first_member_indent(text, masked, openb)
        block = (nl + ind + '"permissions": [ // ' + MARKER + '-arr'
                 + nl + ind + "  " + rule + " // " + MARKER
                 + nl + ind + "],")
        return text[:openb + 1] + block + text[openb + 1:]
    open_i, close_i = span
    inner_masked = masked[open_i + 1:close_i]
    has_elements = inner_masked.strip() != ""
    if has_elements:
        first = open_i + 1
        while first < close_i and masked[first] in " \t\r\n":
            first += 1
        _, body = _line_of(text, first)
        return text[:first] + rule + ", // " + MARKER + nl + body + text[first:]
    perm_ls, perm_indent = _line_of(text, open_i)
    body = perm_indent + "  "
    new_inner = nl + body + rule + " // " + MARKER + nl + perm_indent
    return text[:open_i + 1] + new_inner + text[close_i:]


def _replace_effect(text, skill_id, effect):
    lines = text.splitlines(keepends=True)
    idx = _managed_line_index(text, skill_id)
    old = lines[idx]
    new = re.sub(r'("effect"\s*:\s*")\w+(")', r"\g<1>" + effect + r"\g<2>", old)
    if new == old:
        return text, False
    lines[idx] = new
    return "".join(lines), True


def _remove_rule(text, skill_id):
    lines = text.splitlines(keepends=True)
    idx = _managed_line_index(text, skill_id)
    del lines[idx]
    text = "".join(lines)
    masked = _mask(text)
    span = _permissions_span(masked)
    if span is None:
        return text
    open_i, close_i = span
    if masked[open_i + 1:close_i].strip() == "":
        line_start = text.rfind("\n", 0, open_i) + 1
        line_end = text.find("\n", open_i)
        if line_end < 0:
            line_end = len(text)
        arr_line = text[line_start:line_end]
        if MARKER + "-arr" in arr_line:
            end = close_i + 1
            if end < len(text) and text[end] == ",":
                end += 1
            if end < len(text) and text[end] in "\r":
                end += 1
            if end < len(text) and text[end] == "\n":
                end += 1
            return text[:line_start] + text[end:]
        # Not our array: collapse to [] only if truly empty (no elements, no comments).
        if text[open_i + 1:close_i].strip() == "":
            return text[:open_i + 1] + text[close_i:]
        return text
    # Array still has elements: drop a dangling trailing comma before ] if present.
    p = close_i - 1
    while p > open_i and masked[p] in " \t\r\n":
        p -= 1
    if masked[p] == ",":
        return text[:p] + text[p + 1:]
    return text


def plan_toggle(text, skill_id, effect):
    """Return (new_text, diff_description, changed). effect in {deny, allow, None}.
    None means remove this tool's managed rule (restore default)."""
    if text.strip():
        read_jsonc(text)  # validate; raises ValueError on malformed JSON
    idx = _managed_line_index(text, skill_id)
    current = None
    if idx is not None:
        m = re.search(r'"effect"\s*:\s*"(\w+)"', text.splitlines()[idx])
        current = m.group(1) if m else None

    if effect is None:
        if idx is None:
            return text, "无需改动（本工具未托管该 skill）", False
        return _remove_rule(text, skill_id), "删除规则：\n  " + _rule_json(skill_id, current) + " // " + MARKER, True

    if idx is not None:
        if current == effect:
            return text, "无需改动（已是 %s）" % effect, False
        new, ok = _replace_effect(text, skill_id, effect)
        return new, "修改规则 effect： %s → %s" % (current, effect), ok

    new = _insert_rule(text, skill_id, effect)
    return new, "新增规则：\n  " + _rule_json(skill_id, effect) + " // " + MARKER, True


def apply_toggles(text, ops):
    """Apply a batch of (skill_id, effect) toggles sequentially to one config text.
    Returns (new_text, diffs, changed); diffs is [(skill_id, effect, diff_text), ...]."""
    diffs = []
    for sid, effect in ops:
        text, diff, changed = plan_toggle(text, sid, effect)
        if changed:
            diffs.append((sid, effect, diff))
    return text, diffs, bool(diffs)


# ---- OpenCode service access (subprocess only, no tkinter) ----

def config_path():
    base = Path(os.getenv("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "opencode"
    return base / "opencode.jsonc"


def load_cfg_dirs(config_text, directory=None):
    base = Path(os.getenv("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "opencode"
    plugins = []
    try:
        cfg = read_jsonc(config_text) if config_text else {}
        plugins = [str(p) for p in (cfg.get("plugins") or [])]
    except Exception:
        cfg = {}
    return {
        "plugins": plugins,
        "user_skills": str(base / "skills"),
        "project_skills": str(Path(directory) / ".opencode" / "skills") if directory else None,
    }


def fetch_skills(directory=None, timeout=8, retries=3, delay=1.0):
    """Call `opencode api get /api/skill`, retrying cold locations. Raises
    RuntimeError when the service is unreachable; returns [] when genuinely empty."""
    url = "/api/skill"
    if directory:
        url += "?location[directory]=" + directory
    for attempt in range(retries):
        try:
            r = subprocess.run(["opencode", "api", "get", url], capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW)
        except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
            raise RuntimeError("未连接 OpenCode 服务")
        if r.returncode != 0:
            raise RuntimeError("未连接 OpenCode 服务")
        try:
            data = json.loads(r.stdout).get("data", [])
        except ValueError:
            raise RuntimeError("未连接 OpenCode 服务")
        if data:
            return data
        if attempt < retries - 1:
            time.sleep(delay)
    return []


def reload_opencode(timeout=6):
    try:
        subprocess.run(["opencode", "reload"], capture_output=True, timeout=timeout,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        return True
    except Exception:
        return False


def build_rows(raw, cfg_dirs, config_text):
    """Turn API skill entries + current config into display rows."""
    rows = []
    for d in raw:
        sid = d.get("id", "")
        path = d.get("path") or ""
        src = classify_source(path, cfg_dirs)
        scope = "项目" if src == "项目" else "用户"
        mr = managed_rule(config_text, sid) if config_text else {"effect": None, "external": False}
        if mr["effect"] == "deny":
            status = "已禁用"
        elif mr["effect"] == "allow":
            status = "已启用"
        else:
            status = "默认"
            if path and not path.startswith("skill://") and Path(path).is_file():
                try:
                    if hidden_from_frontmatter(Path(path).read_text(encoding="utf-8", errors="replace")):
                        status = "已隐藏"
                except OSError:
                    pass
        if mr["external"]:
            status += "*"
        desc = (d.get("description") or "").strip()
        first = desc.splitlines()[0] if desc else ""
        name = d.get("name", "") or ""
        rows.append({"id": sid, "name": "" if name == sid else name, "status": status,
                     "source": src, "scope": scope, "desc": first, "full": desc, "path": path})
    return rows
