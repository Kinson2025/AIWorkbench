"""Exercise the real panel with disposable state, no desktop toasts or real history."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import tkinter as tk
import workbench as b


def run():
    with TemporaryDirectory() as folder, patch.object(b,"DATA",Path(folder)), \
            patch.object(b,"notify") as toast, patch.object(b.Panel,"tray"), \
            patch.object(b.Panel,"_poll_windows"):
        root=tk.Tk()
        root.withdraw()
        try:
            panel=b.Panel(root)
            assert [panel.tabs.tab(t,"text") for t in panel.tabs.tabs()]==["终端","工具","Skills","设置"]
            assert list(panel.skills["columns"])==["id","name","status","source","scope","desc"]
            assert panel.skill_rows==[] and "skills" not in panel.draft
            panel.switches["claude"].set(False); panel.changed()
            assert str(panel.apply_btn["state"])=="normal" and b.enabled(panel.cfg,"claude")
            panel.cancel()
            assert panel.switches["claude"].get() and str(panel.apply_btn["state"])=="disabled"
            assert set(panel.switches)=={"opencode","claude"}
            panel.switches["claude"].set(False)
            panel.persist()
            for source in ("opencode","claude"):
                for kind in ("done","question","error","permission","retry","subagent"):
                    panel.add_notice(dict(id="fixture",title=source+kind,source=source,kind=kind))
            assert toast.call_count==4 and len(panel.recent)==8
            assert all(e["kind"] not in {"retry","subagent"} for e in panel.recent)
            panel.list.selection_set(("0","1","2"))
            panel.delete_selected()
            assert len(b.read("recent.json"))==5
            with patch.object(b.messagebox,"askyesno",return_value=True): panel.clear_history()
            assert b.read("recent.json")==[]
            assert b.settings()["notify_sources"]=={"opencode":True,"claude":False}
        finally: root.destroy()
    print("PASS: independent controls, four kinds, history deletion and persistence")


if __name__=="__main__": run()
