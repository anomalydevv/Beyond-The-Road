import pyray as r

from game.layout import ground, road
from game.physics import vehicle
from game.render import Scene
from game.sim import new_world, player

r.set_trace_log_level(4)
r.set_config_flags(r.FLAG_WINDOW_HIDDEN)
r.init_window(1080, 608, "Dustbound QA")
scene = Scene()
w = new_world(44)
p = player("QA")
w["people"]["0"] = p
s = {"fov": 68, "detail": 1}
for i, (x, y, z, a, l) in enumerate(
    [(0, 0, 5, 0, -0.18), (-4, 0, -5, 2.49, -0.16), (0, 0, -130, 0, 0), (0, 0, 10, 0, 0)]
):
    p.update(x=x, y=y, z=z, a=a, look=l)
    if i == 1:
        w["cars"]["0"] = vehicle("sedan", 0, 0, 0, True)
    if i == 2:
        p.update(x=road(z, 44), y=ground(road(z, 44), z, 44))
    for _ in range(2):
        r.begin_drawing()
        scene.paint(w, p, False, s)
        r.end_drawing()
    r.take_screenshot(f"preview/view{i}.png")
scene.clear()
r.close_window()
