"""Real hidden window, deterministic keyboard injection, isolated save files."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyray as r

from game import network, storage
from game.layout import stop
from game.physics import vehicle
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
        before = set(g.w["cars"])
        press(r.KEY_K)
        assert g.mode == "game" and set(g.w["cars"]) == before
        press(r.KEY_TAB)
        assert g.map_open and not g.guide
        press(r.KEY_TAB)
        press(r.KEY_P)
        assert not g.map_open and g.guide
        press(r.KEY_P)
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
        press(r.KEY_M)
        assert g.mode == "bind"
        press(r.KEY_J)
        assert g.mode == "bind"
        press(r.KEY_O)
        assert storage.settings()["keys"]["use"] == r.KEY_O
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
        g.end()
        g.go("load")
        g.ui.focus = 1
        press(r.KEY_ENTER)
        assert g.mode == "resume_lan" and g.copy_to == 3
        g.ui.focus = 3
        press(r.KEY_ENTER)
        advance(10)
        assert g.host and g.slot == 3 and storage.load(1)["limit"] == 1
        client = network.Client("127.0.0.1", "Test misafir", "")
        try:
            for _ in range(50):
                press()
                client.poll([0, 0, [], []])
                if client.state:
                    break
            assert client.state and len(client.state["people"]) == 2
            guest = g.w["people"][client.pid]
            x, y, z, _ = stop(1, g.w["seed"])
            guest.update(x=x, z=z + 8.1, y=y)
            client.poll([0, 0, [], [["trade", 0]]])
            for _ in range(24):
                press()
                client.poll([0, 0, [], []])
                if client.state["people"][client.pid]["hold"]:
                    break
            assert client.state["people"][client.pid]["cash"] == 760
            assert client.state["items"][guest["hold"]]["slot"] == "switch"
            client.poll([0, 0, [], [["trade", -1]]])
            for _ in range(24):
                press()
                client.poll([0, 0, [], []])
                if not guest["hold"]:
                    break
            assert guest["cash"] == 780
            guest.update(x=0.0, z=-43.0, y=0.0)
            press(r.KEY_M)
            assert g.mode == "teleport"
            g.ui.focus = 1
            press(r.KEY_ENTER)
            assert g.transfer[1] is guest
            press(r.KEY_ENTER)
            assert g.mode == "game" and network.dist(guest, g.w["people"]["0"]) < 4
            before = set(g.w["cars"])
            press(r.KEY_K)
            assert g.mode == "game" and set(g.w["cars"]) == before
            key = "qa-sport"
            car = g.w["cars"][key] = vehicle("sport", 0, 0, -49, True)
            g.w["people"]["0"].update(car=key, seat="seat_0")
            guest.update(car=key, seat="seat_1")
            advance(4)
            press(r.KEY_J)
            assert g.scene.wide_mirror
            press(r.KEY_J)
            assert not g.scene.wide_mirror
            for down in (["hand"], []):
                for _ in range(58):
                    client.poll([0, 0, down, []])
                    press()
                    remote = client.state["cars"].get(key, {})
                    if remote.get("handbrake") is bool(down):
                        break
                assert car.get("handbrake") is bool(down)
                assert remote.get("handbrake") is bool(down)
        finally:
            client.close()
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
