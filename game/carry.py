"""Held objects use a damped spring. Released items sleep once settled."""

from functools import lru_cache
from math import atan2, cos, hypot, remainder, sin, tau

from . import haul
from .layout import (
    BENCHES,
    CRATES,
    MODELS,
    PROFILE,
    body_point,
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
    return p["x"] + x, max(p["y"], p["y"] + p["height"] - 0.62 + p.get("lift", 0) + sin(p["look"]) * d), p["z"] + z


def obstruction(w, z, bottom=None):
    boxes = [b for b in obstacles(w, z) if not (abs(z) < 15 and b[2:4] in ((1.45, 3.65), (2, 1.25)))]
    boxes.extend(
        carbox(c) for c in w["cars"].values()
        if abs(c["z"] - z) < 8 and (bottom is None or bottom <= c["y"] + cabin(c["model"])[2] + 0.12)
    )
    return boxes


@lru_cache(maxsize=128)
def spans(model, slot):
    from .vehicles import component

    v = component(model, slot).v
    return tuple((max(v[i::3]) - min(v[i::3])) * 0.5 for i in range(3))


# Local space: usable half-width, front edge, rear edge, floor, headroom.
BAYS = {
    "truck": (0.61, 1.99, 2.61, 0.84, 0.33),
    "sedan": (0.61, 1.40, 2.10, 0.43, 0.51),
    "poyraz": (0.33, -1.80, -1.03, 0.405, 0.32),
    "sport": (0.58, 1.42, 2.08, 0.45, 0.34),
    "pickup": (0.64, 0.55, 2.40, 0.58, 1.2),
    "wagon": (0.62, 1.30, 2.26, 0.44, 0.98),
    "van": (0.72, 1.93, 2.75, 0.44, 1.58),
}
PLACES = {"bay": "Bagaja", "bed": "Kasaya", "trunk": "Arka kapağa", "hood": "Kaputa"}


def support_distance(o, tilt, u, h, v):
    """Project the held shape onto a surface normal in its yaw frame."""
    rx, ry, rz = spans(o["model"], o["slot"])
    roll = o.get("roll", 0)
    if part(o["slot"]) == "wheel":
        # Turning about the axle never changes the tyre's circular footprint.
        u, h = rotate(u, h, -roll)
        return abs(u) * rx + hypot(h, v) * ry
    h, v = rotate(h, v, -tilt)
    u, h = rotate(u, h, -roll)
    return abs(u) * rx + abs(h) * ry + abs(v) * rz


def accessible(c, place):
    lid = "hood" if c["model"] == "poyraz" else "trunk"
    return place != "bay" or lid not in c["parts"] or c["open"].get(lid, 0) > 0.55


def storage_target(w, p, o):
    from .interaction import through_wall

    if p.get("pour") or p.get("cabin") or p["car"] or p["look"] > 0.15 or p.get("lift", 0) > 0.45:
        return None
    eye = p["y"] + p["height"]
    for key, c in w["cars"].items():
        if c.get("carrier") or c["flip"] or dist(c, p) > 7:
            continue
        m = c["model"]
        px, pz = haul.loading_offset(c, p)
        dx, dz = rotate(0, -1, p["a"] - c["a"])
        if m not in BAYS:
            continue
        width, start, end, floor_y, room = BAYS[m]
        if m == "poyraz" and pz < cabin(m)[0] + 0.25 and accessible(c, "bay"):
            place = "bay"
        elif pz < cabin(m)[0] + 0.25:
            if "hood" not in c["parts"] or c["open"].get("hood", 0) > 0.04:
                continue
            place = "hood"
            width, start, end = MODELS[m][1] / 2 - 0.17, -MODELS[m][2] / 2 + 0.1, cabin(m)[0] - 0.06
            floor_y, room = PROFILE[m][2] + 0.04, 1.6
        elif m != "poyraz" and pz > start - 0.3:
            place = "bed" if m == "pickup" else "bay"
            if not accessible(c, place):
                if m in ("wagon", "van") or c["open"].get("trunk", 0) > 0.04:
                    continue
                place = "trunk"
                floor_y, room = (1.26 if m == "truck" else PROFILE[m][2] + 0.04), 1.6
        else:
            continue
        # Project the crosshair onto the support, with a short reach fallback for level views.
        distance = p["reach"] * cos(p["look"])
        if p["look"] < -0.08:
            aimed = (c["y"] + floor_y - eye) * cos(p["look"]) / sin(p["look"])
            if 0 < aimed < 3.8 and abs(aimed - distance) < 1.4:
                distance = aimed
        u, v = px + dx * distance, pz + dz * distance
        if abs(u) > width + 0.21 or not start - 0.25 < v < end + 0.25:
            continue
        x, y, z = world(c, u, floor_y, v)
        if hypot(x - p["x"], y - eye, z - p["z"]) > 4.2 or through_wall(w, p, (x, y, z)):
            continue
        if place in ("hood", "trunk") and c["open"].get("goal:" + place):
            return "Kapağın durmasını bekle"
        if abs(c["speed"]) > 0.4:
            return "Önce aracı durdur"
        angle = p["twist"]
        # Lay tall cans down if the lid would otherwise pass through them.
        for tilt in (p.get("tilt", 0), tau / 4):
            h = support_distance(o, tilt, 0, 1, 0)
            a = support_distance(o, tilt, cos(angle), 0, -sin(angle))
            b = support_distance(o, tilt, sin(angle), 0, cos(angle))
            if a <= width and 2 * h <= room and 2 * b <= end - start:
                break
        else:
            return "Eşya sığmıyor • Döndür veya daha geniş yer seç"
        u, v = clamp(u, a - width, width - a), clamp(v, start + b, end - b)
        occupied = [
            load for other in w["items"].values()
            if (load := other.get("stowed")) and tuple(load[:2]) == (key, place)
        ]
        candidates = [u]
        for load in occupied:
            gap = a + load[7] + 0.012
            candidates.extend((load[2] - gap, load[2] + gap))
        for center in sorted(candidates, key=lambda x: abs(x - u)):
            if abs(center) + a > width + 1e-6:
                continue
            if all(
                abs(center - load[2]) >= a + load[7] + 0.01 or abs(v - load[4]) >= b + load[8] + 0.01
                for load in occupied
            ):
                return key, place, center, floor_y + h + 0.005, v, angle, tilt, a, b
        return "Burada yer yok • Boş bir noktaya bak"
    return None


def position_load(c, o, load):
    _, _, x, y, z, angle, tilt, _, _ = load
    x, y = rotate(x, y, c["roll"] + c["flip"])
    y, z = rotate(y, z, c["pitch"])
    x, y, z = world(c, x, y, z)
    o.update(x=x, y=y, z=z, a=c["a"] + angle, tilt=tilt + c["pitch"])


def place_load(w, p):
    o = w["items"][p["hold"]]
    load = storage_target(w, p, o)
    if not load or isinstance(load, str):
        return load
    if load[1] in ("hood", "trunk"):
        c = w["cars"][load[0]]
        if any(q.get("drag_car") and tuple(q["drag_car"]) == load[:2] for q in w["people"].values()):
            return "Önce kapağı bırak"
        c["hinges"].pop(load[1], None)
        c["open"][load[1]] = 0.0
    o["stowed"] = load
    position_load(w["cars"][load[0]], o, load)
    for k in ("snapped", "swing", "swing_angle", "vx", "vy", "vz", "spin"):
        o.pop(k, None)
    w["moving"].pop(p["hold"], None)
    p.update(hold="", lift=0, snap=False)
    return PLACES[load[1]] + " yerleştirildi"


def lid_loaded(w, key, slot):
    return slot in ("hood", "trunk") and any(
        o.get("stowed") and tuple(o["stowed"][:2]) == (key, slot) for o in w["items"].values()
    )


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
                    wx, _, wz = world(t, (haul.BOX_WIDTH / 2 - 0.04) * side, 0, 0.76)
                    boxes.append(((wx, wz, 0.06, 8.6, t["a"]), t["y"] + haul.DECK, 2.76, ("trailers", key)))
                for wall in (-3.52,) if t["ramp"] else (-3.52, haul.HINGE):
                    wx, _, wz = world(t, 0, 0, wall)
                    boxes.append(((wx, wz, haul.BOX_WIDTH, 0.09, t["a"]), t["y"] + haul.DECK, 2.76, ("trailers", key)))
                boxes.append(((x, z, haul.BOX_WIDTH - 0.1, 8.6, t["a"]), t["y"], haul.DECK, ("trailers", key)))
                continue
            boxes.append(
                (
                    (x, z, haul.BOX_WIDTH, 8.66, t["a"]) if t.get("box") else haul.box(t),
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
    ny = 0 if nx or nz else 1
    u, v = rotate(nx, nz, -a)
    gap = support_distance(o, tilt, u, ny, v) + 0.008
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


def hold_gun(w, p, o):
    from .actors import reach, weapon_grip
    from .interaction import seat_eye

    seated = bool(p["car"])
    if seated:
        c = w["cars"][p["car"]]
        x, y, z = seat_eye(c, p["seat"], p["look"])
    else:
        x, y, z = p["x"], p["y"] + p["height"], p["z"]
    kick = max(0, 1 - (w["tick"] - p.get("shot", -100)) * 0.13)
    length = (0.395 if seated else 0.49) - 0.052 * kick
    l = p["look"] + 0.075 * kick
    # Aim from a point below the eyes so the stock clears the cheek under recoil.
    lateral = .23 if seated else .27
    depth = -max(.32, length*cos(l) + .085*sin(l))
    height = length*sin(l) - .085*cos(l) - (.105 if seated else .214)
    # The support hand limits reach. Move the whole weapon back into its grasp.
    crouch = clamp((1.65 - p["height"]) / .61, 0, 1)
    shoulder = (-.163, -.27, -.19) if seated else (-.213, -.54 + .18*crouch, -.17 - .16*crouch)
    u, v, j = weapon_grip(o["slot"], -1, l)
    hx, hy, hz = reach(shoulder, (lateral+u, height+v, depth+j), .68)
    dx, dz = rotate(hx-u, hz-j, p["a"])
    o.update(x=x + dx, y=y + hy-v, z=z + dz, a=p["a"], tilt=l)


def hold(w, p, dt):
    o = w["items"][p["hold"]]
    if not p.get("pour") and "rest_roll" in o:
        o["roll"] = o.pop("rest_roll")
    x, y, z = held_position(p)
    from .survival import GUNS

    o.pop("snapped", None)
    load = storage_target(w, p, o)
    if isinstance(load, tuple) and (p.get("snap") or o["slot"] not in GUNS):
        position_load(w["cars"][load[0]], o, load)
        o.update(vx=0, vy=0, vz=0, spin=0, swing=0)
        o.pop("swing_angle", None)
        if p.get("snap"):
            o["snapped"] = ("cars", load[0])
        return
    if p.get("snap") and not p.get("pour") and snap(w, p, o):
        o.pop("swing", None)
        o.pop("swing_angle", None)
        return
    if o["slot"] in GUNS and not p.get("snap"):
        return hold_gun(w, p, o)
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

        key, slot, _, mode = p["pour"]
        if mode in ("send", "take"):
            target = w["items"][key]
            x, y, z = target["x"], target["y"], target["z"]
            if mode == "take":
                x += 0.47 * cos(p["a"])
                z += 0.47 * sin(p["a"])
                y += 0.08
            else:
                y += 0.53
        else:
            x, y, z = attached(w["cars"][key], slot)
        # Point the neck down and towards the inlet. A receiving can stays upright.
        giving = mode in ("fill", "send")
        y += 0.40 if giving else -0.04
        dx, dz = rotate(-0.31 if giving else -0.122, 0.18 if giving else 0.48, p["a"])
        x, z = x + dx, z + dz
        o.setdefault("rest_roll", o.get("roll", 0))
        roll = -1.97 if giving else 0
        o["roll"] = o.get("roll", 0) + (roll - o.get("roll", 0)) * min(1, dt * 13)
    if o["slot"] == "sandpaper" and p.get("next_rub", 0) > w["tick"]:
        progress = (p["next_rub"] - w["tick"]) / 17
        dx, dz = rotate(-0.34 + 0.137 * sin(progress * 12.566), -0.14, p["a"])
        x, z = x + dx, z + dz
        y += 0.4 * sin(progress * 3.142)
    bottom = y - support_distance(o, p.get("tilt", 0), 0, 1, 0) if p.get("lift", 0) > 0 else None
    blocks = [] if p.get("pour") else obstruction(w, p["z"], bottom)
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
    tilt = p.get("tilt", 0)
    if p.get("pour"):
        tilt = 0
    o.update(
        a=p["a"] if p.get("pour") else p["a"] + p["twist"],
        tilt=o.get("tilt", 0) + (tilt - o.get("tilt", 0)) * min(1, dt * 13) if p.get("pour") else tilt,
        spin=0.0,
    )


def cargo_position(o, t):
    u, v, a = o["load"]
    dy, z = rotate(haul.DECK, v, t["pitch"])
    x, y, z = world(t, u, dy, z)
    o.update(x=x, y=y, z=z, a=t["a"] + a, tilt=t["pitch"])


def release(w, p, throw=False, swing=False, beside=None):
    if not p["hold"]:
        return
    o = w["items"][p["hold"]]
    if "rest_roll" in o:
        o["roll"] = o.pop("rest_roll")
    if p["car"]:
        from .sim import landing

        spot = beside or landing(w, w["cars"][p["car"]], p)
        if spot:
            o.update(x=spot[0], y=spot[1], z=spot[2], tilt=0, roll=0)
            p["hold"] = ""
            return
    w["moving"][p["hold"]] = True
    p["hold"] = ""
    p["lift"] = 0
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
                    o.update(cargo=i, load=(clamp(u, -haul.CLEAR_HALF + 0.35, haul.CLEAR_HALF - 0.35), clamp(v, -2.81, 4.69), o["a"] - t["a"]))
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
    if part(o["slot"]) == "wheel":
        # Held coordinates track the hub, loose coordinates track the tyre bottom.
        o["y"] = max(floor(w, o["x"], o["z"]), o["y"] - support_distance(o, 0, 0, 1, 0))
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


def rolling_speed(o, forward):
    radius = spans(o["model"], o["slot"])[1]
    return forward / radius if cos(o.get("roll", 0)) >= 0 else -forward / radius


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
        wheel = part(o["slot"]) == "wheel"
        if "tumble" not in o:
            o["tumble"] = o.get("spin", 0) * 0.81
            if wheel:
                _, forward = rotate(o["vx"], o["vz"], -o["a"])
                o["tumble"] = rolling_speed(o, forward)
                o["spin"] = 0
        o["a"] += dt * o.get("spin", 0)
        o["tilt"] = remainder(o.get("tilt", 0) + o["tumble"] * dt, tau)
        h = floor(w, o["x"], o["z"])
        if o["y"] <= h:
            o["y"] = h
            o["vy"] *= -0.217
            tipping = False
            if wheel and abs(o["vy"]) < 0.5 and (hypot(o["vx"], o["vz"]) < 1 or abs(sin(o.get("roll", 0))) >= 0.6):
                # A slow wheel loses balance and comes to rest on its side.
                roll = o.get("roll", 0)
                target = tau / 4 if roll >= 0 else -tau / 4
                o["roll"] = roll + clamp(target - roll, -dt * 3, dt * 3)
                tipping = abs(target - o["roll"]) > 0.001
            if wheel and abs(sin(o.get("roll", 0))) < 0.6:
                # Resolve lateral scrub separately from rolling resistance.
                lateral, forward = rotate(o["vx"], o["vz"], -o["a"])
                dx, dz = rotate(0, 0.18, o["a"])
                slope = (floor(w, o["x"] + dx, o["z"] + dz) - h) / 0.18
                forward -= 6.54 * clamp(slope, -0.8, 0.8) * dt
                forward -= clamp(forward, -1.12 * dt, 1.12 * dt)
                o["vx"], o["vz"] = rotate(lateral * 0.73, forward, o["a"])
                o["tumble"] = rolling_speed(o, forward)
            else:
                for key in ("vx", "vz", "spin", "tumble"):
                    o[key] *= 0.78
            if not wheel and abs(o["vy"]) < 0.3 and abs(o["tumble"]) < 1.2:
                # Rest on a face instead of freezing on an edge after a bounce.
                rx, ry, rz = spans(o["model"], o["slot"])
                roll = o.get("roll", 0)
                pitch = o["tilt"]
                flat = min(rx, ry, rz)
                thin = max(rx, ry, rz) > 3 * flat
                for axis, angle, side in (("roll", roll, rx), ("tilt", pitch, rz)):
                    if thin:
                        offset = tau / 4 if side == flat else 0
                        delta = remainder(offset - angle, tau / 2)
                    else:
                        delta = remainder(-angle, tau / 4)
                    o[axis] = angle + clamp(delta, -dt * 5, dt * 5)
                    tipping |= abs(delta) > dt * 5
            if not tipping and abs(o["vy"]) < 0.19 and hypot(o["vx"], o["vz"]) < 0.22 and abs(o["tumble"]) < 0.65:
                del w["moving"][i]
                for key in ("vx", "vy", "vz", "spin", "tumble"):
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
                width, length = MODELS[c["model"]][1:3] if group == "cars" else (haul.box(c)[2], 10.2)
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
    for i, o in w["items"].items():
        if load := o.get("stowed"):
            c = w["cars"][load[0]]
            position_load(c, o, load)
            if load[1] in ("hood", "trunk") and load[1] not in c["parts"]:
                # A collision tore off the supporting panel.
                o.pop("stowed")
                vx, vz = rotate(c["side"], -c["speed"], c["a"])
                o.update(vx=vx, vy=0.5, vz=vz, spin=0)
                w["moving"][i] = True
            continue
        joint = o.get("weld")
        if not joint or joint[0] == "world":
            continue
        group, key, x, y, z, angle, tilt = joint
        c = w[group][key]
        x, y, z = body_point(c, x, y, z)
        o.update(x=x, y=y, z=z, a=angle + c["a"], tilt=tilt + c["pitch"] + c.get("wheelie", 0))
