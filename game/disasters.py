"""The host advances one shared storm track. Forces are in world metres / second²."""

from math import cos, hypot, sin

from . import weather
from .layout import NAMES, ROOF, dist, ground, part, road, rotate

LIFETIME = 34
PULL_RADIUS = 53


def start(w, p, manual=False):
    if w.get("tornado"):
        return "Hortum zaten etkin"
    c = w["cars"].get(p["car"])
    source = c or p
    speed = c["speed"] if c else 0
    # Cross the projected route once. After formation it never follows a player.
    side = 1 if (w["seed"] + w["tick"] // 28800) % 2 else -1
    dx, dz = rotate(0, -speed * 7.5, source["a"])
    x, z = source["x"] + dx, source["z"] + dz
    if not manual and abs(source["x"] - road(source["z"], w["seed"])) < 7:
        x = road(z, w["seed"])
    offset = 1.04 * side if manual else 1.27 * side
    u, v = rotate(0, -78, source["a"] + offset)
    w["tornado"] = dict(x=x + u, z=z + v, vx=-u / 10, vz=-v / 10, side=side,
                        born=w["tick"], strength=0, exposure={}, lost={})
    w["last_front"] = w["tick"] // 28800
    return "Hortum yaklaşıyor • Yolundan çekil!"


def field(t, o):
    dx, dz = t["x"] - o["x"], t["z"] - o["z"]
    d = hypot(dx, dz)
    force = t["strength"] * weather.ease(1 - d / PULL_RADIUS)
    s = t["side"] * 0.63
    return (dx - s * dz) / max(2, d), (dz + s * dx) / max(2, d), force


def strip(w, t, key, c, dx, dz):
    from .physics import detach
    from .sim import tell

    # Open doors and lids catch the wind first. Never remove occupied seats or drivetrain.
    candidates = [s for s in c["parts"] if part(s) in ("door", "hood", "trunk", "lamp", "rear", "glass")]
    if not candidates:
        return
    slot = max(candidates, key=lambda s: 3 * c["open"].get(s, 0) + c["rust"].get(s, 1)
               + (0.5 if s in ("hood", "trunk") else 0))
    detach(w, c, slot, dx * 9, 6.5, dz * 9, 4 * t["side"])
    t["lost"][key] = t["lost"].get(key, 0) + 1
    for p in w["people"].values():
        if p["car"] == key:
            tell(p, NAMES[part(slot)] + " koptu! Hortumdan uzaklaş")


def advance(w, dt):
    t = w.get("tornado")
    if not t:
        if w["tick"] % 30 or w.get("last_front") == w["tick"] // 28800:
            return
        if weather.conditions(w["seed"], w["tick"]).storm > 0.42:
            for p in w["people"].values():
                if not p.get("dead") and p["z"] < -65:
                    start(w, p)
                    break
        return
    age = (w["tick"] - t["born"]) / 60
    if age >= LIFETIME:
        w.pop("tornado")
        return
    t["x"] += dt * (t["vx"] + 1.7 * sin(age * 0.74))
    t["z"] += dt * (t["vz"] + 1.2 * cos(age * 0.55))
    t["strength"] = weather.ease(age / 4) * weather.ease((LIFETIME - age) / 6)
    for key, c in w["cars"].items():
        if c.get("carrier") or c["flip"] or weather.sheltered(c["x"], c["z"]):
            continue
        if dist(t, c) > PULL_RADIUS:
            t["exposure"].pop(key, None)
            continue
        dx, dz, force = field(t, c)
        u, v = rotate(dx, dz, -c["a"])
        if force > 0.03:
            c["gust"] = u * force, -v * force, force
        if force > 0.52:
            c.update(shake=0.15, kick=sin(age * 14) * 4)
        opened = any(c["open"].get(s, 0) > 0.4 for s in c["parts"])
        load = (force - 0.48) * (3 if opened else 1.7) if force > 0.48 else -1
        t["exposure"][key] = max(0, t["exposure"].get(key, 0) + dt * load)
        if t["exposure"][key] >= 1.2 and t["lost"].get(key, 0) < 3:
            strip(w, t, key, c, dx, dz)
            t["exposure"][key] = 0
    for p in w["people"].values():
        if p.get("dead") or weather.sheltered(p["x"], p["z"]):
            continue
        force = field(t, p)[2]
        if force > 0.6 and (not p["car"] or p["seat"] == ROOF):
            p["hp"] = max(0, p["hp"] - dt * 20 * (force - 0.6))
    held = {p["hold"] for p in w["people"].values()}
    for i, o in w["items"].items():
        if abs(o["z"] - t["z"]) > PULL_RADIUS or i in held or weather.sheltered(o["x"], o["z"]):
            continue
        if any(k in o for k in ("weld", "stowed", "cargo", "launch", "blast")):
            continue
        dx, dz, force = field(t, o)
        if force < 0.18:
            continue
        w["moving"][i] = True
        mass = 0.5 if part(o["slot"]) in ("motor", "wheel") else 1
        h = o["y"] - ground(o["x"], o["z"], w["seed"])
        for axis, direction in (("vx", dx), ("vz", dz)):
            speed = o.get(axis, 0)
            o[axis] = speed + dt * (direction * force * 42 * mass - speed * 1.6)
        vy = o.get("vy", 0)
        o["vy"] = vy + dt * (force * 32 * mass - 1.2 * vy - h * 1.4)
        o["spin"] = force * 8 * t["side"]
