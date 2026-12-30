"""Market stock and host-side switch circuits. Purchases never trust client prices."""

from math import cos, sin

from . import customs, ragdoll, survival
from .interaction import ray, through_wall
from .layout import (
    GARAGE_VENDOR, MARKETS, NAMES, PROFILE, body_point, cabin, carbox, dist, ground, hit, nearby, obstacles, stop,
)
from .mesh import BLACK, GOLD, IRON, IVORY, SILVER

PRICES = {"switch": 40, "spot": 60, "jet": 290, "rocket": 120, "pistol": 100, "smg": 220, "rifle": 250}
PRICES.update({name: 60 for name in customs.PHOTOS})
PRICES.update(race=45, bolt=45, cleaner=15)
START = 0
DEVICES = {"jet", "spot", "rocket", *survival.GUNS}


def counter(w, p):
    if p["car"] or p.get("dead"):
        return False
    x, z = GARAGE_VENDOR
    if abs(p["x"] - x) < 2.25 and 1.13 < p["z"] - z < 3.5:
        return True
    for n in nearby(p["z"], w.get("route", 1)):
        x, _, z, k = stop(n, w["seed"])
        if k in MARKETS and abs(p["x"] - x) < 2.25 and 7.35 < p["z"] - z < 9.6:
            return True
    return False


def resale(o):
    if o.get("gift"):
        return 0
    return PRICES.get(o["slot"], 60) // 2


def price(w, slot):
    if slot in customs.STICKERS and slot != "cleaner" and not w.get("sticker_claimed"):
        return 0
    return PRICES[slot]


def trade(w, p, index, gift_only=False):
    from .sim import held_position, item

    if not counter(w, p) or p.get("wrench") or p.get("pour"):
        return "Tezgâha yaklaş ve anahtarı kaldır"
    p.setdefault("cash", START)
    if not gift_only and index == -1 and p["hold"]:
        if w["items"][p["hold"]].get("gift"):
            return "Ücretsiz çıkartma satılamaz"
        o = w["items"].pop(p["hold"])
        p["hold"] = ""
        p["cash"] += resale(o)
        return f"Satıldı • +{resale(o)} TL"
    if type(index) is not int or not 0 <= index < len(PRICES):
        return "Geçersiz ürün"
    if p["hold"]:
        return "Önce elini boşalt"
    slot = tuple(PRICES)[index]
    cost = price(w, slot)
    # A second client may still see a free price until the next snapshot.
    if gift_only and cost:
        return "Ücretsiz seçim kullanıldı • Parandan kesilmedi"
    if p["cash"] < cost:
        return "Yetersiz bakiye"
    p["hold"] = item(w, slot, "sedan", held_position(p))
    p.update(twist=0.0, tilt=0.0)
    if cost == 0:
        w["sticker_claimed"] = True
        w["items"][p["hold"]]["gift"] = True
        return NAMES[slot] + " • Dünyanın ilk çıkartması ücretsiz"
    p["cash"] -= cost
    return NAMES[slot] + " alındı"


def panel_mount(c):
    if c["model"] == "bike":
        return 0.135, 1.017, -0.436
    start, _, _ = cabin(c["model"])
    return 0.015, PROFILE[c["model"]][2] - 0.071, start + 0.405


def panel_target(w, p):
    """Use the whole cabin as the target, even from outside a closed door."""
    best, score = None, 2.0
    for key, c in w["cars"].items():
        if dist(c, p) > 5.4 or c.get("carrier") or c["flip"]:
            continue
        pos = body_point(c, *panel_mount(c))
        along, miss = ray(p, pos)
        if not 0 < along < 4.7 or miss > 1.32 or miss + 0.13 * along >= score:
            continue
        if through_wall(w, p, pos):
            continue
        best, score = (key, pos), miss + 0.13 * along
    return best


def controls(w, car):
    return [key for key, o in w["items"].items()
            if o["slot"] == "switch" and tuple(o.get("weld", ())[:2]) == ("cars", car)]


def drive_switch(w, p):
    choices = controls(w, p["car"])
    if not choices:
        return None
    wired = {obj["control"] for obj in w["items"].values() if obj.get("control") and obj.get("weld")}
    return min(choices, key=lambda i: (i not in wired, not w["items"][i].get("panel"), dist(w["items"][i], p)))


def panel_error(w, target):
    if not target:
        return "Ön panele veya sürücü kapısına bak"
    key, _ = target
    c = w["cars"][key]
    if abs(c["speed"]) > 0.5:
        return "Önce aracı durdur"
    if any(w["items"][k].get("panel") for k in controls(w, key)):
        return "Ön panel dolu • Z ile mevcut şalteri sök"
    return ""


def fit_switch(w, p):
    from .carry import welded

    target = panel_target(w, p)
    if reason := panel_error(w, target):
        return reason
    key, _ = target
    c = w["cars"][key]
    obj = w["items"][p["hold"]]
    for field in ("snapped", "swing", "swing_angle", "vx", "vy", "vz", "spin", "roll"):
        obj.pop(field, None)
    obj.update(panel=True, on=False, weld=("cars", key, *panel_mount(c), 0, 0))
    w["moving"].pop(p["hold"], None)
    p.update(hold="", snap=False, drag="", drag_car=None)
    welded(w)
    return "Şalter takıldı • Anahtarla bağlantı kur"


def target(w, p):
    best = None
    score = 10
    for key, o in w["items"].items():
        if not o.get("weld") or (o["slot"] != "switch" and o["slot"] not in DEVICES) or dist(o, p) > 5:
            continue
        d, miss = ray(p, (o["x"], o["y"], o["z"]))
        if (
            0 < d < 4.8
            and miss < (0.38 if o.get("panel") else 0.18) + d * 0.032
            and miss + d * 0.022 < score
            and not through_wall(w, p, (o["x"], o["y"], o["z"]))
        ):
            best = key
            score = miss + d * 0.022
    return best


def linked(w, key):
    return [o for o in w["items"].values() if o.get("weld") and o.get("control") == key]


def disconnect(w, key):
    o = w["items"][key]
    if o["slot"] == "switch":
        for other in linked(w, key):
            other.pop("control", None)
            other["active"] = False
        o["on"] = False
        o.pop("panel", None)
        for p in w["people"].values():
            if p.get("source") == key:
                p["source"] = ""
    o.pop("control", None)
    o["active"] = False


def use(w, p, key):
    if not key:
        return "Önce Z ile sabitlenmiş bir şaltere bak"
    o = w["items"][key]
    if o["slot"] == "switch":
        if p.get("wrench"):
            p["source"] = key
            return "Şalter seçildi • Cihaza bakıp E ile bağla veya sök"
        if not linked(w, key):
            return "Bağlantı yok • X ile anahtarı al"
        o["on"] = not o.get("on")
        return "Şalter açık" if o["on"] else "Şalter kapalı"
    src = p.get("source")
    switch = w["items"].get(src)
    if not switch or not switch.get("weld") or switch["slot"] != "switch":
        return "Önce bir şalter seç"
    if o.get("control") == src:
        disconnect(w, key)
        return "Bağlantı söküldü"
    if dist(o, switch) > 30:
        return "Şalter 30 metreden uzakta"
    if switch.get("on"):
        return "Bağlamadan önce şalteri kapat"
    o["control"] = src
    return NAMES[o["slot"]] + " bağlandı"


def fly(w, o):
    a, l = o["a"], o.get("tilt", 0)
    o["x"] += sin(a) * cos(l) * 0.64
    o["z"] -= cos(a) * cos(l) * 0.64
    o["y"] += sin(l) * 0.64
    x, z = o["x"], o["z"]
    y = o["y"] - ground(x, z, w["seed"])
    impact = y <= 0.12 or w["tick"] - o["launch"] >= 150
    if not impact and y < 3.6:
        impact = any(hit(x, z, b, 0.09) for b in obstacles(w, z)) or any(
            i != o.get("parent") and hit(x, z, carbox(c), 0.1) and o["y"] < c["y"] + 1.8
            for i, c in w["cars"].items()
        )
    if impact or any(dist(o, q) < 0.75 and abs(o["y"] - q["y"] - 0.9) < 0.95 for q in w["zombies"].values()):
        o["blast"] = w["tick"]
        for k, q in list(w["zombies"].items()):
            if dist(o, q) < 3.8 and abs(o["y"] - q["y"]) < 4:
                ragdoll.fall(w, k, a, 5)


def power(w):
    for c in w["cars"].values():
        c.pop("thrust", None)
    expired = []
    for key, o in w["items"].items():
        if "blast" in o:
            if w["tick"] - o["blast"] >= 14:
                expired.append(key)
            continue
        if "launch" in o:
            fly(w, o)
            continue
        if "control" not in o:
            continue
        switch = w["items"].get(o["control"], {})
        joint = o.get("weld")
        o["active"] = bool(joint and switch.get("weld") and switch.get("on"))
        if not o["active"]:
            continue
        parent = joint[1] if joint[0] == "cars" else ""
        if joint[0] == "trailers":
            parent = w["trailers"][joint[1]]["tow"]
        car = w["cars"].get(parent)
        slot = o["slot"]
        if slot == "jet":
            if car and not car.get("carrier"):
                car["thrust"] = car.get("thrust", 0) + 14500 * cos(o["a"] - car["a"]) * cos(o.get("tilt", 0))
        elif slot == "rocket":
            o.pop("weld")
            o.pop("control")
            o.update(launch=w["tick"], parent=parent)
        elif slot in survival.GUNS and o["ammo"] and w["tick"] >= o.get("next_fire", 0):
            shooter = dict(o, hold=key, look=o.get("tilt", 0), height=0)
            survival.shoot(w, shooter, car)
            o.update(shot=shooter["shot"], next_fire=shooter["next_fire"])
    for key in expired:
        del w["items"][key]


def equipment(g, k, active=False):
    b, r = g.box, g.rod
    if k == "wrench":
        g.chamfer(0, 0.01, 0, 0.045, 0.36, 0.024, 0.008, SILVER, 247)
        b(0, -0.035, 0, 0.048, 0.18, 0.029, 0xAD4224)
        g.chamfer(0, 0.18, 0, 0.127, 0.064, 0.041, 0.01, IRON, 247)
        for sign in (-1, 1):
            b(0.052 * sign, 0.222, 0, 0.024, 0.079, 0.042, SILVER, 247)
        r((-0.032, 0.175, 0.021), (0.032, 0.175, 0.021), 0.014, SILVER, 10, 247)
    elif k == "switch":
        g.chamfer(0, 0, 0, 0.205, 0.285, 0.105, 0.018, GOLD)
        b(0, 0, 0.055, 0.14, 0.19, 0.02, BLACK)
        b(0, 0.115, 0.056, 0.091, 0.023, 0.016, 0x50FF75 if active else 0xC33123, 252)
        r((0, 0, 0.06), (0, 0.08 if active else -0.08, 0.14), 0.021, SILVER, 10, 247)
        b(0, 0.08 if active else -0.08, 0.14, 0.116, 0.039, 0.041, 0xBF3022)
    elif k == "spot":
        r((0, 0, 0.14), (0, 0, -0.13), 0.105, IRON, 16, 247, 0.168)
        r((0, 0, -0.13), (0, 0, -0.14), 0.145, IVORY if active else SILVER, 16, 252 if active else 247)
    elif k == "jet":
        r((0, 0, -0.48), (0, 0, 0.31), 0.245, IRON, 20, 247, 0.212)
        r((0, 0, 0.31), (0, 0, 0.52), 0.214, BLACK, 20, 247, 0.157)
        for z in (-0.49, -0.41, 0.21, 0.29):
            r((0, 0, z), (0, 0, z + 0.032), 0.253 if z < 0 else 0.226, GOLD if z == 0.21 else SILVER, 20, 247)
        r((0, 0, -0.491), (0, 0, -0.497), 0.213, BLACK, 20)
        for j in range(12):
            a = j * 0.5236
            r((0, 0, -0.5), (0.2 * cos(a), 0.2 * sin(a), -0.502), 0.014, SILVER, 6, 247)
        r((0, 0, -0.5), (0, 0, -0.59), 0.067, IRON, 16, 247, 0.015)
    else:
        r((0, 0, -0.34), (0, 0, 0.46), 0.098, IVORY, 16)
        r((0, 0, -0.34), (0, 0, -0.58), 0.1, 0xCF3524, 16, 255, 0.005)
        r((0, 0, 0.41), (0, 0, 0.55), 0.11, IRON, 14, 247, 0.06)
        for s in (-1, 1):
            b(s * 0.126, 0, 0.33, 0.12, 0.025, 0.24, 0xCF3524)
            b(0, s * 0.126, 0.33, 0.025, 0.12, 0.24, 0xCF3524)
