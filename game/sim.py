"""Authoritative simulation, shared unchanged by offline games and LAN hosts."""

from math import cos, hypot, sin, sqrt
from random import Random

from . import carry, customs, devices, haul, survival
from .carry import held_position
from .carry import release as drop
from .interaction import (
    anchor,
    attached,
    cabin_target,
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
    PROFILE,
    SLOTS,
    cabin,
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
        "cash": devices.START,
        "hp": 100.0,
        "food": 100.0,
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
    if slot in survival.GUNS:
        w["items"][i]["ammo"] = survival.GUNS[slot][2]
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
        "trailers": {"1": haul.trailer(seed), "2": haul.transporter(seed)},
        "visited": [],
        "zombies": {},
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
    supplies = survival.supplies(rng, kind, n)
    if n > 1 and (kind in (2, 6, 7) or rng.random() < 0.67):
        survival.spawn(w, n, x, z, rng)
    if kind not in (0, 4) or abs(n) == 1:
        # A separate draw keeps every existing stop's supplies and enemies reproducible.
        if n >= 3 and kind != 2 and Random(w["seed"] * 1000003 + n * 7919).randrange(20) == 0:
            m = "sport"
        c = vehicle(m, x, y, z, True)
        if m == "sport":
            c["rust"] = {s: 0.12 for s in ("body", *c["parts"])}
        if kind == 2:
            for slot in ("battery", "motor", "wheel_0"):
                c["parts"].remove(slot)
            c["health"] = 67
        w["cars"][str(n)] = c
    for i, slot in enumerate(supplies):
        xx, zz = x - 4 + i * 1.56, z + 4 + rng.random()
        ident = item(w, slot, m, (xx, ground(xx, zz, w["seed"]), zz))
        if slot in FLUIDS:
            w["items"][ident]["amount"] = round(rng.uniform(1.2, 21 if slot == "fuel" else 7), 1)

    extras = ["motor"] if 1 <= n <= 4 or rng.random() < 0.34 else []
    if rng.random() < 0.35:
        extras.append("sandpaper")
    if rng.random() < 0.42:
        extras.append("wheel_0")
    if kind in (1, 2, 4) or rng.random() < 0.23:
        extras.append(rng.choice([*customs.SPRAYS, *customs.DECALS]))
    for j, s in enumerate(extras):
        xx, zz = x - 2.2 + 2.2 * j, z - 3.7
        key = item(w, s, "truck" if j == 2 else m, (xx, ground(xx, zz, w["seed"]), zz))
        if s == "motor":
            w["items"][key]["cylinders"] = (4, 8, 12, 16)[(abs(n) - 1) % 4]


def remove_player(w, pid):
    p = w["people"].pop(pid)
    drop(w, p)
    if p["car"]:
        c = w["cars"][p["car"]]
        p["x"], p["y"], p["z"] = world(c, 2, 0, 0)
        if p["seat"] == "seat_0":
            c["running"] = False
    w.setdefault("wallets", {})[p["name"]] = p.get("cash", devices.START)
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
        if i not in held and "launch" not in o and dist(o, p) < 5:
            height = {"sandpaper": 0.03, "hood": 0.07, "trunk": 0.15, "battery": 0.14, "lamp": 0.12}.get(
                part(o["slot"]), 0.36
            )
            candidate(
                "item",
                i,
                o["slot"],
                o["x"],
                o["y"] if o.get("weld") else o["y"] + height,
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
        if o["slot"] in devices.PRICES and o["slot"] not in survival.GUNS:
            return ""
        if o["slot"] in customs.SPRAYS or o["slot"] in customs.DECALS:
            return label(o) + " • Araca uygula"
        if o["slot"] in ("medkit", "food", "nitro"):
            return label(o) + " • Kullan"
        if o["slot"] in survival.GUNS:
            return ""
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
    if kind == "item" and w["items"][i].get("weld"):
        return ""
    if kind == "leaf":
        return "Çekmece" if i == "drawer" else "Aç / kapat"
    return label(w["items"][i]) + " al" if kind == "item" else NAMES[part(s)] + " • araç"


def passage(c, p, x, z, key):
    if not p or c["flip"]:
        return False
    inside = p.get("cabin") == key
    if not inside and (p["height"] > 1.22 or abs(c["speed"]) > 1):
        return False
    m = c["model"]
    u, v = rotate(x - c["x"], z - c["z"], -c["a"])
    front, back, _ = cabin(m)
    if not front + 0.16 < v < back - 0.16:
        return False
    if inside and abs(u) < abs(SLOTS[m]["door_0"][0]) - 0.22:
        return True
    span = PROFILE[m][3]
    for slot, (sx, _, sz) in SLOTS[m].items():
        if part(slot) == "door" and sx * u > 0 and sz + 0.17 < v < sz + span - 0.13:
            return slot not in c["parts"] or c["open"].get(slot, 0) > 0.42
    return False


def blocked(w, x, z, exclude="", walker=None):
    if any(haul.walking_block(t, x, z, walker) for t in w.get("trailers", {}).values()) or any(
        hit(x, z, b) for b in obstacles(w, z)
    ):
        return True
    for i, c in w["cars"].items():
        if i == exclude or abs(x - c["x"]) > 5 or abs(z - c["z"]) > 5:
            continue
        if hit(x, z, carbox(c)) and not passage(c, walker, x, z, i):
            return True
        for s, t in c["open"].items():
            if s.startswith("door_") and t > 0.05 and hit(x, z, panel(c, s, t), 0.21):
                return True
    return False


def enter(w, p, i, s=""):
    c = w["cars"][i]
    if c.get("carrier"):
        return tell(p, "Önce aracı dorseden indir")
    if abs(c["speed"]) > 1 or c["flip"]:
        return tell(p, "Önce aracı durdur ve düzelt")
    seats = sorted(k for k in c["parts"] if part(k) == "seat" and k not in occupied(w, i))
    if not seats:
        return tell(p, "Boş koltuk yok")
    seat = s if s in seats else seats[0]
    p.update(drag="", drag_car=None, grip=0)
    p.update(last_car=i, car=i, seat=seat, a=c["a"], look=0.0, cabin="", vy=0, stride=0, gait=0)
    tell(p, "Sürücü koltuğu" if seat == "seat_0" else "Yolcu koltuğu")


def action(w, p, act, value=0):
    if p.get("dead"):
        if act == "respawn":
            revive(w, p, value)
        return
    if act == "trade":
        return tell(p, devices.trade(w, p, value))
    if act == "wrench" and not p["car"]:
        if p["hold"]:
            return tell(p, "Anahtar için önce elini boşalt")
        p.update(wrench=not p.get("wrench"), source="", drag="", drag_car=None)
        return tell(p, "Şalteri E ile seç" if p["wrench"] else "Anahtar kaldırıldı")
    if p.get("wrench"):
        if act in ("use", "take"):
            return tell(p, devices.use(w, p, devices.target(w, p)))
        if act not in ("jump", "release"):
            return
    if act == "snap":
        p["snap"] = not p.get("snap")
        return tell(p, "Yüzeye hizalama açık" if p["snap"] else "Serbest taşıma")
    if act == "power" and p["car"]:
        choices = [
            i
            for i, o in w["items"].items()
            if o["slot"] == "switch" and o.get("weld") and tuple(o["weld"][:2]) == ("cars", p["car"])
        ]
        if choices:
            return tell(p, devices.use(w, p, min(choices, key=lambda i: dist(w["items"][i], p))))
        return tell(p, "Araca kaynaklı şalter yok")
    if act == "use" and not p["car"] and not p["hold"]:
        key = devices.target(w, p)
        if key and w["items"][key]["slot"] == "switch":
            return tell(p, devices.use(w, p, key))
    if act == "weld" and not p["car"] and not p.get("pour"):
        if p["hold"] and p.get("snap") and not w["items"][p["hold"]].get("snapped"):
            return tell(p, "Yüzeye bak veya V ile serbest taşımaya geç")
        device = devices.target(w, p) if not p["hold"] else None
        target = ("item", device, w["items"][device]["slot"]) if device else aim(w, p)
        return tell(p, carry.weld(w, p, None if p["hold"] else target))
    if act == "shoot":
        return survival.shoot(w, p)
    if act == "winch" or (act == "ramp" and not p["car"]):
        return tell(p, haul.cargo_action(w, p, act == "winch"))
    if p.get("pour") and act in ("fill", "use", "take", "drop"):
        p.pop("pour")
        if act in ("fill", "use"):
            return tell(p, "Dolum durdu")
    if act == "release":
        p.update(drag="", drag_car=None)
        return
    if act == "drag" and p.get("drag_car"):
        car_id, slot = p["drag_car"]
        c = w["cars"].get(car_id)
        aboard = car_id in (p["car"], p.get("cabin"))
        if c and slot in c["parts"] and (aboard or (dist(p, c) < 5 and abs(c["speed"]) < 1)):
            c["hinges"][slot] = clamp(c["hinges"].get(slot, 0) * 0.43 + value * 27, -4, 4)
        else:
            p["drag_car"] = None
        return
    aboard = p["car"] or p.get("cabin")
    if aboard and act == "take" and not p["hold"]:
        c = w["cars"][aboard]
        slot = cabin_target(c, p)
        if slot:
            p.update(drag="", drag_car=(aboard, slot))
            c["open"].pop("goal:" + slot, None)
            return
    if p["car"]:
        c = w["cars"][p["car"]]
        if act in ("use", "enter"):
            if abs(c["speed"]) > 1:
                return tell(p, "İnmek için dur")
            slots = SLOTS[c["model"]]
            sx, _, sz = slots[p["seat"]]
            span = PROFILE[c["model"]][3]
            door = min(
                (s for s in slots if part(s) == "door"),
                key=lambda s: hypot(slots[s][0] - sx, slots[s][2] + span * 0.55 - sz),
            )
            if door in c["parts"] and c["open"].get(door, 0) < 0.58:
                c["open"]["goal:" + door] = 1.0
                p["drag_car"] = None
                return tell(p, "Kapı açılınca tekrar inme tuşuna bas")
            side, _, hinge_z = slots[door]
            for distance, frac in ((0.68, 0.88), (0.92, 1.03), (1.24, 1.06), (0.58, 0.7)):
                x = side + distance * (1 if side > 0 else -1)
                z = hinge_z + span * frac
                a, _, b = world(c, x, 0, z)
                if not blocked(w, a, b) and not any(
                    other is not p
                    and not other["car"]
                    and not other.get("dead")
                    and hypot(other["x"] - a, other["z"] - b) < 0.65
                    for other in w["people"].values()
                ):
                    p.update(
                        x=a,
                        y=ground(a, b, w["seed"]),
                        z=b,
                        car="",
                        seat="",
                        look=0.0,
                        drag_car=None,
                        height=1.65,
                    )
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
        drop(w, p, throw=value > 0, swing=True)
        if obj and obj.get("cargo"):
            tell(p, "Yük dorseye sabitlendi")
        return
    if act == "tilt":
        p["tilt"] = clamp(p.get("tilt", 0) + value, -1.57, 1.57)
    if act == "reach":
        p["reach"] = clamp(p["reach"] + value, 0.45, 4.2)
    if act == "rotate":
        p["twist"] += value
    if act not in ("use", "take", "remove", "fill", "enter", "drag"):
        return
    if p["hold"]:
        o = w["items"][p["hold"]]
        s = o["slot"]
        if s in survival.GUNS and act == "take":
            return survival.shoot(w, p)
        if act == "use" and (s in customs.SPRAYS or s in customs.DECALS):
            return tell(p, customs.apply(w, p, o, sand_target(w, p, aim(w, p))))
        if s in ("food", "medkit", "nitro") and act == "use":
            return tell(p, survival.consume(w, p, o))
        if s == "sandpaper" and act in ("take", "use"):
            return sand(w, p, o)
        if act == "take":
            return drop(w, p, swing=True)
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
            p["pour"] = (i, s, p["hold"])
            return tell(p, "Dolum başladı • E / R ile durdur")
        else:
            c["rust"][slot] = o.get("rust", 1.0)
            c["parts"].append(slot)
            if slot == "motor":
                c["engine_model"] = o["model"]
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
        if w["items"][key].get("weld"):
            if act == "remove":
                return tell(p, carry.weld(w, p, target))
            return tell(p, "Z ile kaynağı sök")
        if act in ("take", "use"):
            o = w["items"][key]
            w["moving"].pop(key, None)
            for field in ("cargo", "load", "vx", "vy", "vz", "swing", "swing_angle"):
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
    if c.get("carrier"):
        return tell(p, "Önce aracı indir")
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
            obj.update(health=c["health"], cylinders=c["cylinders"], model=c.get("engine_model", c["model"]))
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


def update_grip(w, p, dt):
    target = None
    if p.get("wrench") and not p["car"]:
        dx, dz = rotate(0.32, -0.63 * cos(p["look"]), p["a"])
        target = p["x"] + dx, p["y"] + p["height"] - 0.26 + 0.63 * sin(p["look"]), p["z"] + dz
        p["hand_side"] = 1
    elif p.get("drag_car"):
        key, slot = p["drag_car"]
        c = w["cars"].get(key)
        if c and slot in c["parts"] and (p["car"] == key or dist(c, p) < 5):
            x, y, z = anchor(c, slot)
            if part(slot) == "door":
                # Use the interior pull or the exterior handle, in the rotating door frame.
                x, y, z = SLOTS[c["model"]][slot]
                side = -1 if x < 0 else 1
                waist, span = PROFILE[c["model"]][2:]
                angle = -side * c["open"].get(slot, 0) * 1.28
                if key in (p["car"], p.get("cabin")):
                    dx, dz = rotate(-side * 0.155, span * 0.56, angle)
                    y += (waist - y) * 0.48
                else:
                    dx, dz = rotate(side * 0.058, span - 0.207, angle)
                    y = waist - 0.143
                x, z = x + dx, z + dz
            if p["car"]:
                sx, sy, sz = SLOTS[c["model"]][p["seat"]]
                target = (x - sx, y - sy + 0.43, z - sz)
            else:
                x, y = rotate(x, y, c["roll"] + c["flip"])
                y, z = rotate(y, z, c["pitch"])
                target = world(c, x, y, z)
        else:
            p["drag_car"] = None
    elif p.get("drag"):
        k = p["drag"]
        x, z, a, _ = leaf(k, w["doors"][k])
        if hypot(x - p["x"], z - p["z"]) < 6:
            offset = LEAVES[k][2] * 0.35
            target = (x + offset * cos(a), 0.79 if k == "drawer" else 1.24, z + offset * sin(a))
        else:
            p["drag"] = ""
    elif p["hold"]:
        o = w["items"][p["hold"]]
        target = o["x"], o["y"], o["z"]
    if target and not p["car"]:
        x, y, z = target
        u, v = rotate(x - p["x"], z - p["z"], -p["a"])
        target = u, y - p["y"], v
    if target:
        if not p.get("grip"):
            p["hand_side"] = -1 if target[0] < 0 else 1
        p["target"] = target
    p["grip"] = approach(p.get("grip", 0), float(bool(target)), dt * 7)
    if not p["grip"]:
        p.pop("target", None)


def pour(w, p, dt):
    key, slot, ident = p["pour"]
    o = w["items"].get(ident)
    c = w["cars"].get(key)
    q = selection(w, p, o) if o and p["hold"] == ident and c else None
    if (
        not q
        or q[0] != key
        or q[3] > 1.45
        or q[5]
        or (slot == "oil" and "motor" not in c["parts"])
        or (slot == "coolant" and "radiator" not in c["parts"])
    ):
        p.pop("pour")
        return tell(p, "Dolum kesildi • Depo ağzına bak ve kontağı kapat")
    rate = {"fuel": 3.2, "oil": 0.95, "coolant": 1.35}[slot]
    amount = max(0, min(o["amount"], CAPS[slot] - c[slot], dt * rate))
    c[slot] += amount
    o["amount"] -= amount
    if o["amount"] < 1e-6 or CAPS[slot] - c[slot] < 1e-6:
        p.pop("pour")
        if o["amount"] < 1e-6:
            del w["items"][ident]
            p["hold"] = ""
        tell(p, f"{NAMES[slot]} • {c[slot]:.1f} L")


def die(w, p):
    if p["car"]:
        p["last_car"] = p["car"]
        if p["seat"] == "seat_0":
            w["cars"][p["car"]]["running"] = False
    p.pop("pour", None)
    drop(w, p)
    p.update(
        wrench=False, source="", dead=True, car="", seat="", cabin="", drag="", drag_car=None, vy=0, timer=0
    )
    p.pop("target", None)


def landing(w, point, ignore=None):
    x, z = (point["x"], point["z"]) if point else (0, 10.5)
    for radius in (1.6, 2.4, 4, 6, 9, 12) if point else (0, 1, 2, 4):
        for i in range(16):
            angle = i * 0.392699
            u, v = x + radius * cos(angle), z + radius * sin(angle)
            if not blocked(w, u, v) and not any(
                q is not ignore and not q.get("dead") and hypot(u - q["x"], v - q["z"]) < 0.75
                for q in w["people"].values()
            ):
                return u, ground(u, v, w["seed"]), v
    return None


def teleport(w, p, target):
    if p is target or p.get("dead") or target.get("dead"):
        raise ValueError("İki farklı, hayatta olan oyuncu seç")
    spot = landing(w, target, p)
    if not spot:
        raise ValueError("Oyuncunun yanında boş yer yok")
    if p["car"] and p["seat"] == "seat_0":
        w["cars"][p["car"]].update(running=False, brake=True)
    drop(w, p)
    for field in ("pour", "target", "fatal"):
        p.pop(field, None)
    p.update(
        x=spot[0],
        y=spot[1],
        z=spot[2],
        car="",
        seat="",
        cabin="",
        vy=0,
        drag="",
        drag_car=None,
        grip=0,
        carry=0,
        sit=0,
        gait=0,
        height=1.65,
    )
    tell(p, target["name"] + " adlı oyuncunun yanına ışınlandın")


def revive(w, p, choice):
    if choice == -1:
        point = w["cars"].get(p.get("last_car", "0"))
    elif choice == 0:
        point = min(
            (q for q in w["people"].values() if q is not p and not q.get("dead")),
            key=lambda q: dist(p, q),
            default=None,
        )
        if not point:
            return tell(p, "Hayatta olan arkadaş yok")
    else:
        point = None
    spot = landing(w, point)
    if not spot:
        return tell(p, "Yer kapalı • Başka bir nokta seç")
    p.update(
        x=spot[0],
        y=spot[1],
        z=spot[2],
        hp=100.0,
        food=85.0,
        dead=False,
        height=1.65,
        vy=0,
        gait=0,
        sit=0,
        carry=0,
        grip=0,
    )
    tell(p, "Yeniden doğdun")


def tick(w, inputs, dt=STEP):
    w["tick"] += 1
    w["clock"] = (w["clock"] + dt * 0.01) % 24
    drivers = {}
    handbrakes = set()
    for pid, p in w["people"].items():
        keys = inputs.get(pid, ())
        p["timer"] = max(0, p["timer"] - dt)
        if p.get("dead"):
            continue
        survival.needs(w, p, keys, dt)
        if p.get("pour"):
            pour(w, p, dt)
        if "polish" in keys and p["hold"] and not p["car"] and w["tick"] >= p.get("next_rub", 0):
            paper = w["items"][p["hold"]]
            if paper["slot"] == "sandpaper":
                sand(w, p, paper)
        p["sit"] = approach(p.get("sit", 0), float(bool(p["car"])), dt * 4)
        p["carry"] = approach(p.get("carry", 0), float(bool(p["hold"])), dt * 6)
        if p["car"]:
            c = w["cars"][p["car"]]
            if p["seat"] == "seat_0":
                drivers[p["car"]] = set(keys)
            if "hand" in keys:
                handbrakes.add(p["car"])
            p.update(x=c["x"], y=c["y"], z=c["z"])
        else:
            low = "duck" in keys or p.get("cabin")
            p["height"] = approach(p["height"], 1.04 if low else 1.65, dt * 4)
            moved = 0
            u = ("right" in keys) - ("left" in keys)
            v = ("brake" in keys) - ("gas" in keys)
            if u or v:
                speed = dt * (1.75 if low else 6.6 if "run" in keys else 3.85) / hypot(u, v)
                dx, dz = rotate(u * speed, v * speed, p["a"])
                start = p["x"], p["z"]
                if not blocked(w, p["x"] + dx, p["z"], walker=p):
                    p["x"] += dx
                if not blocked(w, p["x"], p["z"] + dz, walker=p):
                    p["z"] += dz
                moved = hypot(p["x"] - start[0], p["z"] - start[1])
                p["total_km"] = p.get("total_km", 0) + moved / 1000
                p["stride"] = (p.get("stride", 0) + moved * (-9 if v > 0 else 9)) % 12
            p["gait"] = approach(p.get("gait", 0), float(moved > 0), dt * 8)
            if low:
                p["cabin"] = next(
                    (
                        i
                        for i, c in w["cars"].items()
                        if hit(p["x"], p["z"], carbox(c), 0.32) and passage(c, p, p["x"], p["z"], i)
                    ),
                    "",
                )
            p["vy"] -= dt * 12
            p["y"] += p["vy"] * dt
            y = ground(p["x"], p["z"], w["seed"])
            for t in w["trailers"].values():
                pos = haul.walkway(t, p["x"], p["z"])
                if pos:
                    y = haul.deck_height(t, pos[1], y)
                    if pos[1] < 5 and p["y"] > y + 2.65 - p["height"]:
                        p.update(y=y + 2.65 - p["height"], vy=min(0, p["vy"]))
                    break
            if p.get("cabin"):
                c = w["cars"][p["cabin"]]
                y = c["y"] + PROFILE[c["model"]][2] - 0.74
                p["vy"] = 0
                p["y"] = approach(p["y"], y, dt * 5)
            elif p["y"] <= y:
                if p["vy"] < -13:
                    p["fatal"] = True
                p["y"], p["vy"] = y, 0.0
            if p["hold"]:
                carry.hold(w, p, dt)
        if w["tick"] % 30 == 1:
            for n in nearby(p["z"]):
                if abs(stop(n, w["seed"])[2] - p["z"]) < 330 and abs(stop(n, w["seed"])[0] - p["x"]) < 360:
                    populate(w, n)
    devices.power(w)
    for k in list(w["targets"].keys() | w["hinges"].keys()):
        goal = w["targets"].get(k)
        t, vel = hinge(w["doors"][k], goal, w["hinges"].get(k, 0.0), dt, k in ("left", "right"))
        w["hinges"][k] = 0.0
        x, z, a, s = leaf(k, t)
        if any(
            not o.get("dead") and hit(o["x"], o["z"], (x, z, s, 0.13, a), 0.29) for o in w["people"].values()
        ):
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
        if c.get("carrier"):
            continue
        if i in handbrakes:
            drivers.setdefault(i, set()).add("hand")
        elif c.get("handbrake"):
            c["handbrake"] = False
            c["brake"] = False
        if c.get("shake"):
            c["shake"] = max(0, c["shake"] - dt)
        if (
            not c["running"]
            and not c.get("thrust")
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
                speed = c["hinges"].get(slot, 0.0)
                t, vel = hinge(c["open"].get(slot, 0), goal, speed, dt)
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
                        not p.get("dead") and not p["car"] and hit(p["x"], p["z"], panel(c, slot, t), 0.2)
                        for p in w["people"].values()
                    ):
                        continue
                    if not t and c["open"].get(slot, 0) > 0.001 and speed < -1.75:
                        c["shake"] = 0.46
                        c["kick"] = speed * (1 if slot.endswith(("0", "2")) else -1)
                c["open"][slot] = t
                if vel:
                    c["hinges"][slot] = vel
                else:
                    c["hinges"].pop(slot, None)
                if t == goal:
                    c["open"].pop(k, None)
        riders = [
            (p, rotate(p["x"] - c["x"], p["z"] - c["z"], -c["a"]))
            for p in w["people"].values()
            if p.get("cabin") == i
        ]
        before = c["km"]
        step_car(w, c, drivers.get(i, ()), dt)
        for rider in w["people"].values():
            if i in (rider["car"], rider.get("cabin")):
                rider["total_km"] = rider.get("total_km", 0) + (c["km"] - before)
        for rider, (u, v) in riders:
            rider["x"], _, rider["z"] = world(c, u, 0, v)
    survival.enemies(w, dt)
    carry.welded(w)
    for p in w["people"].values():
        if not p.get("dead") and (p.pop("fatal", False) or p.get("hp", 100) <= 0):
            die(w, p)
        if not p.get("dead"):
            update_grip(w, p, dt)
    carry.loose(w, dt)
