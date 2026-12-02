import unittest
from windowreg import matches, due


class Reg(unittest.TestCase):
    def test_match_exe_cls_title(self):
        e = {"exe": r"C:\a.exe", "cls": "AppFrame", "title": "Chess"}
        self.assertTrue(matches(e, {"exe": r"c:\A.EXE", "cls": "AppFrame", "title": "Chess (DEBUG)"}))
        self.assertFalse(matches(e, {"exe": r"c:\a.exe", "cls": "Other", "title": "Chess"}))
        self.assertFalse(matches(e, {"exe": r"c:\a.exe", "cls": "AppFrame", "title": "Other"}))
        self.assertFalse(matches({}, {"exe": "x", "cls": "y", "title": "z"}))

    def test_title_optional(self):
        e = {"exe": r"C:\a.exe", "cls": "AppFrame", "title": ""}
        self.assertTrue(matches(e, {"exe": r"c:\a.exe", "cls": "AppFrame", "title": "anything"}))

    def test_due_once_and_auto_off(self):
        e = {"id": 1, "exe": "a", "cls": "E", "title": "", "layout": [.5, 0, 1, .5], "auto": True}
        off = dict(e, id=2, auto=False)
        nolay = dict(e, id=3, layout=None)
        infos = [{"hwnd": 10, "exe": "a", "cls": "E", "title": "t"},
                 {"hwnd": 11, "exe": "a", "cls": "E", "title": "t"}]
        got = due([e, off, nolay], infos, set())
        self.assertEqual([h for _, h in got], [10, 11])
        self.assertEqual(due([e], infos, {10, 11}), [])
        self.assertEqual([h for _, h in due([e], infos, {10})], [11])
