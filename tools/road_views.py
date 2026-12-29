"""Reproducible game-camera, trailer and weather checks. No access to user saves."""

import math
import sys
from pathlib import Path

import pyray as r

from game import haul, weather
from game.layout import ground, world
from game.physics import vehicle
from game.render import Scene
from game.sim import new_world, player
from game.ui import UI, defaults


def run(width):
    root = Path("preview")
    root.mkdir(exist_ok=True)
    w = new_world(44)
    p = w["people"]["0"] = player("Test")
    w["items"].clear()
    w["clock"] = 11.5
    scene = Scene()
    ui = UI()
    cfg = defaults()

    def view(name, eye=None, target=None, *, hud=False, chart=False, third=False):
        if eye:
            x, y, z = eye
            dx, dy, dz = [a - b for a, b in zip(target, eye)]
            p.update(
                car="",
                seat="",
                x=x,
                y=y - p["height"],
                z=z,
                a=math.atan2(dx, -dz),
                look=math.atan2(dy, math.hypot(dx, dz)),
            )
        r.begin_drawing()
        ui.start()
        scene.last_view = None
        cam = scene.paint(w, p, third, cfg)
        if hud:
            ui.hud(w, p, cam, scene.origin, cfg, False, third, chart)
        r.rl_draw_render_batch_active()
        r.take_screenshot(str(root / ("view_" + name + str(width) + ".png")))
        r.end_drawing()

    try:
        c = w["cars"]["0"] = vehicle("sport", 0, 0, -65, True)
        c.update(running=True, gear=3, rpm=3150, speed=24, lights=True)
        c["rust"] = {s: 0.0 for s in c["parts"] + ["body"]}
        w["cars"]["1"] = vehicle("pickup", -0.6, 0, -55, True)
        w["cars"]["1"]["lights"] = True
        p.update(x=0, z=-65, car="0", seat="seat_0", a=0, look=0)
        w["tick"] = 3000
        view("cockpit", hud=True)
        scene.wide_mirror = True
        view("map", hud=True, chart=True)
        scene.wide_mirror = False
        c.update(gear=-1, speed=-1.2, rpm=1050)
        view("reverse", hud=True)
        c.update(gear=3, speed=24, rpm=3150)
        w["tick"] = round((weather.front(w["seed"], 0)[0] + 60) * 60)
        print(weather.conditions(w["seed"], w["tick"]))
        view("rain", hud=True)
        w["tick"] += 34
        view("sweep", hud=True)
        view("drive", hud=True, third=True)
        view("storm", (-4, 1.455, -70.3), (0, 0.77, -65))
        w["clock"] = 22
        view("rainnight", (3.24, 1.31, -70.3), (0, 0.77, -65))
        start = weather.front(w["seed"], 0)[0]
        w["tick"] = round(60 * (start + 19.7 * 4 + 0.24 - w["seed"] % 19))
        bearing = weather.conditions(w["seed"], w["tick"]).bearing
        view("lightning", (0, 1.6, -72), (12 * math.sin(bearing), 3.6, -72 - 12 * math.cos(bearing)))
        w["clock"] = 10.2
        w["tick"] = 0
        cfg["fov"] = 38
        view("coupe", (-3.92, 1.424, -70.98), (0, 0.68, -65.4))
        view("back", (3.66, 1.56, -59.98), (0, 0.72, -65))
        view("side", (-5.93, 1.0, -65), (0, 0.72, -65))
        c["open"] = {"hood": 1.0, "door_0": 1.0, "trunk": 1.0}
        view("open", (-4.62, 2.26, -70.91), (0, 0.9, -65.35))
        c["open"] = {}
        t = w["trailers"]["2"]
        x, y, z = world(t, 2.35, 0, 12.95)
        c.update(x=x, y=ground(x, z, w["seed"]), z=z, speed=0, a=-0.28)
        p.update(car="0", seat="seat_0", x=x, y=c["y"], z=z, a=c["a"], look=0.0)
        cfg["fov"] = 66
        view("loading", hud=True, third=True)
        print(haul.cargo_action(w, p, True))
        view("loaded", hud=True)
        car = w["cars"]["0"] = vehicle("truck", 0, 0, -65, True)
        car.update(running=True, gear=1)
        p.update(car="0", seat="seat_0", a=0, look=0, x=0, y=0, z=-65)
        cfg["detail"] = 0
        view("truck", hud=True, chart=True)
        car["gear"] = -1
        t.update(x=0, z=-55, a=0, y=0)
        view("hitch", hud=True)
        t["tow"] = "0"
        car["trailer"] = "2"
        view("trailer", hud=True)
        if width > 960:
            # A scaled view must not retain the map or any previous HUD pixels.
            def sample(clear):
                r.begin_drawing()
                r.clear_background(clear)
                scene.last_view = None
                scene.paint(w, p, False, cfg)
                r.rl_draw_render_batch_active()
                screen = r.load_image_from_screen()
                try:
                    return [
                        r.color_to_int(r.get_image_color(screen, x, y))
                        for x in range(width // 10, width // 4, 11)
                        for y in range(20, width // 5, 17)
                    ]
                finally:
                    r.unload_image(screen)
                    r.end_drawing()

            assert sample(r.WHITE) == sample(r.BLACK), "Previous frame visible through glass"
            print("Scaled cockpit redraw OK")
    finally:
        scene.clear()
        ui.close()


if __name__ == "__main__":
    width = int(sys.argv[1]) if len(sys.argv) > 1 else 960
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN | r.FLAG_MSAA_4X_HINT)
    r.init_window(width, width * 9 // 16, "Dustbound QA")
    try:
        run(width)
    finally:
        r.close_window()
