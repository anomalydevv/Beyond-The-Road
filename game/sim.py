"""Authoritative simulation, shared unchanged by offline games and LAN hosts."""

from math import cos, hypot, pi, sin, sqrt
from random import Random

from . import carry, customs, devices, disasters, falls, haul, survival, weather
from .carry import held_position
from .carry import release as drop
from .interaction import (
    anchor,
    attached,
    cabin_target,
    hinge,
    label,
    ray,
    seat_eye,
    sand_target,
    selection,
    through_wall,
)
from .layout import (
    CAPS,
    CAN_CAPS,
    FACTORY,
    FLUIDS,
    HOUSES,
    LEAVES,
    MODELS,
    NAMES,
    PROFILE,
    ROOF,
    SLOTS,
    service_lid,
    seat_base,
    brake_lever,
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
        "amount": CAN_CAPS.get(slot, 0),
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
        "route": 1,
        "zombies": {},
        "camps": {},
        "roster": {},
        "guests": {},
        "cash_drops": {},
        "sticker_claimed": False,
        "tick": 0,
    }
    for slot, loc in spawn_points(m, seed):
        ident = item(w, slot, m, loc)
        customs.transfer(w["cars"]["0"], slot, w["items"][ident])
        if slot == "motor":
            w["items"][ident].update(cylinders=4, health=78)
    item(w, "sandpaper", m, (-15.65, 1.02, -8.0))
    return w


def test_supply(w, p, choice):
    """Local menu only. Never accept spawn requests from a network client."""
    if w["limit"] != 1 or len(w["people"]) != 1 or p is not w["people"].get("0") or p.get("dead"):
        return "Test menüsü kullanılamıyor"
    if choice == "tornado":
        return disasters.start(w, p, manual=True)
    if choice in customs.SPRAYS or choice in customs.DECALS or choice in (
        "diesel", "motor", "oil", "empty_can", "seat_0", "rifle"
    ):
        if p["hold"] or p["car"] or p.get("wrench"):
            return "Önce araçtan in ve elini boşalt"
        key = item(w, "fuel" if choice in ("diesel", "empty_can") else choice, "truck", held_position(p))
        if choice == "empty_can":
            w["items"][key]["amount"] = 0
        if choice in ("diesel", "motor"):
            w["items"][key]["diesel"] = True
        p.update(hold=key, twist=0, tilt=0, lift=0, snap=False, drag="", drag_car=None)
        return label(w["items"][key]) + " elinde"
    armed = choice == "rocket_car"
    mahmut = choice == "mahmut_car"
    if armed or mahmut:
        choice = "poyraz"
    if choice not in MODELS:
        return "Geçersiz araç"
    name, width, length = MODELS[choice][:3]
    blocks = [carbox(c) for c in w["cars"].values()]
    blocks.extend(haul.box(t) for t in w["trailers"].values())
    blocks.extend((q["x"], q["z"], 0.8, 0.8, 0) for q in w["people"].values())
    for distance in (length / 2 + 2.5, 10, 15):
        for turn in (0, pi / 4, -pi / 4, pi / 2, -pi / 2, pi):
            dx, dz = rotate(0, -distance, p["a"] + turn)
            x, z = p["x"] + dx, p["z"] + dz
            nearby_blocks = blocks + list(obstacles(w, z))
            radius = width / 2 + 0.24
            samples = (rotate(0, j * (length - width) / 8, p["a"]) for j in range(-4, 5))
            if any(hit(x + ux, z + uz, b, radius) for ux, uz in samples for b in nearby_blocks):
                continue
            c = vehicle(choice, x, ground(x, z, w["seed"]), z, True)
            c["rust"] = {s: 0 for s in ("body", *c["parts"])}
            c.update(a=p["a"], fuel=CAPS["fuel"], coolant=CAPS["coolant"], oil=4.0)
            cid = "test-" + str(w["serial"])
            w["cars"][cid] = c
            w["serial"] += 1
            if mahmut:
                c.update(stickers={"hood": "mahmut"})
                return "Mahmut çıkartmalı Poyraz hazır"
            if armed:
                switch = item(w, "switch", choice, (x, c["y"], z))
                w["items"][switch].update(panel=True, weld=("cars", cid, *devices.panel_mount(c), 0, 0))
                c["roof_rockets"] = []
                for side in (-1, 1):
                    rocket = item(w, "rocket", choice, (x, c["y"], z))
                    c["roof_rockets"].append(rocket)
                    w["items"][rocket].update(
                        control=switch, weld=("cars", cid, side * 0.53, 1.51, 0.12, 0, 0)
                    )
                carry.welded(w)
                return "Roketli Poyraz hazır • Şalterle ateşle"
            return name + " hazır"
    return "Araç için açık alana geç"


def scatter_parts(w, n, c, rng, wreck):
    if c["model"] == "bike":
        lost = ["battery", rng.choice(("wheel_0", "wheel_1")), rng.choice(("lamp_0", "motor", "seat_0"))]
    else:
        panels = [s for s in c["parts"] if part(s) in ("door", "hood", "glass", "rear", "trunk")]
        lost = rng.sample(panels, 4 if wreck else rng.randint(3, 4))
        lost += rng.sample(["motor", "battery", "radiator"], 3 if wreck else 2)
        lost += rng.sample([f"wheel_{i}" for i in range(4)], 3 if wreck else 2)
        if not wreck:
            lost.append(rng.choice(("seat_0", "lamp_0", "lamp_1")))
    # Keep the set reachable from the original stop, clear of doors and pumps.
    outside = -1 if n % 2 else 1
    spots = [(3.6, -4.6), (-3.7, -6.8), (7.5, 2.2), (8.7, 9.6),
             (1.4, -10.6), (6.7, -8.9), (10.8, -3.1), (0.2, -5.1), (4.1, -8.3), (-1.7, -9.1)]
    rng.shuffle(spots)
    if stop(n, w["seed"])[3] in HOUSES:
        spots[0] = (-1.46 * outside, 10.3)
    for slot, (u, v) in zip(lost, spots[:len(lost)], strict=True):
        x, z = c["x"] + outside*u, c["z"] + v
        key = item(w, slot, c["model"], (x, ground(x, z, w["seed"]), z))
        obj = w["items"][key]
        obj.update(salvage=n, a=rng.uniform(-pi, pi), rust=c["rust"].pop(slot, 1))
        customs.transfer(c, slot, obj)
        if slot == "motor":
            obj.update(cylinders=c["cylinders"], health=c["health"])
        elif slot.startswith(("wheel", "door")):
            obj["roll"] = pi/2
        c["parts"].remove(slot)


def populate(w, n):
    if n in w["visited"]:
        return
    w["visited"].append(n)
    x, y, z, kind = stop(n, w["seed"])
    rng = Random(w["seed"] + n * 8191)
    m = ("wagon", "pickup", "sedan", "van")[(abs(n) - 1) % 4]
    supplies = survival.supplies(rng, kind, n)
    if kind in (2, 6):
        survival.camp(w, n, x, z)
    elif n > 1 and (kind == 7 or rng.random() < 0.67):
        survival.spawn(w, n, x, z, rng)
    garage = Random(w["seed"] * 1000003 + n * 7919)
    sports = garage.randrange(100)
    if n >= 3 and kind not in (0, 2, 4) and sports < 5:
        m = "poyraz" if sports == 0 else "sport"
    elif n > 1 and 5 <= sports < 16 and kind not in (0, 2):
        m = "bike"
    special = m in ("sport", "poyraz")
    if special or m == "bike" or abs(n) == 1 or kind == 2 or (kind not in (0, 4) and garage.random() < 0.36):
        c = vehicle(m, x, y, z, True)
        if m == "bike":
            c["rust"] = {s: 0.12 for s in ("body", *c["parts"])}
        elif special:
            survival.spawn(w, n, x, z, rng, champion=True)
            c["rust"] = {s: 0.12 for s in ("body", *c["parts"])}
        else:
            c.update(fuel=garage.uniform(1, 6), health=garage.randint(44, 80))
        scatter_parts(w, n, c, garage, kind == 2)
        w["cars"][str(n)] = c

    if n == 1:
        # The first station always has one recoverable bike beside the pump.
        bike = w["cars"]["r4"] = vehicle("bike", x+3.1, y, z-2.5, True)
        bike.update(fuel=6.0, rust={s: 0.0 for s in ("body", *bike["parts"])})
        for slot, dx, dz in (("wheel_0", 2, -5.3), ("battery", 4.9, -3.4)):
            bike["parts"].remove(slot)
            key = item(w, slot, "bike", (x+dx, ground(x+dx, z+dz, w["seed"]), z+dz))
            w["items"][key].update(salvage="r4", rust=0, roll=pi/2 if slot == "wheel_0" else 0)

    if kind in (1, 2, 4) and rng.random() < 0.19:
        supplies.append(rng.choice([*customs.SPRAYS, *customs.DECALS]))
    for i, supply in enumerate(supplies):
        xx, zz = x - 3.8 + i * 1.56, z + 4 + rng.random()
        if kind in HOUSES:
            xx, zz = x + 1.51, z + 8.1 + i * 1.52
        slot = "fuel" if supply == "diesel" else supply
        model = "truck" if slot in ("wheel_0", "motor") and rng.random() < 0.5 else "sedan" if m == "bike" else m
        ident = item(w, slot, model, (xx, ground(xx, zz, w["seed"]), zz))
        obj = w["items"][ident]
        if slot in FLUIDS:
            low, high = (8, 16) if slot == "fuel" else (1.5, 4)
            obj.update(amount=round(rng.uniform(low, high), 1), diesel=supply == "diesel")
        elif slot == "motor":
            diesel = rng.random() < 0.22
            cylinders = 8 if diesel else rng.choices((4, 8, 12, 16), (49, 40, 9, 2))[0]
            obj.update(diesel=diesel, cylinders=cylinders, health=rng.randint(62, 100))


def remove_player(w, pid, saving=False):
    p = w["people"].pop(pid)
    if not saving and p["car"] and p["seat"] == "seat_0":
        w["cars"][p["car"]]["running"] = False
    # Keep the serial reserved and the object out of the live simulation.
    if p["hold"]:
        p["held_item"] = w["items"].pop(p["hold"])
        w["moving"].pop(p["hold"], None)
    w.setdefault("guests", {})[p["name"]] = p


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
        if length > (4.45 if slot == ROOF else 3.9) + r:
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
            load = o.get("stowed")
            if load and not carry.accessible(w["cars"][load[0]], load[1]):
                continue
            height = {"sandpaper": 0.03, "hood": 0.07, "trunk": 0.15, "battery": 0.14, "lamp": 0.12}.get(
                part(o["slot"]), 0.36
            )
            if part(o["slot"]) == "wheel" or o.get("salvage"):
                height = carry.support_distance(o, o.get("tilt", 0), 0, 1, 0)
            candidate(
                "item",
                i,
                o["slot"],
                o["x"],
                o["y"] if o.get("weld") or load else o["y"] + height,
                o["z"],
                0.24 if load else 0.3 if o["slot"] == "sandpaper" else 0.51,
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
            lid = service_lid(c["model"], k)
            if lid == "trunk" and longitudinal < 0:
                continue
            if lid == "hood" and k in ("motor", "battery", "radiator", "hood", "lamp", "glass") and longitudinal > 0.41 and c["model"] != "bike":
                continue
            if (
                k in ("motor", "battery", "radiator")
                and lid in c["parts"]
                and c["open"].get(lid, 0) < 0.35
            ):
                continue
            candidate(
                "car",
                i,
                s,
                *attached(c, s),
                0.42 if s == ROOF or k in ("door", "hood", "trunk", "glass", "rear") else 0.24,
            )
    return choice


def sticker_preview(w, p):
    slot = w["items"].get(p["hold"], {}).get("slot")
    if slot not in customs.STICKERS or p["car"] or p.get("dead"):
        return None
    target = sand_target(w, p, aim(w, p))
    car, _ = customs.preview(w, slot, target)
    return (target[1], car) if car else None


def aimed_can(w, p):
    target = aim(w, p)
    if target and target[0] == "item" and target[2] in FLUIDS:
        return target[1]
    return None


def hint(w, p):
    if p["car"]:
        return ""
    if p["hold"]:
        o = w["items"][p["hold"]]
        if o["slot"] in devices.PRICES and o["slot"] not in survival.GUNS:
            return ""
        if o["slot"] in customs.SPRAYS:
            return label(o) + " • Araca uygula"
        if o["slot"] in ("medkit", "food", "nitro"):
            return label(o) + " • Kullan"
        if o["slot"] in survival.GUNS:
            return ""
        if o["slot"] == "sandpaper":
            return label(o) + " • Zımparala"
        if o["slot"] in FLUIDS and aimed_can(w, p):
            return "Bidondan al" if not o["amount"] else "Bidona aktar"
        q = selection(w, p, o)
        if q and q[3] <= 1:
            if o["slot"] in FLUIDS and not o["amount"]:
                fluid = "Motorin" if q[1] == "fuel" and w["cars"][q[0]].get("diesel") else NAMES[q[1]]
                return q[5] or f"{fluid} • Bidona al"
            if q[1].startswith("seat_") and not q[5]:
                if q[1] == ROOF:
                    return "Çatı koltuğu • Tak"
                return ("Sürücü" if q[1] == "seat_0" else "Yolcu") + " koltuğu • Tak"
            return q[5] or (label(o) + (" • Doldur" if o["slot"] in FLUIDS else " • Tak"))
        target = aim(w, p)
        if target and target[:2] == ("leaf", "drawer"):
            return "Çekmece"
        return label(o) + (" • Yuvayı hedefle" if q else " • Uygun yuvaya yaklaş")
    a = aim(w, p)
    if not a:
        return "Araca bin" if nearest(w, p) else ""
    kind, i, s = a
    if kind == "item" and w["items"][i].get("weld"):
        return ""
    if kind == "leaf":
        return "Çekmece" if i == "drawer" else "Kapıyı aç / kapat"
    if kind == "car" and part(s) == "door":
        return "Kapıyı aç / kapat"
    if kind == "car" and s == ROOF:
        return "Çatı koltuğu • Otur"
    if kind == "car" and s == "trunk" and w["cars"][i]["model"] == "poyraz":
        return "Arka motor kapağı"
    return label(w["items"][i]) + " al" if kind == "item" else NAMES[part(s)] + " • araç"


def passage(c, p, x, z, key):
    if not p or c["flip"] or c["model"] == "bike":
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
    if abs(c["speed"]) > 1 or c["flip"] or c.get("motion"):
        return tell(p, "Önce aracı durdur ve düzelt")
    armed = w["items"].get(p["hold"], {}).get("slot") in survival.GUNS
    if p["hold"] and not armed:
        return tell(p, "Önce elini boşalt")
    taken = occupied(w, i)
    if s == ROOF and s in taken:
        return tell(p, "Çatı koltuğu dolu")
    seats = sorted(k for k in c["parts"] if part(k) == "seat" and k not in taken
                   and not (armed and k == "seat_0"))
    if not seats:
        return tell(p, "Silahla binmek için yolcu koltuğu gerekli" if armed else "Boş koltuk yok")
    seat = s if s in seats else ROOF if armed and ROOF in seats else seats[0]
    p.update(drag="", drag_car=None, grip=0, snap=False, brake_grip=0)
    p.update(last_car=i, car=i, seat=seat, a=c["a"], look=0.0, cabin="", vy=0, stride=0, gait=0)
    if c["model"] == "bike":
        p.update(sit=0.0, look=-0.07)
        return tell(p, "Yelkovan R4 • Gaz verirken eğilme tuşuyla ön kaldır")
    tell(p, "Çatı koltuğu" if seat == ROOF else "Sürücü koltuğu" if seat == "seat_0" else "Yolcu koltuğu")


def recipient(w, p):
    best, chosen = 1, None
    for other in w["people"].values():
        if other is p or other.get("dead") or other.get("wrench") or other["hold"] or other["seat"] == "seat_0":
            continue
        if other["car"]:
            c = w["cars"][other["car"]]
            if abs(c["speed"]) > 1:
                continue
            x, y, z = seat_eye(c, other["seat"])
        else:
            x, y, z = other["x"], other["y"] + other["height"], other["z"]
        point = x, y - 0.32, z
        along, miss = ray(p, point)
        if 0 < along < 4.5 and miss < 0.49 and miss + along * 0.07 < best and not through_wall(w, p, point):
            best, chosen = miss + along * 0.07, other
    return chosen


def right_vehicle(w, p, c):
    if c.get("carrier") or c.get("trailer"):
        return tell(p, "Önce dorse bağlantısını çöz")
    if hypot(c["speed"], c["side"], c["rise"]) >= 1 or (c.get("motion") and not c["motion"].get("asleep")):
        return tell(p, "Aracın durmasını bekle")
    if c.get("motion") or c["flip"]:
        c["y"] = ground(c["x"], c["z"], w["seed"])
    c.pop("motion", None)
    c.update(flip=0., pitch=0., roll=0., rise=0., side=0., speed=0., travel=[0.]*4)
    if c["model"] == "bike":
        c.update(wheelie=0., lift_rate=0., lift_input=0., bank=0.)
    tell(p, "Araç düzeltildi")


def action(w, p, act, value=0):
    if p.get("fall"):
        return
    if p.get("dead"):
        if act == "respawn":
            revive(w, p, value)
        return
    if act in ("trade", "gift"):
        return tell(p, devices.trade(w, p, value, gift_only=act == "gift"))
    if act == "dome":
        if not p["car"] or p["seat"] == ROOF:
            return tell(p, "Kabin lambası için içeride otur")
        c = w["cars"][p["car"]]
        if c["model"] == "bike":
            return tell(p, "Motosiklette kabin yok")
        c["dome"] = not c.get("dome", False)
        return tell(p, "Kabin lambası açık" if c["dome"] else "Kabin lambası kapalı")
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
    if act == "snap" and not p["car"]:
        p["snap"] = not p.get("snap")
        return tell(p, "Yüzeye hizalama açık" if p["snap"] else "Serbest taşıma")
    if act == "power" and p["car"]:
        key = devices.drive_switch(w, p)
        if key:
            return tell(p, devices.use(w, p, key))
        return tell(p, "Araca kaynaklı şalter yok")
    if act == "use" and not p["car"] and not p["hold"]:
        key = devices.target(w, p)
        if key and w["items"][key]["slot"] == "switch":
            return tell(p, devices.use(w, p, key))
    if act == "weld" and not p["car"] and not p.get("pour"):
        if p["hold"] and part(w["items"][p["hold"]]["slot"]) == "seat":
            q = selection(w, p, w["items"][p["hold"]])
            if q and q[1] == ROOF and q[3] <= 1:
                return action(w, p, "use")
        if p["hold"] and p.get("snap") and not w["items"][p["hold"]].get("snapped"):
            return tell(p, "Yüzeye bak veya V ile serbest taşımaya geç")
        device = devices.target(w, p) if not p["hold"] else None
        target = ("item", device, w["items"][device]["slot"]) if device else aim(w, p)
        return tell(p, carry.weld(w, p, None if p["hold"] else target))
    if act == "shoot":
        return survival.shoot(w, p)
    if act == "dose" and not p.get("pour") and w["items"].get(p["hold"], {}).get("slot") in FLUIDS:
        p["dose"] = clamp(round(p.get("dose", 0) + value, 1), 0, max(CAN_CAPS.values()))
        return
    if act == "secure" or (act == "ramp" and not p["car"]):
        return tell(p, haul.cargo_action(w, p, act == "secure"))
    if p.get("pour") and act in ("fill", "use", "take", "drop"):
        p.pop("pour")
        if act in ("fill", "use"):
            return tell(p, f"Aktarım durdu • {p['poured']:.2f} L")
    if act == "release":
        p.update(drag="", drag_car=None)
        return
    if act == "drag" and p.get("drag_car"):
        car_id, slot = p["drag_car"]
        c = w["cars"].get(car_id)
        aboard = car_id in (p["car"], p.get("cabin"))
        if c and carry.lid_loaded(w, car_id, slot):
            p["drag_car"] = None
            return tell(p, "Önce kapağın üzerini boşalt")
        if c and slot in c["parts"] and (aboard or (dist(p, c) < 5 and abs(c["speed"]) < 1)):
            c["open"].pop("goal:" + slot, None)
            c["hinges"][slot] = clamp(c["hinges"].get(slot, 0) * 0.43 + value * 27, -4, 4)
        else:
            p["drag_car"] = None
        return
    aboard = p["car"] or p.get("cabin")
    if aboard and act == "take" and not p["hold"]:
        c = w["cars"][aboard]
        slot = cabin_target(c, p)
        if slot == "park":
            return action(w, p, "park")
        if slot:
            if carry.lid_loaded(w, aboard, slot):
                return tell(p, "Önce kapağın üzerini boşalt")
            p.update(drag="", drag_car=(aboard, slot))
            if part(slot) == "door":
                c["open"]["goal:" + slot] = float(c["open"].get(slot, 0) < 0.5)
            else:
                c["open"].pop("goal:" + slot, None)
            return
    if p["car"]:
        c = w["cars"][p["car"]]
        if act in ("enter", "ignition") and c.get("motion"):
            if not c["motion"].get("asleep"):
                return tell(p, "Aracın durmasını bekle")
            if act == "ignition":
                return tell(p, "Önce aracı düzelt")
        if act == "drop" and p["hold"]:
            if abs(c["speed"]) > 1:
                return tell(p, "Silahı bırakmak için dur")
            spot = landing(w, c, p)
            if not spot:
                return tell(p, "Araç yanında boş yer yok")
            drop(w, p, beside=spot)
            return tell(p, "Silahı aracın yanına bıraktın")
        if act == "park":
            if p["seat"] not in ("seat_0", "seat_1"):
                return tell(p, "Park frenine ön koltuktan ulaşabilirsin")
            c["parked"] = not c.get("parked", False)
            p.update(brake_grip=0 if c["model"] == "bike" else 0.42, drag_car=None, drag="")
            return tell(p, "Park freni çekildi" if c["parked"] else "Park freni bırakıldı")
        if act == "enter":
            if abs(c["speed"]) > 1:
                return tell(p, "İnmek için dur")
            if p["seat"] == ROOF or c["model"] == "bike":
                spot = landing(w, c, p)
                if not spot:
                    return tell(p, "Çıkış kapalı")
                p.update(x=spot[0], y=spot[1], z=spot[2], car="", seat="", look=0, height=1.65)
                return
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
            if c.get("runaway"):
                return tell(p, "Motor kontakla durmuyor!")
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
        if act == "reset":
            right_vehicle(w, p, c)
        return
    i = nearest(w, p)
    if act == "jump" and abs(p["vy"]) < 0.001:
        p["vy"] = 4.6
    if act == "reset" and i:
        return right_vehicle(w, p, w["cars"][i])
    if act == "drop":
        obj = w["items"].get(p["hold"])
        if obj and value <= 0:
            result = carry.place_load(w, p)
            if result:
                return tell(p, result)
        drop(w, p, throw=value > 0, swing=True)
        if obj and obj.get("cargo"):
            tell(p, "Yük dorseye sabitlendi")
        return
    if act == "lift" and p["hold"]:
        p["lift"] = clamp(p.get("lift", 0) + value, -1.1, 1.8)
    if act == "tilt":
        p["tilt"] = (p.get("tilt", 0) + value + pi) % (2 * pi) - pi
    if act == "roll" and p["hold"]:
        obj = w["items"][p["hold"]]
        obj["roll"] = (obj.get("roll", 0) + value + pi) % (2 * pi) - pi
    if act == "reach":
        p["reach"] = clamp(p["reach"] + value, 0.45, 4.2)
    if act == "rotate":
        p["twist"] += value
    if act not in ("use", "take", "remove", "fill", "enter", "drag"):
        return
    if act == "enter":
        target = aim(w, p)
        if target and target[0] == "car" and part(target[2]) == "seat":
            return enter(w, p, target[1], target[2])
        if i:
            return enter(w, p, i)
        return tell(p, "Araca yaklaş")
    if p["hold"]:
        o = w["items"][p["hold"]]
        s = o["slot"]
        if s == "switch" and act == "use":
            return tell(p, devices.fit_switch(w, p))
        if s in survival.GUNS and act == "take":
            return survival.shoot(w, p)
        if s in survival.GUNS and act == "use":
            other = recipient(w, p)
            if not other:
                return tell(p, "Eli boş bir arkadaşına nişan al")
            other.update(hold=p["hold"], snap=False, drag="", drag_car=None, brake_grip=0, twist=0, tilt=0)
            p.update(hold="", snap=False)
            tell(other, f"{p['name']} sana {label(o).lower()} verdi")
            return tell(p, f"Silahı {other['name']} aldı")
        if act == "use" and (s in customs.SPRAYS or s in customs.STICKERS):
            return tell(p, customs.apply(w, p, o, sand_target(w, p, aim(w, p))))
        if s in ("food", "medkit", "nitro") and act == "use":
            return tell(p, survival.consume(w, p, o))
        if s == "sandpaper" and act in ("take", "use"):
            return sand(w, p, o)
        if act == "take":
            return action(w, p, "drop")
        if act not in ("use", "fill"):
            return
        if s in FLUIDS:
            p.update(poured=0.0, timer=0)
        if s in FLUIDS and (other := aimed_can(w, p)):
            source, dest = (o, w["items"][other]) if o["amount"] else (w["items"][other], o)
            reason = can_error(source, dest)
            if reason:
                return tell(p, reason)
            mode = "send" if source is o else "take"
            p["pour"] = (other, source["slot"], p["hold"], mode)
            return
        q = selection(w, p, o)
        if not q or q[3] > 1:
            target = aim(w, p)
            if act == "use" and target and target[:2] == ("leaf", "drawer"):
                key = target[1]
                w["targets"][key] = float(w["doors"][key] < 0.5)
                return
            return tell(p, "İşaretli yuvanın ortasına bak" if q else "Uygun boş yuvaya yaklaş")
        i, slot, _, _, _, reason = q
        if reason:
            return tell(p, reason)
        c = w["cars"][i]
        if s in FLUIDS:
            s = slot
            if s == "coolant" and "radiator" not in c["parts"]:
                return tell(p, "Önce radyatörü tak")
            if s == "oil" and "motor" not in c["parts"]:
                return tell(p, "Önce motoru tak")
            if not o["amount"]:
                if c[s] <= 0:
                    return tell(p, "Araçta sıvı kalmadı")
                o.update(slot=s, diesel=s == "fuel" and c.get("diesel", False))
                p["pour"] = (i, s, p["hold"], "drain")
                return
            amount = min(o["amount"], CAPS[s] - c[s])
            if amount <= 0.001:
                return tell(p, "Depo dolu")
            p["pour"] = (i, s, p["hold"], "fill")
            return
        else:
            c["rust"][slot] = o.get("rust", 1.0)
            if o.get("sticker") in customs.PHOTOS:
                c.setdefault("stickers", {})[slot] = o["sticker"]
            c["parts"].append(slot)
            if slot == ROOF:
                del w["items"][p["hold"]]
                p.update(snap=False, hold="")
                return tell(p, "Çatı koltuğu hazır • Silahla binebilirsin")
            if slot == "motor":
                diesel = o.get("diesel", False)
                if diesel != c.get("diesel", False) and c["fuel"] > 0:
                    old = item(w, "fuel", c["model"], (p["x"], p["y"], p["z"]))
                    w["items"][old].update(amount=c["fuel"], diesel=c.get("diesel", False))
                    c["fuel"] = 0
                c["diesel"] = diesel
                c["engine_model"] = o["model"]
                c["health"] = o.get("health", 100.0)
                c["cylinders"] = o.get("cylinders", FACTORY[o["model"]])
            tell(p, NAMES[part(slot)] + " takıldı")
        del w["items"][p["hold"]]
        p["hold"] = ""
        return
    if act == "drag" and p.get("drag"):
        k = p["drag"]
        if k in LEAVES and hypot(p["x"] - LEAVES[k][0], p["z"] - LEAVES[k][1]) < 7:
            w["targets"].pop(k, None)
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
            if part(s) == "wheel" and not o.get("stowed"):
                o["y"] += carry.support_distance(o, 0, 0, 1, 0)
            for field in ("cargo", "load", "stowed", "vx", "vy", "vz", "swing", "swing_angle", "tumble", "spin"):
                o.pop(field, None)
            p.update(hold=key, twist=0.0, tilt=o.get("tilt", 0), lift=0)
        return
    if kind == "leaf":
        if act in ("remove", "fill"):
            return
        if act == "take":
            p["drag"] = key
        elif key != "drawer":
            return tell(p, "Kapı için sol tıkla veya sürükle")
        t = w["doors"][key]
        w["targets"][key] = float(t < 0.5)
        return
    c = w["cars"][key]
    if c.get("carrier"):
        return tell(p, "Önce aracı indir")
    if abs(c["speed"]) > 1:
        return tell(p, "Araç hareket ediyor")
    if carry.lid_loaded(w, key, s):
        return tell(p, "Önce kapağın üzerini boşalt")
    if act == "remove":
        if s in occupied(w, key):
            return tell(p, "Koltuk dolu")
        if c["running"]:
            return tell(p, "Önce kontağı kapat")
        c["parts"].remove(s)
        c["open"].pop(s, None)
        c["open"].pop("goal:" + s, None)
        p["hold"] = item(w, "seat_0" if s == ROOF else s, c["model"], held_position(p))
        c["hinges"].pop(s, None)
        p.update(twist=0.0, tilt=0.0, lift=0)
        obj = w["items"][p["hold"]]
        obj["rust"] = c["rust"].pop(s, 1.0)
        customs.transfer(c, s, obj)
        if s == "motor":
            obj.update(diesel=c.get("diesel", False), health=c["health"], cylinders=c["cylinders"], model=c.get("engine_model", c["model"]))
        return
    if part(s) in ("door", "trunk", "hood"):
        if act == "take":
            p["drag_car"] = (key, s)
            if part(s) != "door":
                c["open"].pop("goal:" + s, None)
                return
        elif part(s) == "door":
            return tell(p, "Kapı için sol tıkla veya sürükle")
        t = c["open"].get(s, 0.0)
        c["open"]["goal:" + s] = float(t < 0.5)
    elif act == "use":
        enter(w, p, key, s)


def approach(a, b, d):
    return a + clamp(b - a, -d, d)


def update_grip(w, p, dt):
    target = None
    if p["car"] and p["hold"]:
        c = w["cars"][p["car"]]
        o = w["items"][p["hold"]]
        carry.hold_gun(w, p, o)
        sx, sy, sz = seat_base(c["model"], p["seat"])
        x, z = rotate(o["x"] - c["x"], o["z"] - c["z"], -c["a"])
        y, z = rotate(o["y"] - c["y"], z, -c["pitch"])
        x, y = rotate(x, y, -c["roll"])
        u, v = rotate(x - sx, z - sz, c["a"] - p["a"])
        target = u, y - sy + 0.43, v
    elif p.get("brake_grip", 0) > 0 and p["car"]:
        c = w["cars"][p["car"]]
        sx, sy, sz = seat_base(c["model"], p["seat"])
        x, y, z = brake_lever(c)[2]
        target = x - sx, y - sy + 0.43, z - sz
        p["hand_side"] = 1 if sx < 0 else -1
        p["brake_grip"] = max(0, p["brake_grip"] - dt)
    elif p.get("wrench") and not p["car"]:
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
                from .actors import reach

                sx, sy, sz = seat_base(c["model"], p["seat"])
                target = (x - sx, y - sy + 0.43, z - sz)
                side = -1 if target[0] < 0 else 1
                target = reach((side*.198, 1.014, -.036), target, .72)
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


def can_error(source, dest):
    if not source["amount"]:
        return "Bidon boş"
    if dest["amount"] and (source["slot"] != dest["slot"] or
                           source.get("diesel", False) != dest.get("diesel", False)):
        return "Farklı sıvılar karıştırılamaz"
    if dest["amount"] >= CAN_CAPS[source["slot"]]:
        return "Bidon dolu"
    return ""


def pour(w, p, dt, fine=False):
    key, slot, ident, mode = p["pour"]
    o = w["items"].get(ident)
    if not o or p["hold"] != ident:
        p.pop("pour")
        return tell(p, "Aktarım kesildi")
    rate = 0.2 if fine else {"fuel": 3.2, "oil": 0.95, "coolant": 1.35}[slot]
    limit = p.get("dose", 0)
    remaining = limit - p["poured"] if limit else float("inf")
    if mode in ("send", "take"):
        other = w["items"].get(key)
        if not other or aimed_can(w, p) != key:
            p.pop("pour")
            return tell(p, "Aktarım kesildi • Bidona bak")
        source, dest = (o, other) if mode == "send" else (other, o)
        reason = can_error(source, dest)
        if reason or source["slot"] != slot:
            p.pop("pour")
            return tell(p, reason or "Sıvı değişti")
        dest.update(slot=slot, diesel=source.get("diesel", False))
        src = dst = "amount"
        capacity = CAN_CAPS[slot]
    else:
        c = w["cars"].get(key)
        q = selection(w, p, o) if c else None
        if (
            not q
            or q[:2] != (key, slot)
            or q[3] > 1.45
            or q[5]
            or (slot == "oil" and "motor" not in c["parts"])
            or (slot == "coolant" and "radiator" not in c["parts"])
        ):
            p.pop("pour")
            return tell(p, "Dolum kesildi • Depo ağzına bak ve kontağı kapat")
        if mode == "drain":
            o["diesel"] = slot == "fuel" and c.get("diesel", False)
            source, src, dest, dst, capacity = c, slot, o, "amount", CAN_CAPS[slot]
        else:
            source, src, dest, dst, capacity = o, "amount", c, slot, CAPS[slot]
    amount = max(0, min(source[src], capacity - dest[dst], remaining, rate * dt))
    source[src] -= amount
    dest[dst] += amount
    p["poured"] += amount
    if source[src] < 1e-9:
        source[src] = 0
    if not source[src] or capacity - dest[dst] < 1e-9 or remaining - amount < 1e-9:
        p.pop("pour")
        if mode == "fill" and slot == "oil" and c.get("diesel") and c["oil"] >= CAPS["oil"] - 1e-6:
            tell(p, "Fazla yağ! Motor çalışınca ambele başlayacak")
        else:
            tell(p, f"{p['poured']:.2f} L aktarıldı • Hedefte {dest[dst]:.2f} L")


def die(w, p):
    if p["car"]:
        p["last_car"] = p["car"]
        if w["cars"][p["car"]].get("motion"):
            p["crash_until"] = w["tick"] + 180
        if p["seat"] == "seat_0":
            w["cars"][p["car"]]["running"] = False
    p.pop("pour", None)
    drop(w, p)
    p.update(
        wrench=False, source="", dead=True, car="", seat="", cabin="", drag="", drag_car=None, vy=0, timer=0
    )
    p.pop("target", None)


def landing(w, point, ignore=None, *, nearby=False):
    x, z = (point["x"], point["z"]) if point else (0, 10.5)
    radii = (1.6, 2.4, 4, 6, 9, 12) if point else (0, 1, 2, 4)
    if nearby:
        radii = (.24, .48, .8, 1.2, *radii)
    for radius in radii:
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
    if p.get("fall") or target.get("fall"):
        raise ValueError("Önce oyuncunun ayağa kalkmasını bekle")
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
    p.pop("crash_until", None)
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
    disasters.advance(w, dt)
    drivers = {}
    handbrakes = set()
    for pid, p in w["people"].items():
        keys = inputs.get(pid, ())
        p["timer"] = max(0, p["timer"] - dt)
        if p.get("dead"):
            continue
        if p.get("fall"):
            falls.advance(w, p, dt)
            continue
        survival.needs(w, p, keys, dt)
        if p.get("pour"):
            if "flow" in keys:
                pour(w, p, dt, "run" in keys)
            else:
                p.pop("pour")
                tell(p, f"Aktarım durdu • {p['poured']:.2f} L")
        if "polish" in keys and p["hold"] and not p["car"] and w["tick"] >= p.get("next_rub", 0):
            paper = w["items"][p["hold"]]
            if paper["slot"] == "sandpaper":
                sand(w, p, paper)
        mounting = p["car"] and w["cars"][p["car"]]["model"] == "bike"
        p["sit"] = approach(p.get("sit", 0), float(bool(p["car"])), dt * (1.75 if mounting else 4))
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
            t = w.get("tornado")
            if u or v or t:
                speed = dt * (1.75 if low else 6.6 if "run" in keys else 3.85) / max(1, hypot(u, v))
                dx, dz = rotate(u * speed, v * speed, p["a"])
                if t and not p.get("cabin") and not weather.sheltered(p["x"], p["z"]):
                    ux, uz, force = disasters.field(t, p)
                    wind = force * dt * (1.15 if low else 3.35)
                    dx, dz = dx + ux * wind, dz + uz * wind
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
            for n in nearby(p["z"], w.get("route", 1)):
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
        if c.get("parked") or i in handbrakes or c.get("lever"):
            c["lever"] = approach(c.get("lever", 0), float(c.get("parked") or i in handbrakes), dt * 4)
        if i in handbrakes or c.get("parked"):
            if i in handbrakes:
                drivers.setdefault(i, set()).add("hand")
            c["handbrake"] = True
        elif c.get("handbrake"):
            c["handbrake"] = False
            c["brake"] = False
        if c.get("shake"):
            c["shake"] = max(0, c["shake"] - dt)
        if (
            not c["running"]
            and not c.get("runaway")
            and not c.get("thrust")
            and not c.get("gust")
            and not c["side"]
            and not c["hinges"]
            and not c["open"]
            and not c["speed"]
            and c["temp"] == 25
            and i not in drivers
            and not c["flip"]
            and not c.get("motion")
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
            if not rider.get("fall"):
                rider["x"], _, rider["z"] = world(c, u, 0, v)
    survival.enemies(w, dt)
    survival.collect_cash(w)
    carry.welded(w)
    for p in w["people"].values():
        if p.get("fall"):
            continue
        if p["car"]:
            c = w["cars"][p["car"]]
            p.update(x=c["x"], y=c["y"], z=c["z"])
        if not p.get("dead") and (p.pop("fatal", False) or p.get("hp", 100) <= 0):
            die(w, p)
        if not p.get("dead"):
            update_grip(w, p, dt)
    carry.loose(w, dt)
