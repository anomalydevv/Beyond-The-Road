"""Shared coordinates in metres. North is -Z, yaw increases clockwise."""

from functools import lru_cache
from math import cos, hypot, pi, sin
from random import Random

CARS = {
    # name, width, length, mass kg, peak torque, gear ratios, final drive, seat count
    "truck": ("Bozkır 630", 2.48, 8.04, 4830, 810, (5.1, 3.85, 2.92, 2.22, 1.72, 1.35, 1.08, 0.87), 4.38, 8),
    "sedan": ("Kestrel 78", 1.84, 4.55, 1240, 164, (3.6, 2.1, 1.42, 1, 0.81), 3.85, 4),
    "wagon": ("Sahil 84", 1.86, 4.82, 1420, 186, (3.4, 2.1, 1.4, 1, 0.8), 4.1, 5),
    "pickup": ("Toros X", 1.98, 5.12, 1780, 256, (4.1, 2.4, 1.5, 1, 0.83), 4.3, 2),
    "poyraz": ("Poyraz V12", 1.96, 4.56, 1460, 635, (3.3, 2.19, 1.61, 1.28, 1.03, 0.85, 0.71), 3.6, 2),
    "sport": ("Sirok GT", 1.96, 4.56, 1390, 495, (3.48, 2.27, 1.66, 1.28, 1.03, 0.84), 3.74, 2),
    "van": ("Atlas 8", 2.1, 5.82, 2110, 264, (4.3, 2.5, 1.58, 1.1, 0.88), 4.5, 8),
}
MODELS = {
    **CARS,
    "bike": ("Yelkovan R4", 0.81, 2.13, 252, 119, (2.83, 2.14, 1.73, 1.43, 1.22, 1.04), 3.14, 1),
}
NAMES = {
    "switch": "Şalter",
    "jet": "Jet motoru",
    "rocket": "Roket",
    "wrench": "İngiliz anahtarı",
    "spot": "Projektör",
    "redcan": "Kırmızı sprey",
    "bluecan": "Mavi sprey",
    "greencan": "Yeşil sprey",
    "goldcan": "Sarı sprey",
    "whitecan": "Beyaz sprey",
    "blackcan": "Siyah sprey",
    "race": "Damalı bayrak",
    "bolt": "Şimşek",
    "cleaner": "Çıkartma sökücü",
    "mahmut": "Mahmut",
    "ismail": "İsmail",
    "baran": "Baran",
    "spor": "Spor",
    "ekip": "Ekip",
    "ibo": "İbo",
    "ibo2": "İbo 2",
    "food": "Konserve",
    "medkit": "Sağlık kiti",
    "pistol": "Tabanca",
    "rifle": "Tüfek",
    "smg": "Tarayıcı",
    "nitro": "Nitro tüpü",
    "sandpaper": "Zımpara",
    "motor": "Motor",
    "battery": "Akü",
    "radiator": "Radyatör",
    "wheel": "Tekerlek",
    "door": "Kapı",
    "hood": "Kaput",
    "trunk": "Bagaj",
    "glass": "Ön cam",
    "rear": "Arka cam",
    "seat": "Koltuk",
    "lamp": "Far",
    "fuel": "Benzin",
    "coolant": "Antifriz",
    "oil": "Motor yağı",
}
ENGINES = {4: (0.76, 0.76), 8: (1.0, 1.0), 12: (1.29, 1.32), 16: (1.58, 1.65)}
FACTORY = {"bike": 4, "poyraz": 12, "sport": 8, "truck": 8, "van": 8, "pickup": 8, "sedan": 4, "wagon": 4}
FLUIDS = ("fuel", "coolant", "oil")
CAN_CAPS = {"fuel": 25, "coolant": 7, "oil": 7}
CAPS = {"fuel": 55, "coolant": 7, "oil": 5}
MARKETS = (0, 5)
GARAGE_VENDOR = (9.5, -20.5)
HOUSES = (3, 9, 10, 11)
# Relative centres and footprints are shared by the model and collision checks.
FURNITURE = {
    "sofa": (-3.65, 10.73, 3.09, 1.08),
    "table": (-3.65, 8.85, 1.85, 0.82),
    "cabinet": (4.86, 10.98, 1.52, 0.68),
    "bed": (3.54, 8.37, 1.68, 2.25),
}
STOPS = (
    "Benzinlik",
    "Tamirhane",
    "Hurdalık",
    "Terk edilmiş ev",
    "Depo",
    "Dinlenme tesisi",
    "Yıkık ev",
    "Terk edilmiş bina",
    "Saha kliniği",
    "Kütük dağ evi",
    "Teraslı villa",
    "Çiftlik evi",
)


def clamp(v, a, b):
    return max(a, min(b, v))


def rotate(x, z, a):
    return x * cos(a) - z * sin(a), x * sin(a) + z * cos(a)


def dist(a, b):
    return hypot(a["x"] - b["x"], a["z"] - b["z"])


def world(car, x, y, z):
    dx, dz = rotate(x, z, car["a"])
    return car["x"] + dx, car["y"] + y, car["z"] + dz


def service_lid(model, slot):
    return "trunk" if model == "poyraz" and slot in ("motor", "oil") else "hood"


def part(slot):
    return slot.split("_")[0]


def road(z, seed):
    d = max(0, abs(z) - 75)
    t = min(1, d / 360)
    blend = t * t * (3 - 2 * t)
    return (34 * sin(d / 175) + 12 * sin(d / 74 + seed % 30) + 88 * sin(d / 410)) * blend


def grade(z):
    d = max(0, abs(z) - 75)
    t = min(1, d / 200)
    return t * t * (3 - 2 * t) * (5 * sin(d / 130) + 2 * sin(d / 58))


def terrain(x, z, seed):
    edge = clamp((abs(x - road(z, seed)) - 6) / 28, 0, 1) if z < 0 else 1
    if abs(z) < 35 and abs(x) < 32:
        return 0.0
    return grade(z) + edge * clamp(max(abs(z) - 35, abs(x) - 32) / 40, 0, 1) * (
        1.7 * sin(x * 0.075 + z * 0.036) + 1.2 * sin(z * 0.09 - x * 0.045)
    )


@lru_cache(maxsize=64)
def stop(n, seed):
    z = -n * (420 if abs(n) <= 2 else 530)
    x = road(z, seed) + (-18 if n % 2 else 18)
    # Keep existing service stops in place when adding residential variants.
    cycle, kind = divmod(abs(n) - 1, 9)
    if kind == 3:
        kind = (3, 9, 10, 11)[(cycle + seed) % 4]
    if kind in HOUSES or kind in (6, 7):
        # Leave a level pad behind sharp bends without moving the road.
        side = -1 if n % 2 else 1
        x += side * max(0, 15 - side * (x - road(z + 12, seed)))
    return x, terrain(x, z, seed), z, kind


BIOMES = ("Kum denizi", "Çam vadisi", "Karlı geçit")


def biome(z):
    return max(0, int((160 - z) // 800)) % len(BIOMES)


def bridge_distance(z):
    return abs((z + 640 + 1060) % 2120 - 1060) if z < 0 else 1060


def ground(x, z, seed):
    raw = terrain(x, z, seed)
    offset = abs(x - road(z, seed))
    if abs(z + 178) < 23 and offset > 6:
        centre = road(-178, seed) + (-12 if x < road(-178, seed) else 14)
        edge = clamp(max(abs(x - centre) - 4.5, abs(z + 178) - 16, 10 - offset) / 4, 0, 1)
        raw = raw * edge + terrain(centre, -178, seed) * (1 - edge)
    if abs(z) < 390 or offset <= 6:
        return raw
    gap = bridge_distance(z)
    if gap < 40:
        return raw - 9 * min(1, (offset - 6) / 5) * min(1, (40 - gap) / 12)
    n = round(-z / 530)
    if abs(z) < 1000:
        n = -round(z / 420)
    if not n:
        return raw
    px, py, pz, _ = stop(n, seed)
    # Level the forecourt and the entire footprint, then feather the banks.
    edge = max(abs(x - px) - 8.0, abs(z - pz - 4.0) - 10.0)
    # Keep the house level even where a bend approaches its far corner.
    shoulder = clamp(abs(px - road(z, seed)) - 13.5, 1.0, 5.0)
    blend = max(clamp(edge / 5.0, 0.0, 1.0), clamp(1 - (offset - 6) / shoulder, 0.0, 1.0))
    return py + (raw - py) * blend * blend * (3.0 - 2.0 * blend)


# Keep stop IDs and coordinates stable. The 35-slot cycle drifts against the nine
# stop types, leaving 530–2650 m between sites without losing a service type.
SITES = frozenset((1, 3, 4, 7, 8, 13, 15, 18, 20, 22, 25, 28, 31, 34))


def stop_slots(z):
    # Reserve old forecourts for saves whose players already visited them.
    i = round(-z / 530)
    return range(max(1, i - 2), i + 3)


def nearby(z, route=1):
    return [n for n in stop_slots(z) if n < route or n % 35 in SITES]


def barricades(camp):
    side = camp["side"]
    x, z = camp["x"], camp["z"]
    yield x + side * 5.3, z - 6.4, 3.08, 0.37, 0.18 * side
    yield x + side * 7.3, z - 1.1, 3.08, 0.37, pi / 2
    yield x + side * 5.2, z + 3.8, 3.08, 0.37, -0.25 * side


def cabin(model):
    return {
        "bike": (-0.5, 0.48, 1.16),
        "truck": (-1.684, 1.52, 3.36),
        "poyraz": (-0.963, 1.31, 1.385),
        "sport": (-0.963, 1.31, 1.385),
        "sedan": (-0.98, 1.34, 1.53),
        "wagon": (-1.06, 2.34, 1.63),
        "pickup": (-1.15, 0.40, 1.77),
        "van": (-1.38, 2.84, 2.32),
    }[model]


# Glass rake at the roof, height of the waist and the length of each opening.
# These dimensions are also used by the door collision and picking code.
PROFILE = {
    "bike": (0, 0, 0.8, 0),
    "truck": (0.38, 0.074, 1.522, 1.278),
    "poyraz": (0.652, 0.638, 0.862, 1.681),
    "sport": (0.652, 0.638, 0.862, 1.681),
    "sedan": (0.49, 0.43, 1.015, 0.98),
    "wagon": (0.52, 0.16, 1.015, 1.06),
    "pickup": (0.39, 0.065, 1.065, 1.24),
    "van": (0.41, 0.085, 1.155, 1.21),
}
HATCH = ("wagon", "van")


def slots(model):
    if model == "bike":
        return {
            "motor": (0, 0.461, -0.045), "battery": (0, 0.623, 0.28),
            "radiator": (0, 0.542, -0.332), "seat_0": (0, 0.804, 0.205),
            "wheel_0": (0, 0.314, -0.717), "wheel_1": (0, 0.325, 0.717),
            "lamp_0": (-0.129, 0.876, -0.886), "lamp_1": (0.129, 0.876, -0.886),
        }
    _, w, l, *_, count = MODELS[model]
    h = l / 2
    start, end, roof = cabin(model)
    _, rake, waist, span = PROFILE[model]
    trunk = (0, waist, end)
    if model in HATCH:
        trunk = (0, roof - 0.05, end - rake)
    if model == "pickup":
        trunk = (0, 0.557, h - 0.052)
    out = {
        "motor": (0, 0.645, -h + 0.735),
        "battery": (0.54, 0.745, -h + 0.812),
        "radiator": (0, 0.632, -h + 0.212),
        "hood": (0, waist, start),
        "trunk": trunk,
        "glass": (0, waist, start),
        "rear": (0, waist, end),
    }
    for i, k in enumerate((-1, 1)):
        out["lamp_" + str(i)] = (k * (w / 2 - 0.286), waist - 0.263, -h)
        for j in range(2):
            out["wheel_" + str(i + 2 * j)] = (k * w * 0.45, 0.36, (0.63 if j else -0.63) * h)
            if not j or count > 2:
                out["door_" + str(i + 2 * j)] = (k * (w / 2 - 0.03), 0.413, start + j * span)
    for i in range(count):
        if i < 2:
            x, z = (-0.43 if not i else 0.43), start + 0.755
        else:
            x, z = (
                ((i - 2) % 3 - 1) * 0.55,
                start + (1.69 if model == "sedan" else 1.83) + (i - 2) // 3 * 0.98,
            )
            if count == 4:
                x = -0.43 if i == 2 else 0.43
        out["seat_" + str(i)] = (x, 0.43 + (waist - 1.015), z)
    if model in ("sport", "poyraz"):
        out.update(
            motor=(0, 0.491, -1.545),
            battery=(0.521, 0.528, -1.306),
            radiator=(0, 0.413, -2.021),
            lamp_0=(-0.701, 0.593, -2.197),
            lamp_1=(0.701, 0.593, -2.197),
        )
    if model == "poyraz":
        out["motor"] = (0, 0.485, 1.65)
    if model == "truck":
        out.update(
            trunk=(0, 1.215, 1.94),
            motor=(0, 1.077, -2.98),
            battery=(0.671, 1.163, -2.79),
            radiator=(0, 1.071, -3.656),
        )
        for k, (x, y, z) in out.copy().items():
            if part(k) == "wheel":
                out[k] = (x, 0.49, z)
    return out


CAR_SLOTS = {m: slots(m) for m in CARS}
SLOTS = {**CAR_SLOTS, "bike": slots("bike")}
ROOF = "seat_roof"


def bike_transform(c):
    # Pitch about the rear axle. The rear contact patch stays planted during a wheelie.
    _, height, depth = SLOTS["bike"]["wheel_1"]
    lift = c.get("wheelie", 0.0)
    pitch = c["pitch"] + lift
    roll = c["roll"] + c["flip"]
    if c.get("motion"):
        return c["x"], c["y"], c["z"], c["a"], pitch, roll
    axle = height * cos(roll)
    dy = axle * (cos(c["pitch"]) - cos(pitch)) + depth * (sin(pitch) - sin(c["pitch"]))
    dz = axle * (sin(c["pitch"]) - sin(pitch)) + depth * (cos(c["pitch"]) - cos(pitch))
    return (*world(c, 0, dy + .078 * (1 - cos(roll)), dz), c["a"], pitch, roll)


def body_point(c, x, y, z):
    """Match the chassis transform for mounted parts, including a lifted front wheel."""
    if c.get("model") == "bike":
        bx, by, bz, yaw, pitch, roll = bike_transform(c)
    else:
        bx, by, bz = c["x"], c["y"], c["z"]
        yaw, pitch = c["a"], c["pitch"]
        roll = c.get("roll", 0) + c.get("flip", 0)
    x, y = rotate(x, y, roll)
    y, z = rotate(y, z, pitch)
    x, z = rotate(x, z, yaw)
    return bx + x, by + y, bz + z


def seat_base(model, seat):
    if seat != ROOF:
        return SLOTS[model][seat]
    front, rear, roof = cabin(model)
    rake, back = PROFILE[model][:2]
    return 0, roof + 0.29, (front + rake + rear - back) / 2


def required(model):
    if model == "bike":
        return ["motor", "battery", "wheel_0", "wheel_1", "seat_0"]
    return ["motor", "battery", "wheel_0", "wheel_1", "wheel_2", "wheel_3", "seat_0"]


def missing(c):
    return [k for k in required(c["model"]) if k not in c["parts"]]


# Solid geometry, shared by collision, interaction rays and the workshop model.
WALLS = [
    (0, 13, 36, 0.3),
    (-18, 0, 0.3, 26),
    (18, 0, 0.3, 26),
    (-11, -13, 14, 0.3),
    (11, -13, 14, 0.3),
    (-6, 10, 0.24, 6),
    (6, 10, 0.24, 6),
]
for i in (-12, 0, 12):
    WALLS.extend([(i - 3.5, 7, 5, 0.22), (i + 3.5, 7, 5, 0.22)])
BENCHES = [(-16, z) for z in (-8, -2, 4)] + [(16, z) for z in (-8, -2, 4)]
CRATES = [(-15, 10), (-9, 10), (15, 10), (9, 10), (-4, 11), (4, 11)]
POSTS = [(x, z) for x in (-7, 7) for z in (-10, 0, 6)]
SOLID = (
    WALLS
    + [(x, z, 1.45, 3.65) for x, z in BENCHES]
    + [(x, z, 2, 1.25) for x, z in CRATES]
    + [(x, z, 0.48, 0.48) for x, z in POSTS]
    + [(x, -11.51, 0.55, 1.73) for x in (-16, 16)]
    + [
        (-11, 3, 1.4, 0.65),
        (11, 3, 1.4, 0.65),
        (*GARAGE_VENDOR, 4.35, 2.26),
        (-14, -19, 0.18, 0.18),
        (14, -19, 0.18, 0.18),
        (-14, -14, 0.18, 0.18),
        (14, -14, 0.18, 0.18),
        (16, 17, 4, 4),
    ]
)
# hinge name, pivot x/z, leaf width, rotation sign
LEAVES = {"room" + str(i): (i - 1, 7, 2, -1) for i in (-12, 0, 12)}
LEAVES.update(
    {
        "left": (-4, -13, 4, -1),
        "right": (4, -13, -4, 1),
        "locker": (-11.7, 2.65, 1.4, -1),
        "drawer": (10.32, 2.65, 1.36, 0),
    }
)


def leaf(k, t):
    x, z, w, sign = LEAVES[k]
    a = sign * t * pi * 0.49
    return x + w * 0.5 * cos(a), z + w * 0.5 * sin(a) - (0.52 * t if not sign else 0), a, abs(w)


@lru_cache(maxsize=32)
def scenery(index, seed):
    # Collision geometry is identical across all clients, even on low settings.
    rng = Random(index * 913 + seed)
    start = index * 256
    props = []
    for i in range(205):
        z = rng.uniform(start, start + 256)
        if abs(z) < 39:
            continue
        offset = rng.choice((-1, 1)) * rng.uniform(9, 150)
        if abs(z + 178) < 21 and -25 < offset < 25:
            continue
        if abs(offset) < 32 and any(abs(stop(n, seed)[2] - z) < 16 for n in stop_slots(z)):
            continue
        size = 0 if i % 5 == 0 else rng.uniform(0.32, 1.65)
        tint = rng.choice((0xBE8153, 0xB7784E, 0x99734C)) if size else 0
        props.append((i, z, offset, size, tint))
    return tuple(props)


@lru_cache(maxsize=128)
def landscape_colliders(section, seed):
    boxes = []
    zmid = section * 16 + 8
    if bridge_distance(zmid) < 48:
        for z in range(zmid - 15, zmid + 16, 2):
            if bridge_distance(z) < 32:
                for side in (-1, 1):
                    boxes.append((road(z, seed) + side * 5.45, z, 0.32, 2.1, 0))
    for index in range((zmid - 15) // 256, (zmid + 15) // 256 + 1):
        for i, z, offset, size, _ in scenery(index, seed):
            if i >= 85 or abs(z - zmid) > 15 or 0 < size < 0.85:
                continue
            width = 1.22 * size if size else 0.28
            boxes.append((road(z, seed) + offset, z, width, width, 0))
    return boxes


def pole_offset(z, seed):
    x = road(z, seed) + 7
    for n in stop_slots(z):
        sx, _, sz, _ = stop(n, seed)
        if 4 < z - sz < 14 and abs(sx - x) < 6.65:
            return 5.47
    return 7


def obstacles(w, z):
    yield from landscape_colliders(int(z // 16), w["seed"])
    if abs(z) < 36:
        for x, p, s, d in SOLID:
            yield x, p, s, d, 0
        for k, t in w["doors"].items():
            x, p, a, s = leaf(k, t)
            yield x, p, s, 0.12, a
    for n in nearby(z, w.get("route", 1)):
        x, _, p, kind = stop(n, w["seed"])
        if abs(z - p) < 32:
            camp = w.get("camps", {}).get(str(n))
            if camp:
                yield from barricades(camp)
            if kind == 2:
                for side in (-1, 1):
                    yield x + side * 5, p, 1.02, 1.02, 0
            if kind in HOUSES:
                for side in (-1, 1):
                    yield x + side * 5.9, p + 9, 0.2, 6, 0
                    yield x + side * 3.45, p + 6, 5.1, 0.22, 0
                yield x, p + 11.9, 12, 0.2, 0
                for u, v, width, depth in FURNITURE.values():
                    yield x + u, p + v, width, depth, 0
            elif kind in (6, 7):
                for side in (-1, 1):
                    yield x + side * 5.88, p + 9, 0.23, 6, 0
                    yield x + side * 3.5, p + 6, 5, 0.32, 0
                yield x, p + 11.94, 12, 0.18, 0
            elif kind in MARKETS:
                for side in (-1, 1):
                    yield x + side * 5.9, p + 9, 0.2, 6, 0
                    yield x + side * 3.55, p + 6, 4.9, 0.2, 0
                    yield x + side * 4.85, p + 9, 1, 4, 0
                yield x, p + 11.9, 12, 0.2, 0
                yield x, p + 10.53, 4.2, 2.1, 0
            else:
                yield x, p + 9, 12, 6, 0
            if kind == 11:
                for post in (-5.82, -1.44, 1.44, 5.82):
                    yield x + post, p + 5.55, 0.135, 0.135, 0
            if kind not in (0, 1, 5):
                continue
            for b in (-1, 1):
                yield (x + 5 * b, p, 0.84, 0.69, 0) if kind == 0 else (x + 5 * b, p, 0.35, 0.35, 0)
    for i in range(round(z / 38) - 1, round(z / 38) + 2):
        p = i * 38
        if p < -35:
            yield road(p, w["seed"]) + pole_offset(p, w["seed"]), p, 0.28, 0.28, 0


def hit(x, z, box, r=0.32):
    bx, bz, s, d, a = box
    if abs(x - bx) + abs(z - bz) > s + d + r * 2:
        return False
    dx, dz = rotate(x - bx, z - bz, -a)
    return abs(dx) < s / 2 + r and abs(dz) < d / 2 + r


def panel(c, s, t):
    x, _, z = SLOTS[c["model"]][s]
    a = t * (1.28 if x < 0 else -1.28)
    span = PROFILE[c["model"]][3]
    u, _, v = world(c, x - span / 2 * sin(a), 0, z + span / 2 * cos(a))
    return u, v, 0.09, span, c["a"] + a


def brake_lever(c):
    """Return the console pivot, elevation and grip centre in car coordinates."""
    m = c["model"]
    front = cabin(m)[0]
    x, y, z = -0.109, PROFILE[m][2] - 0.274, front + 0.933
    if m in ("sport", "poyraz"):
        x, y, z = -0.108, 0.60, front + 0.933
    pivot = (x, y, z)
    angle = 0.12 + 0.68 * c.get("lever", 0)
    return pivot, angle, (x, y + 0.226 * sin(angle), z - 0.226 * cos(angle))


def hinged_pose(c, s):
    """Position and pitch shared by the visible panel and its interaction target."""
    m = c["model"]
    x, y, z = SLOTS[m][s]
    if s == "hood":
        return x, y, z, c["open"].get(s, 0) * 1.09
    t = c["open"].get("trunk", 0)
    tilt = t * ({"pickup": 1.54, "sedan": -1.18, "poyraz": -1.22, "sport": -1.22}.get(m, -1.72))
    if s == "trunk":
        return x, y, z, tilt
    if s == "rear" and m in HATCH and "trunk" in c["parts"]:
        _, hy, hz = SLOTS[m]["trunk"]
        dy, dz = rotate(y - hy, z - hz, tilt)
        return x, hy + dy, hz + dz, tilt
    return x, y, z, 0


def panel_center(c, s):
    m = c["model"]
    front, end, roof = cabin(m)
    rake, back, waist, _ = PROFILE[m]
    x, y, z, a = hinged_pose(c, s)
    h = MODELS[m][2] / 2
    if s == "hood":
        dy, dz = 0, -(h + front) / 2
    elif s == "trunk":
        if m in ("sedan", "sport", "poyraz"):
            dy, dz = 0, (h - end) / 2
        elif m == "pickup":
            dy, dz = 0.25, 0
        elif m == "truck":
            dy, dz = 0, 0.36
        else:
            dy, dz = (waist + 0.55) / 2 - y, back
    else:
        dy, dz = (roof - waist - 0.05) / 2, (rake if s == "glass" else -back) / 2
    dy, dz = rotate(dy, dz, a)
    return x, y + dy, z + dz


def carbox(c):
    if c.get("motion"):
        h = cabin(c["model"])[2]
        width, length = MODELS[c["model"]][1:3]
        x, _, z = body_point(c, 0, h/2, 0)
        r, p = c["roll"] + c["flip"], c["pitch"]
        span = width*abs(cos(r)) + h*abs(sin(r))
        depth = length*abs(cos(p)) + abs(sin(p))*(width*abs(sin(r)) + h*abs(cos(r)))
        return x, z, span, depth, c["a"]
    return c["x"], c["z"], *MODELS[c["model"]][1:3], c["a"]


def spawn_points(model, seed):
    rng = Random(seed)
    floor_spots = [
        (x, 0, z) for x in (-13, -9, -5, 5, 9, 13) for z in (-9, -5, -1, 4) if not (abs(x) == 9 and z == 4)
    ]
    outside = [(x, 0, -16) for x in (-14, -10, -6, 6, 10, 14)]
    small = [(x, 1.02, z + o) for x, z in BENCHES for o in (-1, 1)]
    small.extend((x, 0.92, z) for x, z in CRATES if abs(x) > 5)
    for pool in (floor_spots, outside, small):
        rng.shuffle(pool)
    for slot in list(SLOTS[model]) + list(FLUIDS):
        k = part(slot)
        if k in ("battery", "lamp") + FLUIDS:
            loc = small.pop()
        elif outside and (k == "wheel" or k == "door" and rng.random() < 0.6):
            loc = outside.pop()
        elif k == "motor":
            loc = rng.choice([p for p in floor_spots if abs(p[0]) == 5])
            floor_spots.remove(loc)
        else:
            loc = floor_spots.pop()
        yield slot, loc
