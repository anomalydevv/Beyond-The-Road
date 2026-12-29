"""Real hidden window, deterministic keyboard injection, isolated save files."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyray as r

from game import storage
from main import Game


def run():
    g = Game()

    def press(code=0, held=()):
        with (
            patch.object(r, "is_key_pressed", lambda k: k == code),
            patch.object(r, "get_key_pressed", lambda: code),
            patch.object(r, "is_key_down", lambda k: k in held),
            patch.object(r, "get_mouse_delta", lambda: r.Vector2(0, 0)),
        ):
            r.begin_drawing()
            g.frame(1 / 60)
            r.end_drawing()

    def advance(t):
        for _ in range(t):
            press()

    try:
        advance(2)
        g.ui.focus = 1
        press(r.KEY_ENTER)
        assert g.mode == "new", g.mode
        press(r.KEY_ENTER)
        advance(10)
        assert g.mode == "game", g.mode
        press(r.KEY_E)
        advance(40)
        for _ in range(90):
            press(held=[r.KEY_W])
        assert g.w["people"]["0"]["z"] < 6.0
        press(r.KEY_ESCAPE)
        assert g.mode == "pause"
        g.ui.focus = 2
        press(r.KEY_ENTER)
        assert g.mode == "options", g.mode
        press(r.KEY_ENTER)
        assert g.cfg["auto"]
        g.ui.focus = 9
        press(r.KEY_ENTER)
        assert g.mode == "keys"
        g.ui.focus = 7
        press(r.KEY_ENTER)
        press(r.KEY_W)
        assert g.mode == "bind" and g.cfg["keys"]["use"] == r.KEY_E
        press(r.KEY_K)
        assert storage.settings()["keys"]["use"] == r.KEY_K
        press(r.KEY_ESCAPE)
        press(r.KEY_ESCAPE)
        assert g.mode == "pause", g.mode
        g.ui.focus = 1
        press(r.KEY_ENTER)
        assert storage.saves()[g.slot]
        z = g.w["people"]["0"]["z"]
        g.ui.focus = 3
        press(r.KEY_ENTER)
        assert g.mode == "leave"
        g.ui.focus = 2
        press(r.KEY_ENTER)
        assert g.mode == "home"
        g.ui.focus = 0
        press(r.KEY_ENTER)
        advance(10)
        assert g.mode == "game" and g.w["people"]["0"]["z"] == z
        assert g.w["doors"]["room0"] == 1
        g.end()
        g.ui.film.close()
        g.ui.film.tex = None
        g.ui.film.frames.clear()
        press()
        g.ui.focus = 2
        press(r.KEY_ENTER)
        assert g.mode == "network"
        g.ui.focus = 3
        press(r.KEY_ENTER)
        assert g.limit == 5
        g.ui.focus = 4
        press(r.KEY_ENTER)
        assert g.mode == "host"
        g.ui.focus = 1
        press(r.KEY_ENTER)
        advance(9)
        assert g.host and g.w["cars"]["0"]["model"] == "truck" and not g.w["cars"]["0"]["trailer"]
        g.save()
        g.end()
        g.begin("load", 2)
        assert g.mode == "resume_lan"
        g.ui.focus = 2
        press(r.KEY_ENTER)
        advance(10)
        assert g.host and g.host.w["limit"] == 5 and g.mode == "game"
        print("Window QA passed at", r.get_screen_width(), r.get_screen_height())
    finally:
        g.shutdown()
        g.ui.close()


if __name__ == "__main__":
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN)
    r.init_window(960, 540, "Dustbound QA")
    r.set_exit_key(0)
    with TemporaryDirectory() as temp:
        storage.ROOT = Path(temp)
        run()
    r.close_window()
