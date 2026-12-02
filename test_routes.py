import unittest
from routes import terminal_origin, bottom_right, select_pane

class Routes(unittest.TestCase):
    def test_wezterm_inside_wt_inherits_both(self):
        origin=terminal_origin({"WT_SESSION":"outer","WEZTERM_PANE":"0","WEZTERM_UNIX_SOCKET":"mux-A"})
        self.assertEqual(origin,{"host":"wez","pane":"0","socket":"mux-A"})

    def test_stale_pane_number_cannot_activate_another_session(self):
        rows=[{"pane_id":7,"title":"Claude [GB:B]"},{"pane_id":3,"title":"Claude [GB:A]"}]
        with self.assertRaises(ValueError): select_pane(rows,"7","A")
        self.assertEqual(select_pane(rows,"3","A"),3)

    def test_layout_anchored_to_monitor(self):
        self.assertEqual(bottom_right((100,0,1100,800),(.6,.25)),(500,600,1100,800))
