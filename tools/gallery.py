"""Draw reproducible QA views with the game's unmodified renderer. No save files."""

import sys
from math import atan2, hypot
from pathlib import Path

import pyray as r

from game import haul
from game.layout import MODELS, stop
from game.physics import vehicle
from game.render import Scene
from game.sim import item, new_world, player, populate


def run():
    folder = Path("preview")
    folder.mkdir(exist_ok=True)
    scene = Scene()
    settings = {"fov": 46, "detail": 1}
    w = new_world(44)
    p = player("Test")
    w["people"]["0"] = p
    w["items"].clear()
    selection = set(sys.argv[1:])

    def shot(name, eye, target, fov=46):
        if selection and not any(name.startswith(token) for token in selection):
            return
        x, y, z = eye
        dx, dy, dz = [a - b for a, b in zip(target, eye)]
        p.update(x=x, y=y - p["height"], z=z, a=atan2(dx, -dz), look=atan2(dy, hypot(dx, dz)))
        settings["fov"] = fov
        r.begin_drawing()
        scene.mirror_frame = 0
        scene.paint(w, p, False, settings)
        r.rl_draw_render_batch_active()
        r.take_screenshot(str(folder / ("view_" + name + ".png")))
        r.end_drawing()

    try:
        for model in MODELS:
            c = vehicle(model, 0, 0, 0, True)
            w["cars"]["0"] = c
            if model == "truck":
                shot("truck_front", (0, 1.51, -9.41), (0, 1.52, 0), 33)
                shot("truck_side", (-6.24, 1.58, 0), (0, 1.51, 0), 46)
                shot("truck_rear", (5.28, 3.26, 6.28), (0, 1.51, 0), 43)
                shot("truck_cover", (-5.85, 2.94, -8.54), (0, 1.38, -0.6), 36)
                c["open"] = {s: 1 for s in c["parts"] if s.startswith(("door", "trunk", "hood"))}
                shot("truck_open", (-5.54, 3.39, -8.942), (0, 1.7, -0.7), 44)
                shot("truck_bay", (1.34, 2.76, -4.61), (0, 1.17, -2.63), 47)
                shot("truck_seat", (-2.98, 2.12, 0.37), (-0.315, 1.396, -0.379), 62)
                continue
            shot(model + "_front", (0, 1.12, -6.3), (0, 1, 0), 36)
            shot(model + "_side", (-6.04, 1, 0), (0, 1, 0), 39)
            shot(model + "_rear", (4, 2.25, 5.4), (0, 1, 0), 41)
            c["open"] = {s: 1 for s in c["parts"] if s.startswith(("door", "trunk", "hood"))}
            shot(model + "_open", (-4.45, 2.51, 5.784), (0, 1, 0.7), 43)
            shot(model + "_bay", (1.284, 2.28, -4.2), (0, 0.84, -1.874), 48)
            shot(model + "_seat", (-2.25, 1.54, 0.47), (-0.315, 0.931, -0.379), 62)
        for model in MODELS:
            w["cars"]["0"] = vehicle(model, 0, 0, -63, True)
            w["cars"]["trail"] = vehicle("van", -0.35, 0, -54, True)
            w["cars"]["trail"]["lights"] = True
            p.update(car="0", seat="seat_0")
            shot(model + "_driver", (0, 1.6, -63), (0, 1.6, -73), 68)
            p.update(car="", seat="")
            del w["cars"]["trail"]
        w["cars"]["0"] = vehicle("sedan", 0, 0, 0)
        shot("shell", (-3.35, 2.05, -4.82), (0, 0.84, 0), 44)
        w["doors"] = {k: 1.0 for k in w["doors"]}
        shot("garage", (-3.285, 2.0, 5.17), (0, 1.39, -1), 63)
        shot("wall", (5, 2.8, -26), (0, 2.9, -12.5), 65)
        shot("locker", (-10, 1.31, 0.044), (-11, 1.05, 2.92), 52)
        shot("drawer", (12, 1.58, 0.681), (11, 0.774, 2.75), 42)
        shot("bench", (13, 1.974, -3), (16, 1.31, -2), 45)
        shot("bed", (0.31, 1.69, 9.1), (4, 1.25, 11))
        p2 = player("Yolcu")
        p2.update(x=2.6, z=-3.15)
        w["people"]["1"] = p2
        p2.update(stride=3)
        shot("walk", (1.22, 1.58, -6), (2.6, 0.905, -3.15))
        p2.update(stride=0)
        shot("person", (1.22, 1.58, -6), (2.6, 0.905, -3.15))
        del w["people"]["1"]
        w["doors"] = {k: 0.0 for k in w["doors"]}
        for j, s in enumerate(
            ("fuel", "oil", "coolant", "radiator", "battery", "motor", "lamp_0", "wheel_1")
        ):
            item(w, s, "sedan", (-1.187 + 0.805 * (j % 4), 0, -4.4 - 1.01 * (j // 4)))
        shot("parts", (-0.87, 1.769, -1.855), (0, 0.254, -4.86), 38)
        for j, v in enumerate((4, 8, 12, 16)):
            obj = item(w, "motor", "truck", (-1.56 + j * 1.04, 0, -8.9))
            w["items"][obj]["cylinders"] = v
        shot("engines", (-0.315, 1.43, -12.14), (0, 0.215, -8.9), 45)
        t = w["trailers"]["1"]
        x, y, z = t["x"], t["y"], t["z"]
        shot("flatbed", (x - 6.47, y + 3.41, z + 7.82), (x, y + 1, z), 39)
        c = w["cars"]["0"] = vehicle("truck", x, y, z - haul.FIFTH + haul.KINGPIN, True)
        assert haul.hitch(w, "0").startswith("Dorse kilit")
        shot("haul", (x - 12.17, y + 3.855, z - 13.58), (x, y + 1.28, z - 3.47), 35)
        for n in range(1, 7):
            populate(w, n)
            x, y, z, k = stop(n, 44)
            shot("stop" + str(k), (x + 9, y + 4.38, z - 12), (x, y + 1.71, z + 2.7), 43)
        w["cars"]["0"] = vehicle("wagon", 0, 0, -49, True)
        w["clock"] = 17.477
        shot("sunset", (-4, 1.31, -44), (0, 1, -49), 39)
        w["clock"] = 21
        w["cars"]["0"]["lights"] = True
        shot("lamps", (3.99, 1.22, -54.54), (0, 0.94, -49))
        w["clock"] = 9
        w["doors"]["left"] = w["doors"]["right"] = 1
        for quality in (0, 2, 1):
            settings["detail"] = quality
            shot("profile" + str(quality), (-3, 1.9, 4), (0, 1, 0), 58)
    finally:
        scene.clear()


if __name__ == "__main__":
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN | r.FLAG_MSAA_4X_HINT)
    r.set_trace_log_level(4)
    r.init_window(960, 540, "Dustbound model inspection")
    try:
        run()
    finally:
        r.close_window()
