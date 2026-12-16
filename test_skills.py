import unittest
from pathlib import Path
import skills


BASE_LF = (
    '{\n'
    '  "$schema": "https://opencode.ai/config.json",\n'
    '  "plugins": ["C:\\\\Users\\\\u\\\\.config\\\\opencode\\\\superpowers"],\n'
    '  "permissions": [\n'
    '    {"action": "bash", "resource": "git:*", "effect": "allow"}\n'
    '  ]\n'
    '}\n'
)


class ReadJsonc(unittest.TestCase):
    def test_line_and_block_comments(self):
        text = '{\n // hi\n "a": 1, /* x */ "b": "keep // inside"\n}'
        self.assertEqual(skills.read_jsonc(text), {"a": 1, "b": "keep // inside"})

    def test_url_is_not_a_comment(self):
        self.assertEqual(skills.read_jsonc('{"u": "http://x/y"}')["u"], "http://x/y")


class ClassifySource(unittest.TestCase):
    def setUp(self):
        self.cfg = {
            "plugins": [r"C:\cfg\opencode\superpowers"],
            "user_skills": r"C:\cfg\opencode\skills",
            "project_skills": r"P:\proj\.opencode\skills",
        }

    def test_builtin(self):
        self.assertEqual(skills.classify_source("skill://opencode/SKILL.md", self.cfg), "内置")

    def test_plugin(self):
        self.assertEqual(skills.classify_source(r"C:\cfg\opencode\superpowers\skills\x\SKILL.md", self.cfg), "插件")

    def test_user_global(self):
        self.assertEqual(skills.classify_source(r"C:\cfg\opencode\skills\x\SKILL.md", self.cfg), "用户全局")

    def test_compat(self):
        self.assertEqual(skills.classify_source(r"C:\Users\u\.claude\skills\x\SKILL.md", self.cfg), "兼容目录")
        self.assertEqual(skills.classify_source(r"C:\Users\u\.agents\skills\x\SKILL.md", self.cfg), "兼容目录")

    def test_project(self):
        self.assertEqual(skills.classify_source(r"P:\proj\.opencode\skills\x\SKILL.md", self.cfg), "项目")

    def test_mcp_empty_path(self):
        self.assertEqual(skills.classify_source("", self.cfg), "MCP")
        self.assertEqual(skills.classify_source(None, self.cfg), "MCP")

    def test_unknown(self):
        self.assertEqual(skills.classify_source(r"D:\random\SKILL.md", self.cfg), "未知")


class Hidden(unittest.TestCase):
    def test_bool_false(self):
        md = "---\nname: x\nmetadata:\n  opencode:\n    autoinvoke: false\n---\nbody"
        self.assertTrue(skills.hidden_from_frontmatter(md))

    def test_quoted_false_string(self):
        md = '---\nmetadata:\n  opencode:\n    autoinvoke: "false"\n---\n'
        self.assertTrue(skills.hidden_from_frontmatter(md))

    def test_disable_model_invocation_true(self):
        md = "---\ndisable-model-invocation: true\n---\n"
        self.assertTrue(skills.hidden_from_frontmatter(md))

    def test_enabled_plain(self):
        md = "---\nname: x\ndescription: y\n---\n"
        self.assertFalse(skills.hidden_from_frontmatter(md))

    def test_autoinvoke_true(self):
        md = "---\nmetadata:\n  opencode:\n    autoinvoke: true\n---\n"
        self.assertFalse(skills.hidden_from_frontmatter(md))

    def test_no_frontmatter(self):
        self.assertFalse(skills.hidden_from_frontmatter("# markdown\nautoinvoke: false"))


class ManagedRule(unittest.TestCase):
    def test_none_initially(self):
        mr = skills.managed_rule(BASE_LF, "brainstorming")
        self.assertIsNone(mr["effect"])
        self.assertFalse(mr["external"])

    def test_detects_managed_after_disable(self):
        new, _, changed = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        self.assertTrue(changed)
        mr = skills.managed_rule(new, "brainstorming")
        self.assertEqual(mr["effect"], "deny")
        self.assertFalse(mr["external"])

    def test_external_same_id(self):
        base = '{\n  "permissions": [\n    {"action": "skill", "resource": "brainstorming", "effect": "ask"}\n  ]\n}'
        mr = skills.managed_rule(base, "brainstorming")
        self.assertIsNone(mr["effect"])
        self.assertTrue(mr["external"])


class PlanToggle(unittest.TestCase):
    def test_disable_inserts_managed_rule(self):
        new, diff, changed = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        self.assertTrue(changed)
        self.assertIn("aiworkbench", new)
        self.assertIn('"resource": "brainstorming"', new)
        self.assertIn('"effect": "deny"', new)
        # other content preserved
        self.assertIn('"$schema"', new)
        self.assertIn('"action": "bash"', new)
        cfg = skills.read_jsonc(new)
        self.assertTrue(any(p.get("resource") == "brainstorming" and p["effect"] == "deny" for p in cfg["permissions"]))

    def test_replace_not_append(self):
        new1, _, _ = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        new2, _, ch2 = skills.plan_toggle(new1, "brainstorming", "allow")
        self.assertTrue(ch2)
        self.assertEqual(new2.count('"resource": "brainstorming"'), 1)
        self.assertIn('"effect": "allow"', new2)
        self.assertNotIn('"effect": "deny"', new2)

    def test_no_change_when_same(self):
        new1, _, _ = skills.plan_toggle(BASE_LF, "brainstorming", "allow")
        new2, _, ch2 = skills.plan_toggle(new1, "brainstorming", "allow")
        self.assertFalse(ch2)
        self.assertEqual(new1, new2)

    def test_restore_removes_only_managed(self):
        new1, _, _ = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        new2, _, ch2 = skills.plan_toggle(new1, "brainstorming", None)
        self.assertTrue(ch2)
        self.assertNotIn("brainstorming", new2)
        self.assertIn('"action": "bash"', new2)
        self.assertEqual(skills.read_jsonc(new2)["permissions"], skills.read_jsonc(BASE_LF)["permissions"])

    def test_restore_no_managed_is_noop(self):
        base = '{\n  "permissions": [\n    {"action": "skill", "resource": "brainstorming", "effect": "ask"}\n  ]\n}'
        new, _, changed = skills.plan_toggle(base, "brainstorming", None)
        self.assertFalse(changed)
        self.assertIn('"effect": "ask"', new)

    def test_no_permissions_key_creates_array(self):
        base = '{\n  "$schema": "x"\n}\n'
        new, diff, changed = skills.plan_toggle(base, "brainstorming", "deny")
        self.assertTrue(changed)
        cfg = skills.read_jsonc(new)
        self.assertEqual(cfg["$schema"], "x")
        self.assertEqual(cfg["permissions"][0]["resource"], "brainstorming")
        self.assertIn("aiworkbench", new)

    def test_crlf_preserved(self):
        crlf = BASE_LF.replace("\n", "\r\n")
        new, _, changed = skills.plan_toggle(crlf, "brainstorming", "deny")
        self.assertTrue(changed)
        self.assertIn("\r\n", new)
        self.assertNotIn("\n", new.replace("\r\n", ""))

    def test_bom_preserved(self):
        bom = "\ufeff" + BASE_LF
        new, _, _ = skills.plan_toggle(bom, "brainstorming", "deny")
        self.assertTrue(new.startswith("\ufeff"))

    def test_comments_preserved(self):
        cmt = ('{\n'
               '  "permissions": [ // keep this\n'
               '    {"action":"bash","resource":"ls","effect":"allow"} /* note */\n'
               '  ]\n'
               '}\n')
        new, _, changed = skills.plan_toggle(cmt, "brainstorming", "deny")
        self.assertTrue(changed)
        self.assertIn("keep this", new)
        self.assertIn("note", new)
        skills.read_jsonc(new)  # must still parse

    def test_invalid_json_raises(self):
        with self.assertRaises(ValueError):
            skills.plan_toggle('{ this is not json ', "brainstorming", "deny")

    def test_diff_mentions_action(self):
        _, diff, _ = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        self.assertIn("deny", diff)

    def test_roundtrip_byte_identical(self):
        d, _, _ = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        a, _, _ = skills.plan_toggle(d, "brainstorming", "allow")
        r, _, _ = skills.plan_toggle(a, "brainstorming", None)
        self.assertEqual(r, BASE_LF)

    def test_roundtrip_crlf_byte_identical(self):
        crlf = BASE_LF.replace("\n", "\r\n")
        d, _, _ = skills.plan_toggle(crlf, "brainstorming", "deny")
        a, _, _ = skills.plan_toggle(d, "brainstorming", "allow")
        r, _, _ = skills.plan_toggle(a, "brainstorming", None)
        self.assertEqual(r, crlf)

    def test_disable_into_existing_array_adds_one_line(self):
        d, _, _ = skills.plan_toggle(BASE_LF, "brainstorming", "deny")
        self.assertEqual(len(d.splitlines()), len(BASE_LF.splitlines()) + 1)

    def test_user_empty_array_collapses_on_restore(self):
        base = '{\n  "permissions": []\n}\n'
        d, _, _ = skills.plan_toggle(base, "x", "deny")
        r, _, _ = skills.plan_toggle(d, "x", None)
        self.assertEqual(r, base)

    def test_external_same_id_survives_restore(self):
        base = '{\n  "permissions": [\n    {"action": "skill", "resource": "x", "effect": "ask"}\n  ]\n}\n'
        d, _, _ = skills.plan_toggle(base, "x", "deny")
        self.assertTrue(skills.managed_rule(d, "x")["external"])
        r, _, _ = skills.plan_toggle(d, "x", None)
        self.assertIn('"effect": "ask"', r)
        self.assertEqual(r.count('"resource": "x"'), 1)


class FetchErrors(unittest.TestCase):
    def _patch(self, monkey):
        self._orig = skills.subprocess.run
        skills.subprocess.run = monkey

    def tearDown(self):
        skills.subprocess.run = self._orig

    def test_not_installed_raises(self):
        def boom(*a, **k):
            raise FileNotFoundError("opencode")
        self._patch(boom)
        with self.assertRaises(RuntimeError):
            skills.fetch_skills(None, retries=1, delay=0)

    def test_nonzero_raises(self):
        class R:
            returncode = 1
            stdout = ""
        self._patch(lambda *a, **k: R())
        with self.assertRaises(RuntimeError):
            skills.fetch_skills(None, retries=1, delay=0)

    def test_timeout_raises(self):
        import subprocess as sp
        def boom(*a, **k):
            raise sp.TimeoutExpired("opencode", 8)
        self._patch(boom)
        with self.assertRaises(RuntimeError):
            skills.fetch_skills(None, retries=1, delay=0)

    def test_cold_location_retries_then_returns(self):
        calls = {"n": 0}
        class R:
            returncode = 0
            def __init__(self, payload): self.stdout = payload
        def fake(*a, **k):
            calls["n"] += 1
            if calls["n"] < 2:
                return R('{"data":[]}')
            return R('{"data":[{"id":"x","name":"x","path":"skill://x/SKILL.md","description":"d"}]}')
        self._patch(fake)
        rows = skills.fetch_skills(None, retries=3, delay=0)
        self.assertEqual(len(rows), 1)
        self.assertEqual(calls["n"], 2)

    def test_genuinely_empty_after_retries(self):
        class R:
            returncode = 0
            stdout = '{"data":[]}'
        self._patch(lambda *a, **k: R())
        self.assertEqual(skills.fetch_skills(None, retries=2, delay=0), [])


class BuildRows(unittest.TestCase):
    def test_sources_and_status(self):
        cfg = {"plugins": [r"C:\c\superpowers"], "user_skills": r"C:\c\skills", "project_skills": None}
        raw = [
            {"id": "opencode", "name": "OpenCode", "path": "skill://opencode/SKILL.md", "description": "Builtin help"},
            {"id": "brainstorming", "name": "brainstorming", "path": r"C:\c\superpowers\skills\brainstorming\SKILL.md", "description": "You MUST use"},
            {"id": "yt", "name": "yt-dlp", "path": r"C:\c\skills\yt\SKILL.md", "description": "Download\nvideos"},
        ]
        rows = skills.build_rows(raw, cfg, BASE_LF)
        by = {r["id"]: r for r in rows}
        self.assertEqual(by["opencode"]["source"], "内置")
        self.assertEqual(by["brainstorming"]["source"], "插件")
        self.assertEqual(by["yt"]["source"], "用户全局")
        self.assertEqual(by["brainstorming"]["name"], "")  # name == id -> blank
        self.assertEqual(by["yt"]["name"], "yt-dlp")
        self.assertEqual(by["opencode"]["status"], "默认")
        self.assertEqual(by["yt"]["desc"], "Download")  # first line only

    def test_disabled_status_from_managed_rule(self):
        cfg = {"plugins": [], "user_skills": r"C:\c\skills", "project_skills": None}
        text, _, _ = skills.plan_toggle(BASE_LF, "yt", "deny")
        raw = [{"id": "yt", "name": "yt", "path": r"C:\c\skills\yt\SKILL.md", "description": "d"}]
        rows = skills.build_rows(raw, cfg, text)
        self.assertEqual(rows[0]["status"], "已禁用")

    def test_external_marker(self):
        cfg = {"plugins": [], "user_skills": r"C:\c\skills", "project_skills": None}
        base = '{\n  "permissions": [\n    {"action":"skill","resource":"yt","effect":"ask"}\n  ]\n}\n'
        raw = [{"id": "yt", "name": "yt", "path": r"C:\c\skills\yt\SKILL.md", "description": "d"}]
        rows = skills.build_rows(raw, cfg, base)
        self.assertEqual(rows[0]["status"], "默认*")


class ApplyToggles(unittest.TestCase):
    def test_batch_disable(self):
        ops = [("a", "deny"), ("b", "deny"), ("c", "deny")]
        new, diffs, changed = skills.apply_toggles(BASE_LF, ops)
        self.assertTrue(changed)
        self.assertEqual(len(diffs), 3)
        cfg = skills.read_jsonc(new)
        for sid in ("a", "b", "c"):
            self.assertTrue(any(p.get("resource") == sid and p["effect"] == "deny" for p in cfg["permissions"]))

    def test_batch_mixed_effects(self):
        new, _, _ = skills.apply_toggles(BASE_LF, [("a", "deny"), ("b", "allow")])
        self.assertEqual(skills.managed_rule(new, "a")["effect"], "deny")
        self.assertEqual(skills.managed_rule(new, "b")["effect"], "allow")

    def test_batch_restore_removes_only_managed(self):
        new, _, _ = skills.apply_toggles(BASE_LF, [("a", "deny"), ("b", "allow")])
        restored, diffs, changed = skills.apply_toggles(new, [("a", None), ("b", None)])
        self.assertTrue(changed)
        self.assertEqual(len(diffs), 2)
        self.assertEqual(skills.read_jsonc(restored)["permissions"], skills.read_jsonc(BASE_LF)["permissions"])

    def test_partial_noop_reports_only_changed(self):
        new, _, _ = skills.apply_toggles(BASE_LF, [("a", "deny")])
        # a already deny (no change), b becomes deny (change)
        out, diffs, changed = skills.apply_toggles(new, [("a", "deny"), ("b", "deny")])
        self.assertTrue(changed)
        self.assertEqual([sid for sid, _, _ in diffs], ["b"])

    def test_batch_roundtrip_byte_identical(self):
        ops = [("a", "deny"), ("b", "allow"), ("c", "deny")]
        new, _, _ = skills.apply_toggles(BASE_LF, ops)
        back, _, _ = skills.apply_toggles(new, [("a", None), ("b", None), ("c", None)])
        self.assertEqual(back, BASE_LF)

    def test_sequential_insert_into_created_array(self):
        # regression: second/third managed rule must not corrupt the array-open comment line
        base = '{\n  "$schema": "s"\n}\n'
        new, _, _ = skills.apply_toggles(base, [("a", "deny"), ("b", "deny"), ("c", "deny")])
        cfg = skills.read_jsonc(new)  # must parse
        self.assertEqual([p["resource"] for p in cfg["permissions"]], ["c", "b", "a"])
        self.assertEqual(new.count(skills.MARKER + "-arr"), 1)
        back, _, _ = skills.apply_toggles(new, [("a", None), ("b", None), ("c", None)])
        self.assertEqual(back, base)


if __name__ == "__main__":
    unittest.main()