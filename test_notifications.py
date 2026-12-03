import unittest
from notifications import eligible, enabled, claude_kind, claude_link, claude_id


class Notices(unittest.TestCase):
    def test_fixed_policy_and_independent_sources(self):
        prefs={"notify_sources":{"claude":False}}
        for kind in ("done","question","permission","error"):
            self.assertTrue(eligible(kind))
            self.assertFalse(enabled(prefs,"claude"))
            self.assertTrue(enabled(prefs,"opencode"))
        self.assertFalse(eligible("retry"))
        self.assertFalse(eligible("subagent"))

    def test_no_false_question_or_tool_error(self):
        def k(event,**fields): return claude_kind(dict(hook_event_name=event,**fields))
        self.assertIsNone(k("PostToolUseFailure"))
        self.assertIsNone(k("Notification",notification_type="idle_prompt"))
        self.assertIsNone(k("SubagentStop"))
        self.assertIsNone(k("Stop",agent_id="child"))
        self.assertEqual(k("Stop"),"done")
        self.assertEqual(k("StopFailure"),"error")
        self.assertEqual(k("PermissionRequest",tool_name="Edit"),"permission")
        self.assertEqual(k("PreToolUse",tool_name="AskUserQuestion"),"question")

    def test_source_specific_activation(self):
        sid="a8ba5500-6573-42e4-adef-cab020e73b73"
        self.assertEqual(claude_id(claude_link(sid)),sid)
        self.assertIsNone(claude_id("aiworkbench:open/ses_123"))
        self.assertIsNone(claude_id(claude_link(sid)+"/other"))
