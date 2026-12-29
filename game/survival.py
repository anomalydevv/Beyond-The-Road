"""Settlement loot, close combat and player needs. Only the host advances world state."""

from math import atan2, sin

from . import ragdoll
from .interaction import ray, through_wall
from .layout import NAMES, carbox, clamp, dist, ground, hit, obstacles, rotate
from .mesh import BLACK, IRON, IVORY, SILVER

# damage, cooldown (ticks), starting ammo, range
GUNS = {"pistol": (40, 15, 24, 42), "rifle": (95, 39, 12, 95), "smg": (22, 5, 72, 52)}


def supplies(rng, kind, n):
    pools = [
        ("fuel", "fuel", "food", "battery"),
        ("oil", "wheel_0", "battery", "coolant", "motor"),
        ("lamp_0", "seat_0", "battery", "wheel_0"),
        ("food", "medkit", "lamp_1"),
        ("radiator", "oil", "seat_0", "wheel_0"),
        ("food", "medkit", "fuel"),
        ("food", "sandpaper", "wheel_0"),
        ("battery", "lamp_1", "medkit", "food"),
        ("medkit", "medkit", "food"),
    ]
    pool = pools[kind]
    result = rng.sample(pool, rng.randint(1, len(pool)))
    if kind == 0 and "fuel" not in result:
        result.append("fuel")
    if kind == 8 and "medkit" not in result:
        result.append("medkit")
    if rng.random() < 0.11:
        result.append("nitro")
    if n == 1 or rng.random() < 0.52:
        result.append("pistol" if n == 1 else rng.choice(tuple(GUNS)))
    return result


def spawn(w, n, x, z, rng):
    for j in range(rng.randint(1, 2 if n < 4 else 4)):
        u, v = x - 4 + j * 2.35, z + 5.2
        w["zombies"][f"{n}.{j}"] = {
            "x": u,
            "y": ground(u, v, w["seed"]),
            "z": v,
            "health": 85,
            "a": 0.0,
            "look": 0.0,
            "height": 1.65,
            "car": "",
            "hold": "",
            "stride": 0,
            "gait": 0,
            "enemy": True,
            "attack": 0,
            "hand_side": 1,
            "grip": 1,
            "target": (0.39, 0.97, -0.35),
        }


def consume(w, p, o):
    slot = o["slot"]
    if slot == "nitro":
        key = min(
            (i for i, c in w["cars"].items() if dist(p, c) < 4.6 and not c.get("carrier")),
            key=lambda i: dist(p, w["cars"][i]),
            default=None,
        )
        if not key:
            return "Nitro takmak için araca yaklaş"
        c = w["cars"][key]
        if c.get("nitro", 0) > 0:
            return "Takılı tüpü önce kullan"
        c["nitro"] = 6.0
        message = "Nitro takıldı • Gaz verirken N"
    else:
        stat = "hp" if slot == "medkit" else "food"
        if p.get(stat, 100) >= 100:
            return "Canın dolu" if stat == "hp" else "Toksun"
        p[stat] = min(100, p[stat] + (55 if stat == "hp" else 45))
        message = NAMES[slot] + " kullanıldı"
    del w["items"][p["hold"]]
    p["hold"] = ""
    return message


def shoot(w, p, mount=None):
    o = w["items"].get(p["hold"])
    if not o or o["slot"] not in GUNS or p.get("next_fire", 0) > w["tick"]:
        return
    damage, delay, _, reach = GUNS[o["slot"]]
    if not o.get("ammo", 0):
        p.update(msg="Mermi bitti • G ile bırak", timer=1.0)
        return
    o["ammo"] -= 1
    p.update(next_fire=w["tick"] + delay, shot=w["tick"])
    best = None
    for key, zombie in w["zombies"].items():
        if dist(zombie, p) > reach + 1:
            continue
        for h in (0.54, 0.94, 1.39):
            point = (zombie["x"], zombie["y"] + h, zombie["z"])
            along, miss = ray(p, point)
            if 0 < along < reach and miss < 0.38 and not through_wall(w, p, point):
                if any(
                    hit(
                        p["x"] + (point[0] - p["x"]) * k / steps,
                        p["z"] + (point[2] - p["z"]) * k / steps,
                        carbox(c),
                        0,
                    )
                    for c in w["cars"].values()
                    if c is not mount and dist(c, p) < along + 4
                    for steps in (max(1, int(along * 3)),)
                    for k in range(1, steps)
                ):
                    continue
                best = key
                reach = along
    if best:
        enemy = w["zombies"][best]
        enemy["health"] -= damage
        p["hit_tick"] = w["tick"]
        if enemy["health"] <= 0:
            ragdoll.fall(w, best, p["a"], 1.5 + damage * 0.012)


def needs(w, p, keys, dt):
    p["food"] = max(0, p.get("food", 100) - dt * (0.17 if "run" in keys and not p["car"] else 0.075))
    p.setdefault("hp", 100)
    if not p["food"]:
        p["hp"] = max(0, p["hp"] - dt * 1.5)
    if "fire" in keys and w["items"].get(p["hold"], {}).get("slot") == "smg":
        shoot(w, p)


def enemies(w, dt):
    ragdoll.advance(w)
    people = [q for q in w["people"].values() if not q.get("dead") and not q["car"]]
    for key, z in list(w.get("zombies", {}).items()):
        if not any(dist(q, z) < 80 for q in w["people"].values()):
            continue
        car = next(
            (
                c
                for c in w["cars"].values()
                if abs(c["speed"]) > 5 and dist(c, z) < 5 and hit(z["x"], z["z"], carbox(c), 0.18)
            ),
            None,
        )
        if car:
            angle = car["a"] + atan2(car["side"], car["speed"])
            ragdoll.fall(w, key, angle, min(8, 2.4 + abs(car["speed"]) * 0.22))
            continue
        p = min(people, key=lambda q: dist(q, z), default=None)
        z["gait"] = 0
        if not p or dist(p, z) > 27:
            continue
        d = dist(p, z)
        a = z["a"] = atan2(p["x"] - z["x"], z["z"] - p["z"])
        z["attack"] = max(0, z["attack"] - dt)
        if d > 1.23:
            dx, dz = rotate(0, -dt * 1.78, a)
            blocks = [carbox(c) for c in w["cars"].values() if dist(c, z) < 6] + list(obstacles(w, z["z"]))
            for u, v in ((dx, dz), (-dz, dx), (dz, -dx)):
                x, y = z["x"] + u, z["z"] + v
                if not any(hit(x, y, b, 0.23) for b in blocks):
                    z.update(x=x, z=y, y=ground(x, y, w["seed"]), gait=1, stride=(z["stride"] + dt * 12) % 12)
                    break
        elif not z["attack"]:
            z["attack"] = 1.45
        if 0.99 - dt < z["attack"] <= 0.99 and d < 1.58 and not through_wall(w, z, (p["x"], p["y"], p["z"])):
            p["hp"] = max(0, p.get("hp", 100) - 15)
            p.update(msg="Sopa darbesi  −15", timer=0.65)
        swing = clamp(1 - abs(z["attack"] - 1.0) * 3.8, 0, 1)
        z["target"] = (0.32, 1.09 + 0.3 * sin(swing * 3.14), -0.33 - 0.53 * swing)


def equipment(g, k):
    B, C, R = g.box, g.chamfer, g.rod
    if k == "food":
        R((0, -0.105, 0), (0, 0.105, 0), 0.086, 0xB24825, 16)
        for y in (-0.11, 0.1):
            R((0, y, 0), (0, y + 0.012, 0), 0.09, SILVER, 16, 247)
        R((0, -0.042, 0), (0, 0.043, 0), 0.089, 0xF1C45A, 16)
    elif k == "medkit":
        C(0, 0, 0, 0.34, 0.22, 0.154, 0.021, 0xB62C28)
        B(0, 0.137, 0, 0.125, 0.05, 0.048, IRON)
        for side in (-1, 1):
            B(0, 0, 0.079 * side, 0.145, 0.045, 0.008, IVORY)
            B(0, 0, 0.079 * side, 0.045, 0.146, 0.008, IVORY)
    elif k == "nitro":
        R((0, -0.22, 0), (0, 0.17, 0), 0.096, 0x2366A8, 16, 247)
        R((0, 0.17, 0), (0, 0.215, 0), 0.096, 0x2366A8, 16, 247, 0.036)
        R((0, 0.215, 0), (0, 0.275, 0), 0.029, IRON, 10)
        B(0, 0.27, 0, 0.11, 0.021, 0.039, 0xBC3421)
        g.lettering("N", 0, 0, 0.098, 0.016, IVORY, True)
    elif k == "club":
        R((0, -0.13, 0), (0, 0.67, 0), 0.032, 0x86502C, 11, 242, 0.071)
        for y in (-0.09, -0.045, 0, 0.045, 0.09):
            R((0, y, 0), (0, y + 0.02, 0), 0.047, BLACK, 9)
        R((0, 0.58, 0), (0, 0.636, 0), 0.073, IRON, 11, 247)
    else:
        from .weapons import build

        build(g, k)
