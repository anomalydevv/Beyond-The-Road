"""Bozkır tractor, detachable flatbed and fifth-wheel constraint."""

from math import atan2, cos, hypot, pi, sin

from .layout import (
    MODELS,
    SLOTS,
    cabin,
    carbox,
    clamp,
    dist,
    ground,
    hit,
    obstacles,
    road,
    rotate,
    world,
)
from .mesh import BLACK, IRON, IVORY, ORANGE, PAINT, SILVER, WHITE, Geo

KINGPIN = -3.18
FIFTH = 3.02
DECK = 1.336
CHROME = 247


def trailer(seed):
    z = -178.0
    x = road(z, seed) - 12
    return {"x": x, "y": ground(x, z, seed), "z": z, "a": 0.0, "tow": "", "pitch": 0.0, "spin": 0.0}


def box(t):
    return t["x"], t["z"], 2.49, 7.14, t["a"]


def pin_distance(c, t):
    x, _, z = world(c, 0, 0, FIFTH)
    u, _, v = world(t, 0, 0, KINGPIN)
    return hypot(x - u, z - v)


def follow(t, c):
    x, _, z = world(c, 0, 0, FIFTH)
    # Aim at the previous effective tandem axle. Project the kingpin back
    # onto the fifth wheel so reversing and cornering never stretch the hitch.
    ax, _, az = world(t, 0, 0, 2.32)
    a = atan2(x - ax, az - z)
    delta = atan2(sin(a - c["a"]), cos(a - c["a"]))
    a = c["a"] + clamp(delta, -0.77, 0.77)
    return x + KINGPIN * sin(a), z - KINGPIN * cos(a), a


def hitch(w, key):
    c = w["cars"][key]
    if c["model"] != "truck":
        return "Dorse için çekici gerekli"
    if abs(c["speed"]) > 0.38 or c["flip"]:
        return "Çekiciyi tamamen durdur"
    if c.get("trailer"):
        t = w["trailers"][c["trailer"]]
        t["tow"] = ""
        c["trailer"] = ""
        return "Dorse ayrıldı • destek ayakları indi"
    available = [(pin_distance(c, t), i) for i, t in w.get("trailers", {}).items() if not t["tow"]]
    if not available:
        return "Boş dorse yok"
    gap, i = min(available)
    t = w["trailers"][i]
    if gap > 1.42:
        return f"Dorse pimine geri yanaş • {gap:.1f} m"
    if cos(c["a"] - t["a"]) < 0.79:
        return "Dorseyle aynı yöne hizalan"
    if not move(w, t, c):
        return "Dorse çevresinde yeterli yer yok"
    c["trailer"] = i
    t["tow"] = key
    return "Dorse kilitlendi"


def move(w, t, c, exclude=None):
    x, z, a = follow(t, c)
    axles = rotate(0, 2.32, a)
    y = ground(x + axles[0], z + axles[1], w["seed"])
    blocks = list(obstacles(w, z))
    blocks.extend(
        carbox(o) for o in w["cars"].values() if o is not c and o is not exclude and dist(c, o) < 18
    )
    for d in (-2.34, -1.14, 0, 1.14, 2.34):
        u, v = rotate(0, d, a)
        if any(hit(x + u, z + v, b, 1.175) for b in blocks):
            return False
    dy = y - (c["y"] - FIFTH * sin(c["pitch"]))
    t["pitch"] = atan2(-dy, 2.32 - KINGPIN)
    t["spin"] = (t["spin"] - ((t["z"] - z) * cos(a) + (x - t["x"]) * sin(a)) / 0.45) % (2 * pi)
    t.update(x=x, y=y + sin(t["pitch"]) * 2.32, z=z, a=a)
    return True


def tractor(g, detail):
    from .vehicles import dashboard, upper

    B, C, R = g.box, g.chamfer, g.rod
    paint = PAINT["truck"]
    f, e, r = cabin("truck")
    h = MODELS["truck"][2] / 2
    upper(g, "truck")
    if detail:
        dashboard(g, "truck")
    # Crew cab, deep footwells, steel ladder chassis and ribbed tool chest.
    C(0, 0.617, -0.071, 2.148, 0.554, 3.161, 0.056, IRON)
    B(0, 0.903, -0.094, 2.17, 0.069, 3.12, 0x392D21, 241)
    B(0, 1.152, f + 0.052, 2.28, 0.719, 0.096, paint, 254)
    B(0, 1.148, e - 0.044, 2.34, 0.742, 0.115, paint, 254)
    B(0, 0.979, 1.789, 1.315, 0.382, 0.439, 0x33424A)
    B(0, 0.747, 0, 1.316, 0.139, 6.9, BLACK)
    C(0, 0.891, -h + 0.092, 2.409, 1.094, 0.213, 0.065, paint, 254)
    C(0, 0.894, -h - 0.03, 1.378, 0.978, 0.112, 0.034, BLACK)
    for j in range(12):
        B(0, 0.451 + 0.081 * j, -h - 0.086, 1.346, 0.031, 0.033, SILVER, CHROME)
    C(0, 0.981, -h - 0.132, 0.26, 0.132, 0.041, 0.013, 0x244043)
    g.lettering("B", 0, 0.983, -h - 0.157, 0.017, WHITE, True)
    C(0, 0.438, -h - 0.086, 2.54, 0.262, 0.238, 0.058, IRON, CHROME)
    B(0, 0.482, -h - 0.211, 2.424, 0.055, 0.031, SILVER, CHROME)
    C(0, 0.548, h - 0.108, 2.404, 0.181, 0.153, 0.037, IRON)
    for i in (-1, 1):
        B(0, 0.44 if i < 0 else 0.556, i * (h + 0.231 if i < 0 else h - 0.015), 0.512, 0.15, 0.029, IVORY)
        g.lettering(
            "BZ 630", 0, 0.44 if i < 0 else 0.556, i * (h + 0.25 if i < 0 else h + 0.003), 0.017, BLACK, i < 0
        )
        B(i * 0.491, 0.622, 0, 0.168, 0.286, 7.084, IRON)
        B(i * 0.749, 1.108, (f - h) / 2, 0.243, 0.664, h + f - 0.134, BLACK)
        C(i * 0.05 + i * 0.983, 1.293, (f - h) / 2, 0.407, 0.455, h + f, 0.056, paint, 254)
        B(i * 1.234, 1.316, (f - h) / 2, 0.035, 0.094, h + f - 0.044, IVORY)
        B(i * 1.234, 1.24, (f - h) / 2, 0.035, 0.02, h + f - 0.044, IVORY)
        B(i * 1.078, 0.822, -h + 0.36, 0.285, 0.597, 0.559, paint, 254)
        B(i * 0.942, 1.261, -h - 0.043, 0.557, 0.377, 0.088, BLACK)
        B(i * 0.949, 0.843, -h - 0.037, 0.398, 0.145, 0.066, 0xD68820)
        B(i * 1.161, 0.974, 1.196, 0.147, 1.084, 0.659, paint, 254)
        B(i * 1.231, 1.316, 1.196, 0.024, 0.094, 0.65, IVORY)
        B(i * 1.231, 1.24, 1.196, 0.024, 0.02, 0.65, IVORY)
        B(i * 1.114, 0.39, -0.153, 0.294, 0.12, 3.02, BLACK)
        for j in range(2):
            mid = f + 1.278 * (j + 0.5)
            B(i * 1.226, 0.367, mid, 0.288, 0.052, 1.167, SILVER, CHROME)
            B(i * 1.163, 0.905, mid, 0.109, 0.058, 1.2, IRON)
            for k in (-1, 0, 1):
                B(i * (1.222 + 0.055 * k), 0.396, mid, 0.023, 0.014, 1.091, BLACK)
        B(i * 1.148, 0.969, f + 1.278, 0.119, 1.121, 0.105, paint, 254)
        for j in (0, 1):
            z = SLOTS["truck"][f"wheel_{j * 2}"][2]
            R((i * 0.34, 0.49, z), (i * 1.112, 0.49, z), 0.102, IRON, 10)
            R((i * 0.973, 0.49, z), (i * 1.071, 0.49, z), 0.226, SILVER, 16, CHROME)
            for k in range(14):
                a = k * pi / 14
                b = (k + 1) * pi / 14

                def point(u, t, z=z, i=i):
                    return (i * u, 0.49 + 0.572 * sin(t), z + 0.572 * cos(t))

                g.face([point(0.813, a), point(1.296, a), point(1.296, b), point(0.813, b)], BLACK)
                R(point(1.293, a), point(1.293, b), 0.039, IRON if j else paint, 6, 254 if not j else 255)
            B(i * 1.051, 0.316, z + 0.553, 0.475, 0.395, 0.041, BLACK)
        R((i * 0.89, 0.672, 0.132), (i * 0.89, 0.672, 1.473), 0.298, 0x868F8F, 12, CHROME)
        for z in (0.289, 1.29):
            R((i * 0.89, 0.672, z), (i * 0.89, 0.672, z + 0.068), 0.311, BLACK, 12)
        R((i * 0.982, 0.587, 1.689), (i * 0.982, 3.177, 1.689), 0.091, IRON, 12, CHROME)
        R((i * 0.982, 0.976, 1.689), (i * 0.982, 2.48, 1.689), 0.125, SILVER, 12, CHROME)
        for z in (1.11, 2.32):
            B(i * 0.988, z, 1.58, 0.138, 0.066, 0.26, IRON)
        R((i * 0.982, 3.177, 1.689), (i * 0.982, 3.182, 1.689), 0.074, BLACK, 12)
        B(i * 0.862, 0.665, h - 0.083, 0.497, 0.257, 0.156, BLACK)
        for j, c, t in ((-1, 0xD6DACD, 232), (0, 0xB02219, 244), (1, ORANGE, 255)):
            B(i * (0.856 + j * 0.145), 0.674, h + 0.003, 0.129, 0.181, 0.035, c, t)
    # Filler neck sits outside the right-hand step.
    R((1.072, 0.817, 1.04), (1.254, 0.917, 1.04), 0.105, BLACK, 12)
    R((1.254, 0.917, 1.04), (1.281, 0.917, 1.04), 0.086, SILVER, 12, CHROME)
    B(1.293, 0.917, 1.04, 0.026, 0.044, 0.13, BLACK)
    R((0, 0.763, FIFTH), (0, 1.08, FIFTH), 0.279, IRON, 12)
    R((0, 1.079, FIFTH), (0, 1.188, FIFTH), 0.446, BLACK, 16)
    R((0, 1.186, FIFTH), (0, 1.192, FIFTH), 0.132, SILVER, 12, CHROME)
    C(0, r + 0.121, -0.04, 2.052, 0.19, 2.387, 0.082, paint, 254)
    for j in range(-3, 4):
        B(j * 0.291, r + 0.122, -1.216, 0.124, 0.064, 0.092, 0xEE9A28, 252)


def tyre(side, near):
    from .vehicles import component, road_wheel, scale

    g = (component if near else road_wheel)("van", "wheel_0" if side < 0 else "wheel_1")
    scale(g, 0.45 / 0.36)
    return g


def flatbed(towed):
    g = Geo()
    B, R = g.box, g.rod
    B(0, 1.247, 0, 2.496, 0.122, 7.126, IRON)
    for i in range(-6, 7):
        B(i * 0.191, 1.321, 0, 0.183, 0.03, 7.12, 0xA17C52, 242)
    for j in range(-4, 5):
        B(0, 1.138, j * 0.757, 2.234, 0.095, 0.138, IRON)
    for side in (-1, 1):
        B(side * 0.584, 1.016, 0.431, 0.115, 0.332, 5.88, BLACK)
        B(side * 1.238, 1.392, 0, 0.071, 0.178, 7.166, 0x287577)
        for j in range(-4, 5):
            B(side * 1.273, 1.376, j * 0.813, 0.034, 0.082, 0.379, IVORY if j % 2 else ORANGE, 250)
            B(side * 1.221, 1.601, j * 0.82, 0.066, 0.481, 0.074, IRON)
        B(side * 1.221, 1.856, 0, 0.069, 0.068, 7.134, SILVER, CHROME)
        B(side * 0.813, 0.875, -1.28, 0.171, 0.649, 0.196, IRON)
        if not towed:
            B(side * 0.813, 0.329, -1.28, 0.124, 0.62, 0.134, SILVER, CHROME)
            B(side * 0.813, 0.044, -1.28, 0.312, 0.088, 0.328, BLACK)
        B(side * 0.913, 0.922, 3.395, 0.523, 0.412, 0.055, BLACK)
        B(side * 0.927, 1.047, 3.443, 0.376, 0.122, 0.043, 0xBD2317, 244)
        B(side * 1.072, 1.718, -3.523, 0.077, 0.809, 0.098, IRON)
    for z in (1.744, 2.869):
        R((-1.119, 0.45, z), (1.119, 0.45, z), 0.084, IRON)
    for h in (1.423, 1.622, 1.821, 2.02):
        B(0, h, -3.523, 2.391, 0.166, 0.084, 0x286D71)
    R((0, 1.058, KINGPIN), (0, 1.198, KINGPIN), 0.076, SILVER, 10, CHROME)
    B(0, 0.535, 3.438, 2.26, 0.141, 0.131, IRON)
    B(0, 0.554, 3.518, 0.508, 0.134, 0.037, IVORY)
    g.lettering("DR 180", 0, 0.554, 3.543, 0.017, BLACK)
    return g
