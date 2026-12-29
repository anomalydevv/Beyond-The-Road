"""Held objects use a damped spring. Released items sleep once settled."""

from functools import lru_cache
from math import atan2, cos, hypot, remainder, sin, tau

from . import haul
from .layout import (
    BENCHES,
    CRATES,
    MODELS,
    cabin,
    carbox,
    clamp,
    dist,
    ground,
    hit,
    leaf,
    obstacles,
    panel,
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
    surface = ground(x, z, w["seed"])
    for t in w.get("trailers", {}).values():
        pos = haul.walkway(t, x, z)
        if pos:
            return haul.deck_height(t, pos[1], surface)
    return surface


def held_position(p):
    a = p["a"]
    d = p["reach"]
    x, z = rotate(0.43, -d * cos(p["look"]), a)
    return p["x"] + x, max(p["y"], p["y"] + p["height"] - 0.62 + sin(p["look"]) * d), p["z"] + z


def obstruction(w, z):
    boxes = [b for b in obstacles(w, z) if not (abs(z) < 15 and b[2:4] in ((1.45, 3.65), (2, 1.25)))]
    boxes.extend(carbox(c) for c in w["cars"].values() if abs(c["z"] - z) < 8)
    return boxes


@lru_cache(maxsize=128)
def spans(model, slot):
    from .vehicles import component

    v = component(model, slot).v
    return tuple((max(v[i::3]) - min(v[i::3])) * 0.5 for i in range(3))


def snap(w, p, o):
    # Find the nearest aimed face in its own rotated coordinate system.
    eye = p["y"] + p["height"]
    dl = sin(p["look"])
    dx, dz = rotate(0, -cos(p["look"]), p["a"])
    best = 4.25
    result = None
    boxes = [
        (b, ground(b[0], b[1], w["seed"]), 4.0, ("world",))
        for b in obstacles(w, p["z"])
        if abs(b[0] - p["x"]) < 6 + b[2] + b[3]
    ]
    for key, c in w["cars"].items():
        if dist(c, p) < 10:
            boxes.append((carbox(c), c["y"], cabin(c["model"])[2], ("cars", key)))
    for key, t in w["trailers"].items():
        if dist(t, p) < 11:
            x, _, z = world(t, 0, 0, 0.76 if t.get("box") else 0)
            if haul.walkway(t, p["x"], p["z"]):
                for side in (-1, 1):
                    wx, _, wz = world(t, 1.30 * side, 0, 0.76)
                    boxes.append(((wx, wz, 0.06, 8.6, t["a"]), t["y"] + haul.DECK, 2.76, ("trailers", key)))
                for wall in (-3.52,) if t["ramp"] else (-3.52, 5.11):
                    wx, _, wz = world(t, 0, 0, wall)
                    boxes.append(((wx, wz, 2.62, 0.09, t["a"]), t["y"] + haul.DECK, 2.76, ("trailers", key)))
                boxes.append(((x, z, 2.56, 8.6, t["a"]), t["y"], haul.DECK, ("trailers", key)))
                continue
            boxes.append(
                (
                    (x, z, 2.68, 8.66, t["a"]) if t.get("box") else haul.box(t),
                    t["y"],
                    4.16 if t.get("box") else haul.DECK,
                    ("trailers", key),
                )
            )
    for (x, z, width, length, a), base, h, parent in boxes:
        u, v = rotate(p["x"] - x, p["z"] - z, -a)
        du, dv = rotate(dx, dz, -a)
        for axis, (pos, speed, half) in enumerate(
            ((u, du, width / 2), (v, dv, length / 2), (eye - base - h / 2, dl, h / 2))
        ):
            if abs(speed) < 1e-6:
                continue
            sign = -1 if speed > 0 else 1
            d = (sign * half - pos) / speed
            if (
                not 0.14 < d < best
                or abs(u + du * d) > width / 2 + 0.001
                or abs(v + dv * d) > length / 2 + 0.001
            ):
                continue
            if not base - 0.001 <= eye + dl * d <= base + h + 0.001:
                continue
            if axis == 2 and sign < 0:
                continue
            nx, nz = rotate(sign if axis == 0 else 0, sign if axis == 1 else 0, a)
            result = (p["x"] + dx * d, eye + dl * d, p["z"] + dz * d, nx, nz, a, parent)
            best = d
    if dl < -0.1:
        d = 0.0
        for _ in range(4):
            d = (floor(w, p["x"] + dx * d, p["z"] + dz * d) - eye) / dl
        if 0.14 < d < best:
            result = (p["x"] + dx * d, eye + dl * d, p["z"] + dz * d, 0, 0, p["a"], ("world",))
    if not result:
        return False
    x, y, z, nx, nz, a, parent = result
    if o["slot"] == "switch" and (nx or nz):
        a = atan2(-nx, nz)
    elif parent[0] == "world":
        a = p["a"]
    a += p["twist"]
    tilt = p.get("tilt", 0)
    rx, ry, rz = spans(o["model"], o["slot"])
    ny = 0 if nx or nz else 1
    u, v = rotate(nx, nz, -a)
    h, v = rotate(ny, v, -tilt)
    gap = abs(u) * rx + abs(h) * ry + abs(v) * rz + 0.008
    o.update(
        x=x + nx * gap,
        y=y + ny * gap,
        z=z + nz * gap,
        a=a,
        tilt=tilt,
        snapped=parent,
        vx=0,
        vy=0,
        vz=0,
        spin=0,
    )
    return True


def hold(w, p, dt):
    o = w["items"][p["hold"]]
    x, y, z = held_position(p)
    from .survival import GUNS

    o.pop("snapped", None)
    if p.get("snap") and not p.get("pour") and snap(w, p, o):
        o.pop("swing", None)
        o.pop("swing_angle", None)
        return
    if o["slot"] in GUNS and not p.get("snap"):
        kick = max(0, 1 - (w["tick"] - p.get("shot", -100)) * 0.13)
        length = 0.56 - 0.08 * kick
        l = p["look"] + 0.075 * kick
        dx, dz = rotate(0.22, -length * cos(l) - 0.18 * sin(l), p["a"])
        o.update(
            x=p["x"] + dx,
            y=p["y"] + p["height"] + length * sin(l) - 0.18 * cos(l),
            z=p["z"] + dz,
            a=p["a"],
            tilt=l,
        )
        return
    angle = p["a"] + p["twist"]
    delta = remainder(angle - o.get("swing_angle", angle), tau)
    o["swing_angle"] = angle
    # Accumulate signed angular travel, so reversing direction cancels momentum.
    charge = o.get("swing", 0.0)
    loss = dt * (1.65 if abs(delta) < dt else 0.35)
    charge -= clamp(charge, -loss, loss)
    o["swing"] = 0.0 if p.get("pour") else clamp(charge + clamp(delta, -0.65, 0.65) / 4, -1, 1)
    if p.get("pour"):
        from .interaction import attached

        key, slot, _ = p["pour"]
        x, y, z = attached(w["cars"][key], slot)
        y += 0.26
        x += 0.2 * sin(p["a"])
        z -= 0.2 * cos(p["a"])
    if o["slot"] == "sandpaper" and p.get("next_rub", 0) > w["tick"]:
        progress = (p["next_rub"] - w["tick"]) / 17
        dx, dz = rotate(-0.34 + 0.137 * sin(progress * 12.566), -0.14, p["a"])
        x, z = x + dx, z + dz
        y += 0.4 * sin(progress * 3.142)
    blocks = [] if p.get("pour") else obstruction(w, p["z"])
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
        o[v] = clamp(o.get(v, 0) + (rate * rate * (t - o[k]) - 1.47 * rate * o.get(v, 0)) * dt, -11, 11)
        o[k] += dt * o[v]
    tilt = 1.18 if p.get("pour") else p.get("tilt", 0)
    o.update(
        a=p["a"] + p["twist"],
        tilt=o.get("tilt", 0) + (tilt - o.get("tilt", 0)) * min(1, dt * 13) if p.get("pour") else tilt,
        spin=0.0,
    )


def cargo_position(o, t):
    u, v, a = o["load"]
    dy, z = rotate(haul.DECK, v, t["pitch"])
    x, y, z = world(t, u, dy, z)
    o.update(x=x, y=y, z=z, a=t["a"] + a, tilt=t["pitch"])


def release(w, p, throw=False, swing=False):
    if not p["hold"]:
        return
    o = w["items"][p["hold"]]
    w["moving"][p["hold"]] = True
    p["hold"] = ""
    o.pop("snapped", None)
    charge = o.pop("swing", 0)
    o.pop("swing_angle", None)
    spinning = swing and abs(charge) >= 0.19
    x, _, z = held_position(p)
    if not throw and not spinning:
        for i, t in w.get("trailers", {}).items():
            if t.get("box"):
                inside = haul.walkway(t, p["x"], p["z"])
                if inside and inside[1] < 5.1:
                    u, v = rotate(o["x"] - t["x"], o["z"] - t["z"], -t["a"])
                    o.update(cargo=i, load=(clamp(u, -0.93, 0.93), clamp(v, -2.81, 4.69), o["a"] - t["a"]))
                    cargo_position(o, t)
                    return
                continue
            u, v = rotate(x - t["x"], z - t["z"], -t["a"])
            if abs(u) < 1.24 and abs(v) < 3.57 and dist(t, p) < 5.7:
                o.update(cargo=i, load=(clamp(u, -0.85, 0.85), clamp(v, -3.0, 3.0), o["a"] - t["a"]))
                cargo_position(o, t)
                return
    if any(hit(o["x"], o["z"], b, 0.105) for b in obstruction(w, o["z"])):
        o.update(x=p["x"], z=p["z"])
    heavy = part(o["slot"]) in ("motor", "wheel", "door", "hood")
    if spinning:
        # Tangent of the orbit, with some forward travel and upward lift.
        speed = (5 + 10 * abs(charge)) * (0.58 if heavy else 1)
        dx, dz = rotate(0.92 if charge > 0 else -0.92, -0.39, p["a"])
        o.update(
            vx=dx * speed, vz=dz * speed, vy=1.2 + speed * (0.14 + 0.54 * sin(p["look"])), spin=charge * 13
        )
        return
    speed = (3.7 if heavy else 7.4) if throw else 0.25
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
        # A thrown part transfers momentum to a leaf before bouncing.
        if hypot(o["vx"], o["vz"]) > 2.3 and w["tick"] >= o.get("next_hit", 0):
            x, z = o["x"] + o["vx"] * dt, o["z"] + o["vz"] * dt
            if o["y"] < 3:
                for k, t in w["doors"].items():
                    u, v, a, span = leaf(k, t)
                    if hit(x, z, (u, v, span, 0.13, a), 0.13):
                        normal = -sin(a) * o["vx"] + cos(a) * o["vz"]
                        w["targets"].pop(k, None)
                        w["hinges"][k] = clamp(-normal * 0.52, -3, 3)
                        o["next_hit"] = w["tick"] + 12
            for c in w["cars"].values():
                if dist(c, o) > 5 or not 0.28 < o["y"] - c["y"] < 2.8:
                    continue
                for slot in c["parts"]:
                    if not slot.startswith("door_"):
                        continue
                    b = panel(c, slot, c["open"].get(slot, 0))
                    if hit(x, z, b, 0.14):
                        side = -1 if slot.endswith(("0", "2")) else 1
                        normal = o["vx"] * cos(b[4]) + o["vz"] * sin(b[4])
                        c["open"].pop("goal:" + slot, None)
                        c["hinges"][slot] = clamp(side * normal * 0.75, -4, 4)
                        o.update(next_hit=w["tick"] + 12, vx=-o["vx"] * 0.24, vz=-o["vz"] * 0.24)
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


def weld(w, p, target):
    if p["hold"]:
        o = w["items"][p["hold"]]
        if hypot(o["x"] - p["x"], o["y"] - p["y"], o["z"] - p["z"]) > 5:
            return "Nesne yaklaşana kadar bekle"
        parent = None
        surface = o.pop("snapped", None)
        best = 2.5 if surface else 0.62
        for group in ("cars", "trailers"):
            for key, c in w[group].items():
                if surface and tuple(surface) != (group, key):
                    continue
                x, z = rotate(o["x"] - c["x"], o["z"] - c["z"], -c["a"])
                width, length = MODELS[c["model"]][1:3] if group == "cars" else (2.68, 10.2)
                gap = max(abs(x) - width / 2, abs(z) - length / 2, 0)
                if gap < best and -0.1 < o["y"] - c["y"] < 4.6:
                    best = gap
                    y, z = rotate(o["y"] - c["y"], z, -c["pitch"])
                    x, y = rotate(x, y, -c.get("roll", 0))
                    parent = (group, key, x, y, z, o["a"] - c["a"], o.get("tilt", 0) - c["pitch"])
        o["weld"] = parent or ["world"]
        w["moving"].pop(p["hold"], None)
        for k in ("vx", "vy", "vz", "spin", "swing", "swing_angle"):
            o.pop(k, None)
        p.update(hold="", snap=False)
        return "Araca kaynaklandı" if parent else "Konum sabitlendi"
    if target and target[0] == "item":
        o = w["items"][target[1]]
        if o.pop("weld", None):
            from .devices import disconnect

            disconnect(w, target[1])
            p.update(hold=target[1], tilt=o.get("tilt", 0), twist=o["a"] - p["a"])
            return "Kaynak söküldü"
    return "Kaynaklı parçaya bak veya eline eşya al"


def welded(w):
    for o in w["items"].values():
        joint = o.get("weld")
        if not joint or joint[0] == "world":
            continue
        group, key, x, y, z, angle, tilt = joint
        c = w[group][key]
        x, y = rotate(x, y, c.get("roll", 0) + c.get("flip", 0))
        y, z = rotate(y, z, c["pitch"])
        x, y, z = world(c, x, y, z)
        o.update(x=x, y=y, z=z, a=angle + c["a"], tilt=tilt + c["pitch"])
