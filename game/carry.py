"""Held objects use a damped spring. Released items sleep once settled."""

from math import cos, hypot, sin

from . import haul
from .layout import (
    BENCHES,
    CRATES,
    carbox,
    clamp,
    dist,
    ground,
    hit,
    obstacles,
    part,
    rotate,
    world,
)


def floor(w, x, z):
    if abs(z) < 14:
        for bx, bz in BENCHES:
            if abs(bx - x) < 0.73 and abs(bz - z) < 1.825:
                return 1.02
        for bx, bz in CRATES:
            if abs(bx - x) < 1 and abs(bz - z) < 0.625:
                return 0.92
    return ground(x, z, w["seed"])


def held_position(p):
    a = p["a"]
    d = p["reach"]
    x, z = rotate(0.43, -d * cos(p["look"]), a)
    return p["x"] + x, max(p["y"], p["y"] + p["height"] - 0.62 + sin(p["look"]) * d), p["z"] + z


def obstruction(w, z):
    boxes = [b for b in obstacles(w, z) if not (abs(z) < 15 and b[2:4] in ((1.45, 3.65), (2, 1.25)))]
    boxes.extend(carbox(c) for c in w["cars"].values() if abs(c["z"] - z) < 8)
    return boxes


def hold(w, p, dt):
    o = w["items"][p["hold"]]
    x, y, z = held_position(p)
    if o["slot"] == "sandpaper" and p.get("next_rub", 0) > w["tick"]:
        progress = (p["next_rub"] - w["tick"]) / 17
        dx, dz = rotate(-0.34 + 0.137 * sin(progress * 12.566), -0.14, p["a"])
        x, z = x + dx, z + dz
        y += 0.4 * sin(progress * 3.142)
    blocks = obstruction(w, p["z"])
    dx, dz = x - p["x"], z - p["z"]
    n = max(1, int(hypot(dx, dz) * 7))
    for j in range(1, n + 1):
        if any(hit(p["x"] + dx * j / n, p["z"] + dz * j / n, b, 0.14) for b in blocks):
            x, z = p["x"] + dx * (j - 1) / n, p["z"] + dz * (j - 1) / n
            break
    target = (x, max(y, floor(w, x, z)), z)
    rate = 14 if part(o["slot"]) in ("motor", "door", "wheel", "hood") else 21
    for k, t in zip("xyz", target):
        v = "v" + k
        o[v] = clamp(o.get(v, 0) + (rate * rate * (t - o[k]) - 1.85 * rate * o.get(v, 0)) * dt, -11, 11)
        o[k] += dt * o[v]
    o.update(a=p["a"] + p["twist"], tilt=p.get("tilt", 0), spin=0.0)


def cargo_position(o, t):
    u, v, a = o["load"]
    dy, z = rotate(haul.DECK, v, t["pitch"])
    x, y, z = world(t, u, dy, z)
    o.update(x=x, y=y, z=z, a=t["a"] + a, tilt=t["pitch"])


def release(w, p, throw=False):
    if not p["hold"]:
        return
    o = w["items"][p["hold"]]
    w["moving"][p["hold"]] = True
    p["hold"] = ""
    x, _, z = held_position(p)
    if not throw:
        for i, t in w.get("trailers", {}).items():
            u, v = rotate(x - t["x"], z - t["z"], -t["a"])
            if abs(u) < 1.24 and abs(v) < 3.57 and dist(t, p) < 5.7:
                o.update(cargo=i, load=(clamp(u, -0.85, 0.85), clamp(v, -3.0, 3.0), o["a"] - t["a"]))
                cargo_position(o, t)
                return
    if any(hit(o["x"], o["z"], b, 0.105) for b in obstruction(w, o["z"])):
        o.update(x=p["x"], z=p["z"])
    speed = (3.7 if part(o["slot"]) in ("motor", "wheel", "door", "hood") else 7.4) if throw else 0.25
    o.update(
        vx=sin(p["a"]) * speed * cos(p["look"]),
        vy=0.72 + speed * sin(p["look"]),
        vz=-cos(p["a"]) * speed * cos(p["look"]),
        spin=2.1 if throw else 0.0,
    )


def loose(w, dt):
    for i in tuple(w["moving"]):
        o = w["items"][i]
        if o.get("cargo"):
            cargo_position(o, w["trailers"][o["cargo"]])
            continue
        if "vy" not in o:
            continue
        blocks = obstruction(w, o["z"])
        o["vy"] -= dt * 9.81
        for k in "xz":
            v = "v" + k
            old = o[k]
            o[k] += dt * o[v]
            if any(
                hit(o["x"], o["z"], b, 0.085)
                and not hit(old if k == "x" else o["x"], old if k == "z" else o["z"], b, 0.085)
                for b in blocks
            ):
                o[k] = old
                o[v] *= -0.27
        o["y"] += dt * o["vy"]
        o["a"] += dt * o.get("spin", 0)
        h = floor(w, o["x"], o["z"])
        if o["y"] <= h:
            o["y"] = h
            o["vy"] *= -0.217
            for key in ("vx", "vz", "spin"):
                o[key] *= 0.78
            o["tilt"] = 0.0
            if abs(o["vy"]) < 0.19 and hypot(o["vx"], o["vz"]) < 0.22:
                del w["moving"][i]
                for key in ("vx", "vy", "vz", "spin"):
                    o.pop(key, None)
