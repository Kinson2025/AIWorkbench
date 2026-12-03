import unittest
from core import normalized, position, session_link, parse_link, notify_text, pending_key


class WorkbenchTests(unittest.TestCase):
    def test_layout_on_secondary_monitor_and_resize(self):
        base = (-1920, 0, 0, 1080)
        box = (-960, 0, 0, 540)
        self.assertEqual(position(normalized(box, base), base), box)
        self.assertEqual(position(normalized(box, base), (0, 0, 2560, 1440)), (1280, 0, 2560, 720))

    def test_each_notification_keeps_its_session(self):
        links = [session_link(s) for s in ("ses_A123", "ses_B456")]
        self.assertEqual([parse_link(x) for x in reversed(links)], ["ses_B456", "ses_A123"])
        for bad in ("aiworkbench:open/../file", "aiworkbench:open/ses_one?x=cmd"):
            self.assertIsNone(parse_link(bad))

    def test_three_notice_kinds_have_distinct_text(self):
        self.assertIn("完成", notify_text("done", "象棋")["message"])
        self.assertIn("授权", notify_text("permission", "象棋")["message"])
        self.assertIn("回答", notify_text("question", "象棋")["message"])
        self.assertEqual(notify_text("done", "象棋")["silent"], notify_text("permission", "象棋")["silent"])

    def test_stalled_kinds_notify(self):
        self.assertIn("出错", notify_text("error", "象棋")["message"])
        self.assertIn("重试", notify_text("retry", "象棋")["message"])
        self.assertIn("子任务", notify_text("subagent", "象棋")["message"])
        for k in ("error", "retry", "subagent"):
            self.assertEqual(notify_text(k, "象棋")["silent"], False)
        self.assertRaises(ValueError, notify_text, "unknown", "象棋")

    def test_pending_notifies_once_per_request(self):
        ask = {"id": "ses_A", "kind": "permission", "time": 1}
        self.assertEqual(pending_key(ask), pending_key(dict(ask)))
        self.assertNotEqual(pending_key(ask), pending_key({**ask, "time": 2}))
