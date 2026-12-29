"""Authoritative simulation, shared unchanged by offline games and LAN hosts."""

from math import cos, hypot, sin, sqrt
from random import Random

from . import carry, haul
from .carry import held_position
from .carry import release as drop
from .interaction import (
    anchor,
    attached,
    hinge,
    label,
    sand_target,
    selection,
    through_wall,
)
from .layout import (
    CAPS,
    FACTORY,
    FLUIDS,
    LEAVES,
    NAMES,
    carbox,
    clamp,
    dist,
    ground,
    hit,
    leaf,
    nearby,
    obstacles,
    panel,
    part,
    rotate,
    spawn_points,
    stop,
    world,
)
from .physics import STEP, fault, shift, step_car, vehicle


def player(name, index=0):
    return {
        "name": name,
        "x": (0, 1, -1, 2)[index % 4],
        "y": 0.0,
        "z": 10.5 + index // 4,
        "a": 0.0,
        "look": 0.0,
        "height": 1.65,
        "vy": 0.0,
        "hold": "",
        "reach": 1.55,
        "twist": 0.0,
        "car": "",
        "seat": "",
        "msg": "",
        "timer": 0.0,
    }


def item(w, slot, model, pos):
    i = str(w["serial"])
    w["serial"] += 1
    w["items"][i] = {
        "slot": slot,
        "model": model,
        "x": pos[0],
        "y": pos[1],
        "z": pos[2],
        "a": 0.0,
        "amount": 25 if slot == "fuel" else 7 if slot in FLUIDS else 0,
    }
    if slot == "motor":
        w["items"][i]["cylinders"] = FACTORY[model]
    if slot == "sandpaper":
        w["items"][i]["life"] = 120
    return i


def new_world(seed, limit=1, m="truck"):
    w = {
        "seed": seed,
        "limit": limit,
        "clock": 9.0,
        "serial": 1,
        "people": {},
        "items": {},
        "moving": {},
        "cars": {"0": vehicle(m, 0, 0, 0)},
        "doors": {k: 0.0 for k in LEAVES},
        "targets": {},
        "hinges": {},
        "trailers": {"1": haul.trailer(seed)},
        "visited": [],
        "roster": {},
        "tick": 0,
    }
    for slot, loc in spawn_points(m, seed):
        item(w, slot, m, loc)
    item(w, "sandpaper", m, (-15.65, 1.02, -8.0))
    return w


def populate(w, n):
    if n in w["visited"]:
        return
    w["visited"].append(n)
    x, y, z, kind = stop(n, w["seed"])
    rng = Random(w["seed"] + n * 8191)
    m = ("wagon", "pickup", "sedan", "van")[(abs(n) - 1) % 4]
    supplies = [
        ["fuel", "oil", "coolant", "fuel"],
        ["motor", "oil", "coolant", "battery", "radiator", "wheel_0"],
        ["battery", "motor", "wheel_0", "lamp_0", "fuel", "seat_0"],
        ["coolant", "fuel", "wheel_0"],
        ["oil", "fuel", "lamp_1", "radiator", "seat_0"],
        ["fuel", "battery", "oil"],
    ][kind]
    if kind not in (0, 4) or abs(n) == 1:
        c = vehicle(m, x, y, z, True)
        if kind == 2:
            for slot in ("battery", "motor", "wheel_0"):
                c["parts"].remove(slot)
            c["health"] = 67
        w["cars"][str(n)] = c
    for i, slot in enumerate(supplies):
        xx, zz = x - 4 + i * 1.56, z + 4 + rng.random()
        item(w, slot, m, (xx, ground(xx, zz, w["seed"]), zz))

    for j, s in enumerate(("motor", "sandpaper", "wheel_0")):
        xx, zz = x - 2.2 + 2.2 * j, z - 3.7
        key = item(w, s, "truck" if j == 2 else m, (xx, ground(xx, zz, w["seed"]), zz))
        if not j:
            w["items"][key]["cylinders"] = (4, 8, 12, 16)[(abs(n) - 1) % 4]


def remove_player(w, pid):
    p = w["people"].pop(pid)
    drop(w, p)
    if p["car"]:
        c = w["cars"][p["car"]]
        p["x"], p["y"], p["z"] = world(c, 2, 0, 0)
        if p["seat"] == "seat_0":
            c["running"] = False
    w["roster"][p["name"]] = [p["x"], p["y"], p["z"]]


def tell(p, msg):
    p.update(msg=msg, timer=2.6)


def nearest(w, p, r=4.4):
    return min(
        (i for i, c in w["cars"].items() if dist(c, p) < r), key=lambda i: dist(w["cars"][i], p), default=None
    )


def occupied(w, i):
    return {p["seat"] for p in w["people"].values() if p["car"] == i}


def sand(w, p, o):
    p["next_rub"] = w["tick"] + 17
    target = sand_target(w, p, aim(w, p))
    if not target:
        return tell(p, "Paslı metale nişan al")
    kind, i, s = target
    if kind == "car":
        c = w["cars"][i]
        if abs(c["speed"]) > 0.55:
            return tell(p, "Önce aracı durdur")
        metal, key = c["rust"], s
    else:
        metal, key = w["items"][i], "rust"
    if metal.get(key, 1) <= 0:
        return tell(p, "Yüzey temiz")
    metal[key] = max(0.0, metal.get(key, 1) - 0.34)
    o["life"] -= 1
    if o["life"] <= 0:
        del w["items"][p["hold"]]
        p["hold"] = ""
        return tell(p, "Zımpara yırtıldı")
    tell(p, f"Pas %{round(100 * metal[key])}  •  Zımpara {o['life']}/120")


def aim(w, p):
    # Screen-centre picking. A ray that crosses a solid wall can't select through it.
    best = 10
    choice = None
    sx, sz = sin(p["a"]), -cos(p["a"])
    dy = sin(p["look"])
    dx, dz = sx * cos(p["look"]), sz * cos(p["look"])

    def candidate(kind, key, slot, x, y, z, r):
        nonlocal choice, best
        u, v, j = x - p["x"], y - p["y"] - p["height"], z - p["z"]
        length = hypot(u, v, j)
        if length > 3.9 + r:
            return
        ahead = u * dx + v * dy + j * dz
        if ahead < 0.02:
            return
        miss = sqrt(max(0, length * length - ahead * ahead))
        if miss > r + 0.085 * ahead:
            return
        score = miss / (r + 0.1) + ahead * 0.14
        if score >= best:
            return
        if kind in ("item", "car") and through_wall(w, p, (x, y, z)):
            return
        choice = (kind, key, slot)
        best = score

    for k, t in w["doors"].items():
        x, z, a, s = leaf(k, t)
        for u in (-0.4, 0, 0.4):
            candidate(
                "leaf", k, "", x + cos(a) * s * u, 1.35 if k != "drawer" else 0.79, z + sin(a) * s * u, 0.72
            )
    held = {q["hold"] for q in w["people"].values()}
    for i, o in w["items"].items():
        if i not in held and dist(o, p) < 5:
            height = {"sandpaper": 0.03, "hood": 0.07, "trunk": 0.15, "battery": 0.14, "lamp": 0.12}.get(
                part(o["slot"]), 0.36
            )
            candidate(
                "item",
                i,
                o["slot"],
                o["x"],
                o["y"] + height,
                o["z"],
                0.3 if o["slot"] == "sandpaper" else 0.51,
            )
    for i, c in w["cars"].items():
        if dist(c, p) > 7:
            continue
        side, longitudinal = rotate(p["x"] - c["x"], p["z"] - c["z"], -c["a"])
        for s in c["parts"]:
            x, _y, z = anchor(c, s)
            if part(s) in ("wheel", "door") and side * x < 0:
                continue
            k = part(s)
            if k in ("motor", "battery", "radiator", "hood", "lamp", "glass") and longitudinal > 0.41:
                continue
            if (
                k in ("motor", "battery", "radiator")
                and "hood" in c["parts"]
                and c["open"].get("hood", 0) < 0.35
            ):
                continue
            candidate(
                "car",
                i,
                s,
                *attached(c, s),
                0.42 if k in ("door", "hood", "trunk", "glass", "rear") else 0.24,
            )
    return choice


def hint(w, p):
    if p["car"]:
        return ""
    if p["hold"]:
        o = w["items"][p["hold"]]
        if o["slot"] == "sandpaper":
            return label(o) + " • Zımparala"
        q = selection(w, p, o)
        if q and q[3] <= 1:
            if q[1].startswith("seat_") and not q[5]:
                return ("Sürücü" if q[1] == "seat_0" else "Yolcu") + " koltuğu • Tak"
            return q[5] or (label(o) + (" • Doldur" if o["slot"] in FLUIDS else " • Tak"))
        target = aim(w, p)
        if target and target[0] == "leaf":
            return "Aç / kapat"
        return label(o) + (" • Yuvayı hedefle" if q else " • Uygun yuvaya yaklaş")
    a = aim(w, p)
    if not a:
        return "Araca bin" if nearest(w, p) else ""
    kind, i, s = a
    if kind == "leaf":
        return "Çekmece" if i == "drawer" else "Aç / kapat"
    return label(w["items"][i]) + " al" if kind == "item" else NAMES[part(s)] + " • araç"


def blocked(w, x, z, exclude=""):
    if any(hit(x, z, haul.box(t)) for t in w.get("trailers", {}).values()) or any(
        hit(x, z, b) for b in obstacles(w, z)
    ):
        return True
    for i, c in w["cars"].items():
        if i == exclude or abs(x - c["x"]) > 5 or abs(z - c["z"]) > 5:
            continue
        if hit(x, z, carbox(c)):
            return True
        for s, t in c["open"].items():
            if s.startswith("door_") and t > 0.05 and hit(x, z, panel(c, s, t), 0.21):
                return True
    return False


def enter(w, p, i, s=""):
    c = w["cars"][i]
    if abs(c["speed"]) > 1 or c["flip"]:
        return tell(p, "Önce aracı durdur ve düzelt")
    seats = sorted(k for k in c["parts"] if part(k) == "seat" and k not in occupied(w, i))
    if not seats:
        return tell(p, "Boş koltuk yok")
    seat = s if s in seats else seats[0]
    p.update(drag="", drag_car=None)
    p.update(car=i, seat=seat, a=c["a"], look=0.0)
    tell(p, "Sürücü koltuğu" if seat == "seat_0" else "Yolcu koltuğu")


def action(w, p, act, value=0):
    if p["car"]:
        c = w["cars"][p["car"]]
        if act in ("use", "enter"):
            if abs(c["speed"]) > 1:
                return tell(p, "İnmek için dur")
            for x, z in ((-1.65, 0), (1.65, 0), (0, 3.7), (0, -3.7)):
                a, _, b = world(c, x, 0, z)
                if not blocked(w, a, b):
                    p.update(x=a, y=ground(a, b, w["seed"]), z=b, car="", seat="", look=0.0)
                    return
            return tell(p, "Çıkış kapalı")
        if p["seat"] != "seat_0":
            return
        if act == "fill":
            return tell(p, haul.hitch(w, p["car"]))
        if act == "ignition":
            if not c["running"] and fault(c):
                return tell(p, fault(c))
            c["running"] = not c["running"]
            tell(p, "Motor çalıştı" if c["running"] else "Kontak kapalı")
        if act == "lights":
            if not any(s.startswith("lamp_") for s in c["parts"]):
                return tell(p, "Önce bir far tak")
            c["lights"] = not c["lights"]
            tell(p, "Farlar açık" if c["lights"] else "Farlar kapalı")
        if act in ("up", "down"):
            shift(c, 1 if act == "up" else -1)
        if act == "reset" and abs(c["speed"]) < 1:
            c.update(flip=0.0, pitch=0.0, roll=0.0, tip_time=0.0)
        return
    i = nearest(w, p)
    if act == "jump" and abs(p["vy"]) < 0.001:
        p["vy"] = 4.6
    if act == "reset" and i and abs(w["cars"][i]["speed"]) < 1:
        w["cars"][i]["flip"] = 0.0
    if act == "drop":
        obj = w["items"].get(p["hold"])
        drop(w, p, throw=value > 0)
        if obj and obj.get("cargo"):
            tell(p, "Yük dorseye sabitlendi")
        return
    if act == "release":
        p.update(drag="", drag_car=None)
    if act == "tilt":
        p["tilt"] = clamp(p.get("tilt", 0) + value, -1.57, 1.57)
    if act == "reach":
        p["reach"] = clamp(p["reach"] + value, 0.8, 2.65)
    if act == "rotate":
        p["twist"] += value
    if act not in ("use", "take", "remove", "fill", "enter", "drag"):
        return
    if p["hold"]:
        o = w["items"][p["hold"]]
        s = o["slot"]
        if s == "sandpaper" and act in ("take", "use"):
            return sand(w, p, o)
        if act == "take":
            return drop(w, p)
        if act not in ("use", "fill"):
            return
        q = selection(w, p, o)
        if not q or q[3] > 1:
            target = aim(w, p)
            if act == "use" and target and target[0] == "leaf":
                key = target[1]
                w["targets"][key] = float(w["doors"][key] < 0.5)
                return
            return tell(p, "İşaretli yuvanın ortasına bak" if q else "Uygun boş yuvaya yaklaş")
        i, slot, _, _, _, reason = q
        if reason:
            return tell(p, reason)
        c = w["cars"][i]
        if s in FLUIDS:
            if s == "coolant" and "radiator" not in c["parts"]:
                return tell(p, "Önce radyatörü tak")
            if s == "oil" and "motor" not in c["parts"]:
                return tell(p, "Önce motoru tak")
            amount = min(o["amount"], CAPS[s] - c[s])
            if amount <= 0.001:
                return tell(p, "Depo dolu")
            c[s] += amount
            o["amount"] -= amount
            tell(p, f"{NAMES[s]}  +{amount:.1f} L")
            if o["amount"] > 0.01:
                drop(w, p)
                return
        else:
            c["rust"][slot] = o.get("rust", 1.0)
            c["parts"].append(slot)
            if slot == "motor":
                c["health"] = o.get("health", 100.0)
                c["cylinders"] = o.get("cylinders", FACTORY[o["model"]])
            tell(p, NAMES[part(slot)] + " takıldı")
        del w["items"][p["hold"]]
        p["hold"] = ""
        return
    if act == "enter":
        if i:
            return enter(w, p, i)
        return tell(p, "Araca yaklaş")
    if act == "drag" and p.get("drag_car"):
        car_id, slot = p["drag_car"]
        c = w["cars"].get(car_id)
        if c and dist(p, c) < 5 and slot in c["parts"] and abs(c["speed"]) < 1:
            c["hinges"][slot] = clamp(c["hinges"].get(slot, 0) * 0.43 + value * 27, -4.0, 4.0)
        return
    if act == "drag" and p.get("drag"):
        k = p["drag"]
        if k in LEAVES and hypot(p["x"] - LEAVES[k][0], p["z"] - LEAVES[k][1]) < 7:
            w["hinges"][k] = clamp(w["hinges"].get(k, 0) * 0.43 + value * 19, -3.0, 3.0)
            return
    if act == "drag":
        return
    if act == "take":
        p["drag"] = ""
        p["drag_car"] = None
    target = aim(w, p)
    if not target:
        if act == "use" and i:
            return enter(w, p, i)
        return
    kind, key, s = target
    if kind == "item":
        if act in ("take", "use"):
            o = w["items"][key]
            w["moving"].pop(key, None)
            for field in ("cargo", "load", "vx", "vy", "vz"):
                o.pop(field, None)
            p.update(hold=key, twist=0.0, tilt=0.0)
        return
    if kind == "leaf":
        if act in ("remove", "fill"):
            return
        if act == "take":
            p["drag"] = key
            w["targets"].pop(key, None)
            return
        t = w["doors"][key]
        w["targets"][key] = float(t < 0.5)
        return
    c = w["cars"][key]
    if abs(c["speed"]) > 1:
        return tell(p, "Araç hareket ediyor")
    if act == "remove":
        if s in occupied(w, key):
            return tell(p, "Koltuk dolu")
        if c["running"]:
            return tell(p, "Önce kontağı kapat")
        c["parts"].remove(s)
        c["open"].pop(s, None)
        c["open"].pop("goal:" + s, None)
        p["hold"] = item(w, s, c["model"], held_position(p))
        c["hinges"].pop(s, None)
        p.update(twist=0.0, tilt=0.0)
        obj = w["items"][p["hold"]]
        obj["rust"] = c["rust"].pop(s, 1.0)
        if s == "motor":
            obj.update(health=c["health"], cylinders=c["cylinders"])
        return
    if part(s) in ("door", "trunk", "hood"):
        if act == "take":
            p["drag_car"] = (key, s)
            c["open"].pop("goal:" + s, None)
            return
        t = c["open"].get(s, 0.0)
        c["open"]["goal:" + s] = float(t < 0.5)
    elif act == "use":
        enter(w, p, key, s)


def approach(a, b, d):
    return a + clamp(b - a, -d, d)


def tick(w, inputs, dt=STEP):
    w["tick"] += 1
    w["clock"] = (w["clock"] + dt * 0.01) % 24
    drivers = {}
    for pid, p in w["people"].items():
        keys = inputs.get(pid, ())
        p["timer"] = max(0, p["timer"] - dt)
        if "polish" in keys and p["hold"] and not p["car"] and w["tick"] >= p.get("next_rub", 0):
            paper = w["items"][p["hold"]]
            if paper["slot"] == "sandpaper":
                sand(w, p, paper)
        if p["car"]:
            c = w["cars"][p["car"]]
            if p["seat"] == "seat_0":
                drivers[p["car"]] = keys
            p.update(x=c["x"], y=c["y"], z=c["z"])
        else:
            p["height"] = approach(p["height"], 1.04 if "duck" in keys else 1.65, dt * 4)
            u = ("right" in keys) - ("left" in keys)
            v = ("brake" in keys) - ("gas" in keys)
            if u or v:
                speed = dt * (6.6 if "run" in keys else 3.85) / hypot(u, v)
                dx, dz = rotate(u * speed, v * speed, p["a"])
                start = p["x"], p["z"]
                if not blocked(w, p["x"] + dx, p["z"]):
                    p["x"] += dx
                if not blocked(w, p["x"], p["z"] + dz):
                    p["z"] += dz
                p["stride"] = (p.get("stride", 0) + hypot(p["x"] - start[0], p["z"] - start[1]) * 7.5) % 12
            else:
                p["stride"] = 0
            p["vy"] -= dt * 12
            p["y"] += p["vy"] * dt
            y = ground(p["x"], p["z"], w["seed"])
            if p["y"] <= y:
                p["y"], p["vy"] = y, 0.0
            if p["hold"]:
                carry.hold(w, p, dt)
        if w["tick"] % 30 == 1:
            for n in nearby(p["z"]):
                if abs(stop(n, w["seed"])[2] - p["z"]) < 330:
                    populate(w, n)
    for k in list(w["targets"].keys() | w["hinges"].keys()):
        goal = w["targets"].get(k)
        t, vel = hinge(w["doors"][k], goal, w["hinges"].get(k, 0.0), dt, k in ("left", "right"))
        w["hinges"][k] = 0.0
        x, z, a, s = leaf(k, t)
        if any(hit(o["x"], o["z"], (x, z, s, 0.13, a), 0.29) for o in w["people"].values()):
            continue
        if any(
            any(hit(x + j * s * cos(a), z + j * s * sin(a), carbox(c), 0.1) for j in (-0.5, 0, 0.5))
            for c in w["cars"].values()
        ):
            continue
        w["doors"][k] = t
        if vel:
            w["hinges"][k] = vel
        else:
            w["hinges"].pop(k, None)
        if t == goal:
            w["targets"].pop(k, None)
    for i, c in w["cars"].items():
        if (
            not c["running"]
            and not c["hinges"]
            and not c["open"]
            and not c["speed"]
            and c["temp"] == 25
            and i not in drivers
            and not c["flip"]
            and not c["rise"]
        ):
            continue
        goals = {k[5:] for k in c["open"] if k.startswith("goal:")}
        for slot in goals | c["hinges"].keys():
            if slot in c["parts"]:
                k = "goal:" + slot
                goal = c["open"].get(k)
                t, vel = hinge(c["open"].get(slot, 0), goal, c["hinges"].get(slot, 0.0), dt)
                c["hinges"][slot] = 0.0
                if part(slot) == "door":
                    px, pz, _, _, a = panel(c, slot, t)
                    boxes = list(obstacles(w, pz))
                    boxes.extend(
                        carbox(other) for other in w["cars"].values() if other is not c and dist(other, c) < 6
                    )
                    if any(
                        hit(px - sin(a) * d, pz + cos(a) * d, b, 0.07) for b in boxes for d in (-0.5, 0, 0.5)
                    ):
                        continue
                    if any(
                        not p["car"] and hit(p["x"], p["z"], panel(c, slot, t), 0.2)
                        for p in w["people"].values()
                    ):
                        continue
                c["open"][slot] = t
                if vel:
                    c["hinges"][slot] = vel
                else:
                    c["hinges"].pop(slot, None)
                if t == goal:
                    c["open"].pop(k, None)
        step_car(w, c, drivers.get(i, ()), dt)
    carry.loose(w, dt)
