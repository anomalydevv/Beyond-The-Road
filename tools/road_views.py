"""Reproducible game-camera, trailer and weather checks. No access to user saves."""

import math
import sys
from pathlib import Path

import pyray as r

from game import devices, disasters, haul, sim, weather
from game.layout import ROOF, ground, stop, world
from game.interaction import attached
from game.physics import STEP, step_car, vehicle
from game.render import Scene
from game.sim import new_world, player
from game.ui import UI, defaults


def run(width, root=Path("preview")):
    root.mkdir(exist_ok=True, parents=True)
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
        path = root / f"view_{name}{width}.png"
        previous = path.stat().st_mtime_ns if path.exists() else None
        r.take_screenshot(str(path))
        r.end_drawing()
        if path.stat().st_mtime_ns == previous or not path.stat().st_size:
            raise OSError(f"Görüntü kaydedilemedi • {path}")

    try:
        c = w["cars"]["0"] = vehicle("sport", 0, 0, -65, True)
        c.update(running=True, gear=3, rpm=3150, speed=24, lights=True)
        c["rust"] = {s: 0.0 for s in c["parts"] + ["body"]}
        w["cars"]["1"] = vehicle("pickup", -0.6, 0, -55, True)
        w["cars"]["1"]["lights"] = True
        p.update(x=0, z=-65, car="0", seat="seat_0", a=0, look=0)
        w["tick"] = 3000
        view("cockpit", hud=True)
        w["clock"] = 23
        p.update(look=-0.28, a=0.28)
        view("kabin_kapali")
        sim.action(w, p, "dome")
        view("kabin_acik")
        sim.action(w, p, "dome")
        p.update(look=0, a=0)
        w["clock"] = 11.5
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
        x, _, z = world(t, 0, 0, 14)
        c.update(x=x, y=ground(x, z, w["seed"]), z=z, speed=0, a=t["a"], gear=1)
        p.update(car="", seat="", x=x + 2.5, y=c["y"], z=t["z"] + 6, a=0, look=0.0)
        haul.cargo_action(w, p, False)
        assert t["ramp"]
        p.update(car="0", seat="seat_0", x=x, z=z)
        cfg["fov"] = 66
        view("loading", hud=True, third=True)
        ramp_view = False
        for _ in range(600):
            step_car(w, c, {"gas"} if c["z"] - t["z"] > 1.8 else {"hand"}, STEP)
            if not ramp_view and c["z"] - t["z"] <= 8:
                ramp_view = True
                view("ramp", (x + 8, t["y"] + 3, t["z"] + 14), (x, t["y"] + 1.5, t["z"] + 7))
                p.update(car="0", seat="seat_0", a=0, look=0)
        print(haul.cargo_action(w, p, True))
        assert t["vehicle"] == "0"
        view("loaded", (x + 1, t["y"] + 3, t["z"] + 12), (x, t["y"] + 2, t["z"]))
        w["trailers"]["2"] = t = haul.transporter(w["seed"])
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
        cfg.update(detail=1, fov=66)
        w = new_world(44, 2)
        p = w["people"]["0"] = player("Yolcu")
        w["items"].clear()
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, -90, True)
        c["parts"].append(ROOF)
        c["rust"] = {s: 0.0 for s in c["parts"] + ["body"]}
        x, y, z = attached(c, "fuel")
        p.update(x=x+1.5, z=z, a=-math.pi/2, look=math.atan2(y-1.65, 1.5))
        p.update(hold=sim.item(w, "fuel", "sedan", (x+1, 1, z)), dose=4)
        sim.action(w, p, "fill")
        for _ in range(44):
            sim.tick(w, {"0": ["flow"]})
        assert p["pour"] and p["poured"] > 2
        view("dolum", hud=True)
        sim.tick(w, {})
        sim.action(w, p, "drop")
        p["hold"] = sim.item(w, "rifle", "sedan", sim.held_position(p))
        sim.enter(w, p, "0", ROOF)
        p.update(a=-0.44, look=-0.08)
        for _ in range(97):
            sim.tick(w, {})
        q = w["people"]["1"] = player("Sürücü")
        p, passenger = q, p
        view("cati", (3.33, 2.41, -93.35), (0, 1.4, -90), hud=False)
        del w["people"]["1"]
        p = passenger
        w["tick"] = round((weather.front(44, 0)[0]+58)*60)
        disasters.start(w, p, manual=True)
        for _ in range(240):
            sim.tick(w, {})
        t = w["tornado"]
        p.update(a=math.atan2(t["x"]-p["x"], p["z"]-t["z"]), look=0.21)
        sim.tick(w, {})
        view("hortum", hud=True)
        w.pop("tornado")
        w["tick"] = (363+44%14+28)*60
        p.update(a=0, look=0)
        sim.tick(w, {})
        view("kum_firtinasi", hud=True)
        w["tick"] = 0
        x, y, z, _ = stop(3, w["seed"])
        sim.populate(w, 3)
        c.update(x=x+13, y=y, z=z-5)
        p.update(a=-1.92, look=-0.115)
        for _ in range(10):
            sim.tick(w, {})
        view("kabile", hud=True)
        w["items"].pop(p["hold"])
        p.update(hold="", car="", seat="", grip=0, carry=0)
        p.pop("target", None)
        view("kamp", (x+4, y+2.9, z-10), (x-3, y+1.3, z-1))
        w = new_world(44, 2)
        p = w["people"]["0"] = player("Test")
        w.update(clock=11.5, tick=2000)
        cfg.update(fov=54, detail=2)
        view("satici", (8.1, 1.65, -15.2), (9.5, 1.44, -20.5))
        p.update(x=9.5, z=-18.25)
        devices.trade(w, p, tuple(devices.PRICES).index("mahmut"))
        c = w["cars"]["0"] = vehicle("poyraz", 0, 0, -65, True)
        c.update(paint="bluecan")
        c["rust"] = {s: 0 for s in ("body", *c["parts"])}
        view("onizleme", (0.55, 1.65, -68.25), attached(c, "hood"), hud=True)
        assert not c.get("stickers")
        sim.action(w, p, "use")
        assert c["stickers"]["hood"] == "mahmut"
        cfg.update(fov=40)
        view("mahmut", (-2.38, 3.12, -69.61), (0, 0.58, -65.91))
        view("kaput", (-0.36, 2.86, -67.92), (0, 0.74, -66.76))
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, -65, True)
        c.update(paint="redcan", stickers={"hood": "mahmut", "door_0": "spor", "door_2": "ekip"})
        c["rust"] = {s: 0 for s in ("body", *c["parts"])}
        view("kestrel", (-1.86, 3.45, -69.60), (0, 0.73, -66.08))
        view("kapi_foto", (-3.32, 0.92, -65), (0, 0.83, -65))
        p["hold"] = sim.item(w, "switch", "sedan", sim.held_position(p))
        cfg.update(fov=60)
        view("panel_ekle", (-2.1, 1.65, -65), (0, .97, -65.64), hud=True)
        switch = p["hold"]
        sim.action(w, p, "use")
        assert not p["hold"] and w["items"][switch]["panel"]
        lamp = sim.item(w, "spot", "sedan", (0, 1.7, -65))
        w["items"][lamp].update(weld=("cars", "0", 0, 1.69, .4, 0, 0))
        sim.tick(w, {})
        sim.action(w, p, "wrench")
        sim.action(w, p, "use")
        assert p.get("source") == switch
        view("kablo", (-2.62, 1.78, -63.6), (0, 1.69, -64.6), hud=True)
        sim.action(w, p, "use")
        assert w["items"][lamp]["control"] == switch
        view("bagli", (-2.62, 1.78, -63.6), (0, 1.33, -65.14), hud=True)
        sim.action(w, p, "wrench")
        sim.enter(w, p, "0", "seat_0")
        sim.action(w, p, "power")
        for _ in range(30):
            sim.tick(w, {})
        assert w["items"][lamp]["active"]
        p.update(a=.42, look=-.35)
        view("panel", hud=True)
        w["items"].clear()
        c = w["cars"]["0"] = vehicle("bike", 0, 0, -65, True)
        c["rust"] = {s: 0.0 for s in ("body", *c["parts"])}
        c["lights"] = True
        cfg.update(fov=36)
        view("r4", (2.15, 1.03, -66.76), (0, .595, -65))
        rider = w["people"]["1"] = player("Efe")
        sim.enter(w, rider, "0")
        for _ in range(20):
            sim.tick(w, {})
        view("binis", (3.02, 1.48, -66.97), (0, .9, -65))
        c.update(running=True, gear=1)
        for _ in range(99):
            sim.tick(w, {"1": ["gas", "auto", "duck"]})
        assert c["wheelie"] > .5
        view("tek_teker", world(c, 3.5, 1.03, -1.58), world(c, 0, 1.03, 0))
        for _ in range(40):
            sim.tick(w, {"1": ["gas", "auto", "right"]})
        assert c["roll"] < -.4
        view("viraj", world(c, 1.9, 1.12, -3.16), world(c, .4, .79, 0))
        del w["people"]["0"]
        p = rider
        for _ in range(27):
            sim.tick(w, {"1": ["auto"]})
        p.update(a=c["a"], look=-.145)
        cfg.update(fov=67)
        view("gidon", hud=True)
        view("takip", hud=True, third=True)
        w = new_world(44)
        p = w["people"]["0"] = player("Efe")
        sim.populate(w, 1)
        c = w["cars"]["r4"]
        cfg.update(fov=50)
        view("ilk_durak", world(c, 3.72, 2.3, -3.68), world(c, -.6, .45, 0))
        w = new_world(44)
        p = w["people"]["0"] = player("Test")
        w["items"].clear()
        w["clock"] = 10.5
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, -50, True)
        other = w["cars"]["1"] = vehicle("sedan", 0, 0, -55, True)
        c.update(speed=48, gear=4, running=True, paint="teal")
        other.update(a=math.pi/2, paint="goldcan")
        for car in (c, other):
            car["rust"] = {s: 0 for s in ("body", *car["parts"])}
        for i in range(36):
            sim.tick(w, {})
            if i == 10:
                view("darbe", (7.4, 2.65, -55.8), (0, 1.34, -56.8))
        assert w["moving"] and abs(other["flip"]) > 1.5
        view("takla", (9.2, 3.4, -63.8), (0, 2.17, -65))
        w = new_world(44, 2)
        p = w["people"]["0"] = player("Test")
        rider = w["people"]["1"] = player("Efe")
        w.update(clock=10.3, tick=1900)
        w["items"].clear()
        cfg.update(fov=34)
        c = w["cars"]["0"] = vehicle("sedan", 9, 0, -65, True)
        rider.update(carry=1, gait=0, x=0, z=-65, hold=sim.item(w, "rifle", "sedan", (0, 0, -65)))
        sim.tick(w, {})
        view("tutus", (2.27, 1.5, -65.8), (0, 1.21, -65.32))
        w["items"].clear()
        c.update(x=0, paint="teal", rust={s: 0 for s in ("body", *c["parts"])})
        c["open"]["door_0"] = .51
        rider.update(hold="", carry=0, x=-2.05, z=-65.62, a=math.pi/2, grip=1,
                     drag_car=("0", "door_0"), hand_side=1)
        sim.update_grip(w, rider, STEP)
        view("kavrama", (-2.7, 1.54, -63.44), (-1.79, 1.13, -65.48))
        c = w["cars"]["0"] = vehicle("bike", 0, 0, -50, True)
        other = w["cars"]["1"] = vehicle("sedan", 0, 0, -56, True)
        other.update(a=math.pi/2, paint="goldcan")
        sim.enter(w, rider, "0")
        c.update(speed=32, gear=3, running=True, roll=-.38, turn=.12, paint="teal")
        rider.update(sit=1, x=0, z=-50)
        view("omuz", (-1.2, 1.64, -51.72), (.25, 1.29, -50.18))
        for _ in range(19):
            sim.tick(w, {})
        assert rider.get("fall") and not rider["car"]
        x, y, z = (rider[k] for k in ("x", "y", "z"))
        view("savrulma", (x+5, y+1.9, z+2.4), (x, y+.65, z))
        del w["people"]["0"]
        p = rider
        cfg.update(fov=67)
        view("dusus", hud=True)
    finally:
        scene.clear()
        ui.close()


if __name__ == "__main__":
    width = int(sys.argv[1]) if len(sys.argv) > 1 else 960
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN | r.FLAG_MSAA_4X_HINT)
    r.init_window(width, width * 9 // 16, "Dustbound QA")
    try:
        run(width, Path(sys.argv[2]) if len(sys.argv) > 2 else Path("preview"))
    finally:
        r.close_window()
