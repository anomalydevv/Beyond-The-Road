"""Real hidden window, deterministic keyboard injection, isolated save files."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyray as r

from game import network, sim, storage, survival
from game.interaction import attached, seat_eye
from game.layout import ROOF, missing, stop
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
        assert g.mode == "tester" and set(g.w["cars"]) == before
        press(r.KEY_K)
        assert g.mode == "game"
        advance(3)
        press(r.KEY_K)
        advance(2)
        press(r.KEY_ENTER)
        bike_id, = set(g.w["cars"]) - before
        bike = g.w["cars"].pop(bike_id)
        assert g.mode == "game" and bike["model"] == "bike" and bike["paint"]
        assert not missing(bike) and bike["fuel"] > 0
        advance(3)
        press(r.KEY_TAB)
        assert g.map_open and not g.guide
        press(r.KEY_TAB)
        press(r.KEY_P)
        assert not g.map_open and g.guide
        press(r.KEY_P)
        press(r.KEY_E)
        assert not g.w["targets"] and not g.w["doors"]["room0"]
        with patch.object(r, "is_mouse_button_pressed", lambda button: button == 0):
            press()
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
        assert g.mode == "bind" and g.cfg["keys"]["dome"] == r.KEY_O
        press(r.KEY_F2)
        assert storage.settings()["keys"]["use"] == r.KEY_F2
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
        assert not g.values["name"]
        g.ui.focus = 4
        press(r.KEY_ENTER)
        assert g.mode == "edit" and g.field == "name"
        g.buffer = "  "
        press(r.KEY_ENTER)
        assert g.mode == "edit"
        g.buffer = "Ece"
        press(r.KEY_ENTER)
        assert g.mode == "network" and storage.settings()["nickname"] == "Ece"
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
        g.go("network")
        g.ui.focus = 5
        press(r.KEY_ENTER)
        assert g.mode == "lan_load"
        g.ui.focus = 1
        press(r.KEY_ENTER)
        assert g.mode == "resume_lan"
        g.ui.focus = 3
        press(r.KEY_ENTER)
        advance(10)
        assert g.host and g.host.w["limit"] == 5 and g.mode == "game"
        g.end()
        g.go("load")
        g.ui.focus = 1
        press(r.KEY_ENTER)
        assert g.mode == "resume_lan" and g.copy_to == 3
        g.ui.focus = 4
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
            assert guest["cash"] == 0
            x, y, z, _ = stop(1, g.w["seed"])
            guest.update(x=x, z=z + 8.1, y=y)
            for key in ("guard-a", "guard-b"):
                g.w["cash_drops"][key] = dict(x=x, y=y, z=z + 8.1, value=20)
            advance(2)
            assert guest["cash"] == 40
            client.poll([0, 0, [], [["trade", 0]]])
            for _ in range(24):
                press()
                client.poll([0, 0, [], []])
                if client.state["people"][client.pid]["hold"]:
                    break
            assert client.state["people"][client.pid]["cash"] == 0
            assert client.state["items"][guest["hold"]]["slot"] == "switch"
            client.poll([0, 0, [], [["trade", -1]]])
            for _ in range(24):
                press()
                client.poll([0, 0, [], []])
                if not guest["hold"]:
                    break
            assert guest["cash"] == 20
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
            press(r.KEY_O)
            assert car["dome"]
            for _ in range(48):
                client.poll([0, 0, [], []])
                press()
                if client.state["cars"].get(key, {}).get("dome"):
                    break
            assert client.state["cars"][key]["dome"]
            client.poll([0, 0, [], [["dome", 0]]])
            for _ in range(48):
                client.poll([0, 0, [], []])
                press()
                if not car["dome"]:
                    break
            assert not car["dome"]
            print("LAN name, save browser, K blocked, cabin light sync OK")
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
            car["parts"].append(ROOF)
            guest.update(car="", seat="", x=2, y=0, z=-49)
            gun = guest["hold"] = sim.item(g.w, "rifle", "sedan", (2, 1, -49))
            client.poll([0, 0, [], [["enter", 0]]])
            for _ in range(40):
                press()
                client.poll([0, 0, [], []])
                if client.state["people"][client.pid]["seat"] == ROOF:
                    break
            assert guest["seat"] == ROOF and client.state["people"][client.pid]["seat"] == ROOF
            car.update(speed=8, gear=1, running=True)
            x, y, z = seat_eye(car, ROOF)
            g.w["zombies"]["qa"] = survival.zombie(g.w, x, z-18, False)
            pitch = math.atan2(1.39-y, 18)
            client.poll([0, pitch, [], [["shoot", 0]]])
            for _ in range(48):
                press()
                client.poll([0, pitch, [], []])
                if client.state["items"][gun]["ammo"] == 11:
                    break
            assert "qa" not in g.w["zombies"] and car["speed"] > 0
            assert client.state["items"][gun]["ammo"] == 11
            print("LAN moving roof shot OK")
            driver = g.w["people"]["0"]
            fixture = g.w["cars"]["qa-fluid"] = vehicle("sedan", 0, 0, -90, True)
            x, y, z = attached(fixture, "fuel")
            driver.update(car="", seat="", x=x+1.5, y=0, z=z, height=1.65)
            driver["hold"] = sim.item(g.w, "fuel", "sedan", (x+1, 1, z))
            g.yaw, g.look = -math.pi/2, math.atan2(y-1.65, 1.5)
            with patch.object(r, "get_mouse_wheel_move", return_value=1):
                press(held=[r.KEY_LEFT_SHIFT])
            assert driver["dose"] == 1
            press(r.KEY_R, (r.KEY_R,))
            for _ in range(8):
                press(held=(r.KEY_R,))
            partial = fixture["fuel"]
            assert 19 < partial < 20 and driver.get("pour")
            advance(4)
            assert not driver.get("pour") and fixture["fuel"] == partial
            print("Held fill and release OK")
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
