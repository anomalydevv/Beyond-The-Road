import os
import tempfile
import time

import pyray as r

from game.physics import vehicle
from main import Game

with tempfile.TemporaryDirectory() as tmp:
    os.environ["DUSTBOUND_HOME"] = tmp
    from game import storage

    storage.ROOT = storage.Path(tmp)
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN | r.FLAG_MSAA_4X_HINT)
    r.init_window(1280, 720, "Dustbound QA")
    g = Game()

    def frame(n=1, label=""):
        start = time.perf_counter()
        for _ in range(n):
            r.begin_drawing()
            g.frame(1 / 60)
            r.end_drawing()
        print(label, g.mode, g.note, round(n / (time.perf_counter() - start)))
        if label:
            r.take_screenshot("preview/" + label + ".png")

    frame(3, "home")
    for m in ("network", "options", "keys", "new"):
        g.go(m)
        frame(2, m)
    g.begin("new")
    frame(10, "spawn")
    p = g.w["people"]["0"]
    p.update(x=-3, y=0, z=5)
    g.yaw = 0.47
    g.look = -0.19
    g.expiry = 0
    frame(40, "workshop")
    g.guide = False
    from math import atan2, hypot

    from game.interaction import anchor
    from game.sim import item

    truck = g.w["cars"]["0"] = vehicle("truck", 0, 0, 0, True)
    g.w["items"].clear()
    p.update(x=-5.07, z=-8.19)
    g.yaw = 2.554
    g.look = -0.044
    frame(7, "truck")
    truck["parts"].remove("wheel_0")
    p.update(x=-3.51, z=-3.08)
    tx, ty, tz = anchor(truck, "wheel_0")
    g.yaw = atan2(tx - p["x"], p["z"] - tz)
    g.look = atan2(ty - 1.65, hypot(tx - p["x"], tz - p["z"]))
    p["hold"] = item(g.w, "wheel_0", "truck", (-3.0, 0, -3.0))
    frame(34, "mount")
    p.update(hold="", x=-3, y=0, z=5)
    c = vehicle("sedan", 0, 0, 0, True)
    g.w["cars"]["0"] = c
    g.w["items"].clear()
    p.update(x=-3.6, y=0, z=-4.5)
    g.yaw = 2.48
    g.look = -0.17
    frame(12, "sedan")
    for model in ("van", "pickup", "wagon"):
        g.w["cars"]["0"] = vehicle(model, 0, 0, 0, True)
        frame(3, model)
    g.w["cars"]["0"] = c
    c.update(z=-54, x=0, running=True, gear=2, speed=12.0)
    p.update(car="0", seat="seat_0")
    frame(45, "inside")
    g.third = True
    frame(35, "road")
    g.w["clock"] = 23.0
    c["lights"] = True
    frame(8, "night")
    g.go("pause")
    frame(3, "pause")
    g.shutdown()
    g.ui.close()
    r.close_window()
