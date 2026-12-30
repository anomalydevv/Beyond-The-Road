"""Shared socket selection for the authoritative simulation, outline and prompts."""

from math import cos, hypot, sin, sqrt

from .layout import (
    FACTORY,
    FLUIDS,
    MODELS,
    NAMES,
    PROFILE,
    ROOF,
    SLOTS,
    seat_base,
    service_lid,
    brake_lever,
    body_point,
    clamp,
    dist,
    hit,
    obstacles,
    panel_center,
    part,
    rotate,
    world,
)


def label(obj):
    slot = obj["slot"]
    if slot in FLUIDS:
        if obj.get("amount", 0) <= 0:
            return "Boş bidon"
        name = "Motorin" if obj.get("diesel") else NAMES[slot]
        return f"{name} • {obj.get('amount', 0):.1f} L"
    if obj.get("model") == "bike" and slot in SLOTS["bike"]:
        return {
            "wheel_0": "R4 ön tekerlek", "wheel_1": "R4 arka tekerlek",
            "seat_0": "R4 sele", "battery": "R4 akü", "motor": "R4 motor",
            "lamp_0": "R4 sol far", "lamp_1": "R4 sağ far", "radiator": "R4 radyatör",
        }[slot]
    if slot == "motor":
        cylinders = obj.get("cylinders", FACTORY[obj["model"]])
        prefix = {"truck": "Çekici ", "pickup": "Kamyonet "}.get(obj["model"], "") if cylinders == 8 else ""
        return ("Dizel " if obj.get("diesel") else prefix) + f"V{cylinders} motor"
    if slot == "sandpaper":
        return f"Zımpara • {obj.get('life', 120)}/120"
    return NAMES[part(slot)]


def anchor(c, s):
    m = c["model"]
    k = part(s)
    if m == "bike" and k == "fuel":
        return 0, 1.033, -0.16
    if k == "fuel":
        w, l = MODELS[m][1:3]
        return (w / 2, 0.785, l / 2 - 0.414) if m != "truck" else (1.291, 0.917, 1.04)
    if k in ("oil", "coolant"):
        x, y, z = SLOTS[m]["motor" if k == "oil" else "radiator"]
        return (x if k == "oil" else -0.232, y + 0.284, z + (0.242 if k == "oil" else 0))
    if k in ("glass", "rear", "hood", "trunk"):
        return panel_center(c, s)
    if k == "seat":
        x, y, z = seat_base(m, s)
        return x, y + 0.36, z
    x, y, z = SLOTS[m][s]
    if k == "door":
        span = PROFILE[m][3]
        a = c["open"].get(s, 0) * (1.28 if x < 0 else -1.28)
        return x - sin(a) * span * 0.5, (y + PROFILE[m][2]) * 0.5, z + cos(a) * span * 0.5
    if k == "wheel":
        return x, y + c["travel"][int(s[-1])], z
    return x, y, z


def seat_eye(c, seat, look=0):
    if c["model"] == "bike":
        return body_point(c, 0, 1.555 - 0.089 * clamp(c["speed"] / 34, 0, 1), -0.231)
    sx, sy, sz = seat_base(c["model"], seat)
    # Lean away from the headrest when looking down at the centre console.
    if seat != ROOF:
        sz += 0.096 - 0.16 * clamp((-look - 0.35) / 0.45, 0, 1)
    sx, sy = rotate(sx, sy + 0.873, c["roll"])
    sy, sz = rotate(sy, sz, c["pitch"])
    return world(c, sx, sy, sz)


def cabin_target(c, p):
    """Sample the leaf across its width and window from the actual eye point."""
    if c["model"] == "bike" or p.get("seat") == ROOF or p.get("hold"):
        return None
    view = p
    if p["car"]:
        x, y, z = seat_eye(c, p["seat"], p["look"])
        view = dict(p, x=x, y=y, z=z, height=0, look=p["look"] - 0.054 + c["pitch"])
    if p.get("seat") in ("seat_0", "seat_1"):
        pivot, angle, _ = brake_lever(c)
        for distance in (0.145, 0.226, 0.30):
            x, y, z = pivot
            y += distance * sin(angle)
            z -= distance * cos(angle)
            x, y = rotate(x, y, c["roll"])
            y, z = rotate(y, z, c["pitch"])
            along, miss = ray(view, world(c, x, y, z))
            if 0 < along < 1.15 and miss < 0.082:
                return "park"
    best, choice = 1.0, None
    for slot in c["parts"]:
        kind = part(slot)
        if kind not in ("door", "hood", "trunk"):
            continue
        x, y, z = attached(c, slot)
        samples = [(x, y, z)]
        if kind == "door":
            m = c["model"]
            side = SLOTS[m][slot][0]
            angle = c["a"] + c["open"].get(slot, 0) * (1.28 if side < 0 else -1.28)
            span = PROFILE[m][3]
            samples = [
                (x - sin(angle) * u * span, y + h, z + cos(angle) * u * span)
                for u in (-0.36, 0, 0.36)
                for h in (0, 0.32, 0.59, 0.85)
            ]
        for point in samples:
            along, miss = ray(view, point)
            score = miss / (0.27 + 0.07 * along) + 0.12 * along
            if 0.03 < along < 3.6 and score < best:
                best, choice = score, slot
    return choice


def attached(c, s):
    """Follow body pitch and roll on banks, matching the mesh matrix."""
    return body_point(c, *anchor(c, s))


def fits(c, o):
    s = o["slot"]
    k = part(s)
    if k in FLUIDS:
        return FLUIDS if o.get("amount") == 0 else [k]
    if (c["model"] == "bike") != (o["model"] == "bike"):
        return []
    if k in ("hood", "trunk", "glass", "rear", "door") and c["model"] != o["model"]:
        return []
    if k == "wheel" and (c["model"] == "truck") != (o["model"] == "truck"):
        return []
    if c["model"] == "bike" and k in ("wheel", "lamp"):
        return [s] if s in SLOTS["bike"] and s not in c["parts"] else []
    if k in ("wheel", "lamp", "seat"):
        choices = [u for u in SLOTS[c["model"]] if part(u) == k and u not in c["parts"]]
        if k == "seat" and c["model"] != "bike" and ROOF not in c["parts"]:
            choices.append(ROOF)
        return choices
    if s in SLOTS[c["model"]] and s not in c["parts"]:
        return [s]
    return []


def ray(p, pos):
    dx, dy, dz = pos[0] - p["x"], pos[1] - p["y"] - p["height"], pos[2] - p["z"]
    a, l = p["a"], p["look"]
    along = (dx * sin(a) - dz * cos(a)) * cos(l) + dy * sin(l)
    return along, sqrt(max(0, dx * dx + dy * dy + dz * dz - along**2))


def through_wall(w, p, pos):
    x, _y, z = pos
    u = x - p["x"]
    v = z - p["z"]
    n = max(1, int(hypot(u, v) * 12))
    for box in obstacles(w, p["z"]):
        if 0.25 < box[2] < 3 and box[3] > 0.56:
            continue
        if any(hit(p["x"] + u * i / n, p["z"] + v * i / n, box, 0) for i in range(1, n)):
            return True
    return False


def sockets(w, p, o):
    """Each entry is car ID, slot, centre, angular miss, distance and rejection reason."""
    for i, c in w["cars"].items():
        if c.get("carrier") or dist(p, c) > 6.7:
            continue
        u, v = rotate(p["x"] - c["x"], p["z"] - c["z"], -c["a"])
        for s in fits(c, o):
            k = part(s)
            a, height, depth = anchor(c, s)
            pos = attached(c, s)
            along, miss = ray(p, pos)
            if along < 0.1 or along > 5.2:
                continue
            reason = ""
            lid = service_lid(c["model"], k)
            if (
                k in ("motor", "radiator", "battery", "coolant", "oil")
                and lid in c["parts"]
                and c["open"].get(lid, 0) < 0.57
            ):
                reason = "Önce arka motor kapağını aç" if lid == "trunk" else "Önce kaputu aç"
            elif k == "fuel" and o.get("amount", 0) > 0 and c.get("diesel", False) != o.get("diesel", False):
                reason = "Motorin gerekli" if c.get("diesel") else "Benzin gerekli"
            elif c["model"] != "bike" and k in ("door", "wheel", "fuel") and u * a < 0.03:
                reason = "Aracın diğer tarafına geç"
            elif (
                k in ("lamp", "hood", "glass", "motor", "radiator", "battery", "coolant", "oil") and lid == "hood" and v > 0.15 and c["model"] != "bike"
            ):
                reason = "Aracın önüne geç"
            elif (k in ("trunk", "rear") or lid == "trunk") and v < 0:
                reason = "Aracın arkasına geç"
            elif k == "seat" and abs(u) > 0.1 and a * u < -0.06:
                reason = "Koltuğun olduğu tarafa geç"
            elif k in ("motor", "battery", "radiator", *FLUIDS) and c["running"]:
                reason = "Önce kontağı kapat"
            elif abs(c["speed"]) > 0.55 or c["flip"]:
                reason = "Aracı durdur ve düzelt"
            elif s == ROOF and any(
                tuple(weld[:2]) == ("cars", i) and abs(weld[2]) < 0.74
                and weld[3] > height - 0.8 and abs(weld[4] - depth) < 0.72
                for obj in w["items"].values() if (weld := obj.get("weld"))
            ):
                reason = "Önce çatıdaki kaynağı sök"
            elif along > (4.45 if s == ROOF else 3.42):
                reason = "Yuvaya yaklaş"
            elif miss < 0.59 and through_wall(w, p, pos):
                reason = "Yuva engelin arkasında"
            radius = {
                "hood": 0.385,
                "trunk": 0.294,
                "glass": 0.319,
                "rear": 0.29,
                "seat": 0.256,
                "door": 0.296,
                "wheel": 0.236,
                "motor": 0.243,
                "radiator": 0.202,
            }.get(k, 0.158)
            yield i, s, pos, miss / (radius + along * 0.018), along, reason


def selection(w, p, o):
    choices = list(sockets(w, p, o))
    if not choices:
        return None
    return min(choices, key=lambda q: (q[3] > 1, bool(q[5]), q[3] + q[4] * 0.024))


def sand_target(w, p, target):
    if target:
        kind, i, s = target
        if kind == "item" and part(s) in ("hood", "door", "motor", "trunk"):
            return kind, i, s
        if kind == "car" and (part(s) in ("hood", "door", "motor", "trunk")):
            return kind, i, s
    for i, c in w["cars"].items():
        if dist(c, p) > 5.2:
            continue
        x, z = rotate(p["x"] - c["x"], p["z"] - c["z"], -c["a"])
        dx, dz = rotate(sin(p["a"]), -cos(p["a"]), -c["a"])
        for j in range(1, 33):
            t = 0.1 * j
            height = p["y"] + p["height"] + t * sin(p["look"]) - c["y"]
            if (
                0.29 < height < PROFILE[c["model"]][2] + 0.07
                and abs(x + dx * t * cos(p["look"])) < MODELS[c["model"]][1] * 0.5
                and abs(z + dz * t * cos(p["look"])) < MODELS[c["model"]][2] * 0.5
            ):
                if not through_wall(w, p, (p["x"] + t * sin(p["a"]), height, p["z"] - t * cos(p["a"]))):
                    return "car", i, "body"
                break
    return None


def hinge(now, goal, velocity, dt, large=False):
    # Spring damper for automatic opening. A released handle coasts to a stop.
    if goal is None:
        velocity *= max(0.0, 1.0 - dt * 5.9)
    else:
        omega = 5.35 if large else 13.8
        velocity += dt * (omega**2 * (goal - now) - 1.73 * omega * velocity)
    value = now + velocity * dt
    if value <= 0 or value >= 1:
        value = clamp(value, 0.0, 1.0)
        velocity *= -0.115
    if goal is not None and abs(value - goal) < 0.007 and abs(velocity) < 0.085:
        return goal, 0.0
    if goal is None and abs(velocity) < 0.019:
        return value, 0.0
    return value, velocity
