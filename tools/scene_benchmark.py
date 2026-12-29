"""Measure frame batches including GPU readback for representative play views."""

from statistics import median
from time import perf_counter

import pyray as r

from game import weather
from game.physics import vehicle
from game.render import Scene
from game.sim import new_world, player


def run():
    scene = Scene()
    w = new_world(44, 8)
    p = player("Test")
    w["people"]["0"] = p
    try:
        for detail in (0, 1, 2):
            options = {"fov": 68, "detail": detail}
            for name, a, z, night in (
                ("workshop", 0.48, 5, False),
                ("cockpit", 0, -61, False),
                ("road", 0, -61, False),
                ("night", 0, -61, True),
                ("storm", 0, -61, False),
            ):
                samples = []
                wet = name == "storm"
                w["tick"] = round((weather.front(44, 0)[0] + 60) * 60) if wet else 0
                c = w["cars"]["0"] = vehicle("sport" if wet else "truck", 0, 0, 0, True)
                scene.wide_mirror = wet
                driving = z < 0
                c.update(z=z if driving else 0, lights=night)
                p.update(
                    x=0 if driving else -3,
                    z=z,
                    a=a,
                    look=0 if driving else -0.186,
                    car="0" if driving else "",
                    seat="seat_0" if driving else "",
                )
                w["clock"] = 23 if night else 9
                for batch in range(6):
                    start = perf_counter()
                    for _ in range(14):
                        w["tick"] += 1
                        w["clock"] += 1 / 6000
                        if driving:
                            c["z"] -= 0.13
                            c["spin"] -= 0.13 / 0.49
                            p["z"] = c["z"]
                        r.begin_drawing()
                        scene.paint(w, p, name not in ("cockpit", "storm"), options)
                        r.end_drawing()
                    r.unload_image(r.load_image_from_screen())
                    if batch:
                        samples.append(14 / (perf_counter() - start))
                print(
                    detail,
                    name,
                    "median",
                    round(median(samples), 1),
                    "min",
                    round(min(samples), 1),
                    flush=True,
                )
    finally:
        scene.clear()


if __name__ == "__main__":
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_WINDOW_HIDDEN | r.FLAG_MSAA_4X_HINT)
    r.init_window(1280, 720, "Dustbound scene performance")
    try:
        run()
    finally:
        r.close_window()
