"""Explicit live acceptance check. Only closes the game instance started here."""
import time
import subprocess
import workbench as b


def run():
    cfg=b.settings()
    assert not b.win.game(b.PROJECT), "请先关闭当前象棋实例"
    assert b.Path(cfg["project"])==b.PROJECT, "请先在工作台选择象棋项目"
    expected=b.position(cfg["high"],b.win.workarea(b.win.terminal()))
    p=subprocess.Popen([str(b.ENGINE),"--path",str(b.PROJECT.parent)])
    try:
        for _ in range(50):
            time.sleep(.25)
            h=b.win.game(b.PROJECT)
            if h and b.gui.GetWindowRect(h)==expected: break
        assert h and b.gui.GetWindowRect(h)==expected, "游戏未归位"
        time.sleep(.5)
        b.win.capture(h,b.DATA/"game-window.bmp")
        print("Game at",expected,"; client captured at",b.gui.GetClientRect(h))
        # Verify user resize is kept; do not continuously snap the player.
        x,y,r,bottom=expected
        changed=(x+25,y+22,r-35,bottom-20)
        b.win.move(h,changed); time.sleep(1.5)
        assert b.gui.GetWindowRect(h)==changed
    finally:
        p.terminate(); p.wait()


if __name__=="__main__": run()
