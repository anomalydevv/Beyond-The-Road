"""Settlement loot, close combat and player needs. Only the host advances world state."""

from math import atan2, hypot, sin

from . import ragdoll
from .interaction import ray, seat_eye, through_wall
from .layout import MODELS, NAMES, ROOF, cabin, carbox, clamp, dist, ground, hit, nearby, obstacles, rotate
from .mesh import BLACK, IRON, IVORY, SILVER

# damage, cooldown (ticks), starting ammo, range
GUNS = {"pistol": (40, 15, 24, 42), "rifle": (95, 39, 12, 95), "smg": (22, 5, 72, 52)}
HARD_ZONE = 850


def collect_cash(w):
    from .sim import tell

    drops = w.get("cash_drops")
    if not drops:
        return
    for p in w["people"].values():
        if p.get("dead"):
            continue
        car = w["cars"].get(p["car"])
        if car and p["seat"] != "seat_0":
            continue
        pos = car or p
        radius = 2.7 if car else 1.55
        nearby_cash = [
            key for key, drop in drops.items()
            if abs(pos["z"] - drop["z"]) < radius
            and dist(drop, pos) < radius and abs(pos["y"] - drop["y"]) < 2
            and not through_wall(w, pos, (drop["x"], drop["y"] + 0.25, drop["z"]))
        ]
        if nearby_cash:
            amount = sum(drops.pop(key)["value"] for key in nearby_cash)
            p["cash"] += amount
            tell(p, f"+{amount} TL   •   Bakiye {p['cash']} TL")


def supplies(rng, kind, n):
    residential = kind in (3, 6, 7, 9, 10, 11)
    if kind == 0:
        result = ["fuel", "diesel", "food"]
    elif kind == 5:
        result = ["food", "food", rng.choice(("medkit", "fuel", "diesel"))]
    elif kind == 8:
        result = ["medkit", "food"]
    elif residential:
        result = ["food"] if rng.random() < 0.84 else []
    else:
        result = [rng.choice(("oil", "coolant", "fuel", "diesel"))]

    if kind in (1, 2, 4):
        if rng.random() < 0.55:
            result.append(rng.choice(("battery", "wheel_0", "radiator", "lamp_0", "sandpaper")))
        if rng.random() < (0.38 if kind == 1 else 0.14):
            result.append("motor")
        elif rng.random() < 0.12:
            result.append("nitro")
    elif residential and rng.random() < 0.21:
        result.append("medkit")
    elif kind == 0 and rng.random() < 0.4:
        result.append(rng.choice(("oil", "coolant")))
    if n == 1:
        result.append("pistol")
    elif kind in (2, 4, 6, 7) and rng.random() < 0.17:
        result.append(rng.choices(("pistol", "smg", "rifle"), (6, 3, 1))[0])
    return result


def spawn(w, n, x, z, rng, champion=False):
    for j in range(1 if champion else rng.randint(1, 2 if n < 4 else 4)):
        u, v = x - 4 + j * 2.35, z + 5.2
        if champion:
            u, v = x + 2.3, z + 1
        key = f"{n}.guard" if champion else f"{n}.{j}"
        w["zombies"][key] = zombie(w, u, v, champion)


def zombie(w, u, v, champion):
    return {
        "champion": champion,
        "x": u,
        "y": ground(u, v, w["seed"]),
        "z": v,
        "health": 380 if champion else 85,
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


def camp(w, n, x, z):
    side = -1 if n % 2 else 1
    group = str(n)
    members = []
    points = [(2.7, 4), (-4, 4), (-3, -3), (4, -1), (5, 1.6), (-5, -1.8), (0, -4), (-2, 3)]
    count = min(8, 5 + n // 6 + (w["limit"] > 1))
    for j, (u, v) in enumerate(points[:count]):
        key = f"{group}.camp{j}"
        members.append(key)
        guard = zombie(w, x + u * side, z + v, j == 3)
        guard.update(group=group, runner=j in (1, 2), a=-side * 1.57, flank=(-1 if j % 2 else 1))
        w["zombies"][key] = guard
    w.setdefault("camps", {})[group] = dict(x=x, z=z, side=side, members=members, alert=0)


def watch_camps(w, players):
    from .sim import item, tell

    camps = w.get("camps")
    if not camps:
        return
    for n in {str(n) for p in players for n in nearby(p["z"], w.get("route", 1))} & camps.keys():
        group = camps[n]
        if not group["members"]:
            continue
        group["members"] = [i for i in group["members"] if i in w["zombies"]]
        if not group["members"]:
            x, z = group["x"] + 3.1 * group["side"], group["z"]
            for slot in ("medkit", "smg", "food"):
                item(w, slot, "sedan", (x, ground(x, z, w["seed"]), z))
                z += 0.8
            for p in players:
                if dist(p, group) < 95:
                    tell(p, "Kabile dağıldı • Ateşin yanında silah ve erzak var")
            continue
        for p in players:
            d = dist(p, group)
            if d > 85:
                continue
            noise = w["tick"] - p.get("shot", -600) < 30 or w["cars"].get(p["car"], {}).get("running")
            if d < (62 if noise else 30):
                group["alert"] = w["tick"] + 600
                break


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
    view = p
    if p.get("car"):
        mount = w["cars"][p["car"]]
        x, y, z = seat_eye(mount, p["seat"], p["look"])
        view = dict(p, x=x, y=y, z=z, height=0)
    best = None
    for key, zombie in w["zombies"].items():
        if dist(zombie, view) > reach + 1:
            continue
        for h in (0.54, 0.94, 1.39):
            point = (zombie["x"], zombie["y"] + h, zombie["z"])
            along, miss = ray(view, point)
            if 0 < along < reach and miss < 0.38 and not through_wall(w, view, point):
                if any(
                    c["y"] + 0.16 < view["y"] + view["height"] + (point[1] - view["y"] - view["height"]) * k / steps
                    < c["y"] + cabin(c["model"])[2] and hit(
                        view["x"] + (point[0] - view["x"]) * k / steps,
                        view["z"] + (point[2] - view["z"]) * k / steps,
                        carbox(c),
                        0,
                    )
                    for c in w["cars"].values()
                    if (c is not mount or p.get("seat") == ROOF) and dist(c, view) < along + 4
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
    players = [q for q in w["people"].values() if not q.get("dead")]
    people = [q for q in players if not q["car"]]
    watch_camps(w, players)
    for key, z in list(w.get("zombies", {}).items()):
        if not any(abs(q["z"] - z["z"]) < 80 and dist(q, z) < 80 for q in players):
            continue
        car = next(
            (
                c
                for c in w["cars"].values()
                if abs(c["speed"]) > 5 and dist(c, z) < 5 and hit(z["x"], z["z"], carbox(c), 0.18)
            ),
            None,
        )
        if car and z.get("champion"):
            if w["tick"] >= z.get("next_impact", 0):
                z["health"] -= min(150, abs(car["speed"]) * 6)
                z["next_impact"] = w["tick"] + 60
            if z["health"] > 0:
                continue
        if car:
            angle = car["a"] + atan2(car["side"], car["speed"])
            ragdoll.fall(w, key, angle, min(8, 2.4 + abs(car["speed"]) * 0.22))
            continue
        group = w.get("camps", {}).get(z.get("group"))
        alert = group and group["alert"] > w["tick"]
        p = min(players if alert else people, key=lambda q: dist(q, z), default=None)
        z["gait"] = 0
        if not p or dist(p, z) > (65 if alert else 27):
            z["attack"] = 0
            continue
        d = dist(p, z)
        a = z["a"] = atan2(p["x"] - z["x"], z["z"] - p["z"])
        vehicle = w["cars"].get(p["car"])
        if vehicle:
            u, v = rotate(z["x"] - vehicle["x"], z["z"] - vehicle["z"], -vehicle["a"])
            width, length = MODELS[vehicle["model"]][1:3]
            d = hypot(max(0, abs(u) - width / 2), max(0, abs(v) - length / 2))
        z["attack"] = max(0, z["attack"] - dt)
        reach = 0.78 if vehicle else 1.23
        if d > reach:
            speed = 3.92 if z.get("runner") else 2.95 if z.get("champion") else 1.78
            # Keep the garage and the first roadside encounter unchanged.
            if abs(z["z"]) > HARD_ZONE:
                speed *= 1.08
            if z.get("runner"):
                a += z["flank"] * clamp((d - 3) / 13, 0, 0.42)
            dx, dz = rotate(0, -dt * speed, a)
            blocks = [carbox(c) for c in w["cars"].values() if dist(c, z) < 6] + list(obstacles(w, z["z"]))
            for u, v in ((dx, dz), (-dz, dx), (dz, -dx)):
                x, y = z["x"] + u, z["z"] + v
                if not any(hit(x, y, b, 0.23) for b in blocks):
                    z.update(x=x, z=y, y=ground(x, y, w["seed"]), gait=1, stride=(z["stride"] + dt * 12) % 12)
                    break
        elif not z["attack"]:
            z["attack"] = 1.26 if z.get("champion") else 1.45
        if 0.99 - dt < z["attack"] <= 0.99 and d < reach + 0.35 and not through_wall(w, z, (p["x"], p["y"], p["z"])):
            if vehicle:
                if "motor" in vehicle["parts"]:
                    vehicle["health"] = max(0, vehicle["health"] - (4 if z["champion"] else 1.5))
                vehicle.update(shake=0.27, kick=z["flank"] * 2)
                for q in players:
                    if q["car"] == p["car"]:
                        q.update(msg="Araca saldırıyorlar! Hareket et veya ateş aç", timer=0.9)
            else:
                damage = 28 if z.get("champion") else 15
                if abs(z["z"]) > HARD_ZONE:
                    damage += 2
                p["hp"] = max(0, p.get("hp", 100) - damage)
                p.update(msg=f"Sopa darbesi  −{damage}", timer=0.65)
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
