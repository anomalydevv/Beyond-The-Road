from math import atan2, hypot, pi, sin, tan

from . import haul, weather
from .layout import (
    ENGINES,
    FACTORY,
    MODELS,
    carbox,
    clamp,
    dist,
    ground,
    hit,
    missing,
    obstacles,
    road,
    rotate,
)

STEP = 1 / 60


def vehicle(model, x, y, z, complete=False):
    from .layout import SLOTS

    return {
        "model": model,
        "cylinders": FACTORY[model],
        "rust": {},
        "trailer": "",
        "hinges": {},
        "impact": 0.0,
        "x": x,
        "y": y,
        "z": z,
        "a": 0.0,
        "speed": 0.0,
        "side": 0.0,
        "rise": 0.0,
        "turn": 0.0,
        "roll": 0.0,
        "pitch": 0.0,
        "flip": 0.0,
        "tip_time": 0.0,
        "spin": 0.0,
        "gear": 0,
        "rpm": 0.0,
        "running": False,
        "fuel": 19.0 if complete else 0.0,
        "coolant": 6.0 if complete else 0.0,
        "oil": 4.0 if complete else 0.0,
        "temp": 25.0,
        "health": 100.0,
        "km": 0.0,
        "lights": False,
        "parts": list(SLOTS[model]) if complete else [],
        "open": {},
        "brake": False,
        "travel": [0.0, 0.0, 0.0, 0.0],
    }


def fault(c):
    if "battery" not in c["parts"]:
        return "Akü takılı değil"
    if "motor" not in c["parts"]:
        return "Motor takılı değil"
    if c["fuel"] <= 0:
        return "Benzin doldur"
    if c["temp"] > 125:
        return "Motorun soğumasını bekle"
    if c["health"] <= 0:
        return "Motor hasarlı • motoru değiştir"
    return ""


def shift(c, d):
    g = c["gear"] + d
    if not -1 <= g <= len(MODELS[c["model"]][5]):
        return
    if (g < 0 and c["speed"] > 1) or (g > 0 and c["speed"] < -1):
        return
    c["gear"] = g


def efficiency(c):
    if c["model"] not in ("truck", "pickup"):
        return 1.0
    if c["cylinders"] != 8:
        return 0.68 if c["model"] == "truck" else 0.86
    return 1.0 if c.get("engine_model", c["model"]) == c["model"] else 0.84


def step_car(w, c, keys, dt):
    model = c["model"]
    _, width, length, mass, torque, ratios, final, _ = MODELS[model]
    x, z, a, v = c["x"], c["z"], c["a"], c["speed"]
    moving = abs(v)
    c["impact"] = max(0.0, c.get("impact", 0.0) - dt)
    radius = 0.49 if model == "truck" else 0.36
    engine = ENGINES[c.get("cylinders", FACTORY[model])]
    baseline = ENGINES[FACTORY[model]]
    fit = efficiency(c)
    torque *= engine[0] / baseline[0] * fit
    c["pop"] = max(0, c.get("pop", 0) - dt)
    c["slide"] = max(0, c.get("slide", 0) - dt * 1.85)
    trailer = w.get("trailers", {}).get(c.get("trailer", ""))
    c["handbrake"] = "hand" in keys
    if trailer and trailer.get("ramp"):
        c.update(speed=0.0, side=0.0, brake=True)
        return
    if trailer:
        mass += 1320 + (560 if trailer.get("box") else 0) + trailer.get("payload", 0)
    c["boost"] = False
    c["brake"] = "brake" in keys or c["handbrake"]
    if c["running"] and fault(c):
        c["running"] = False
    if (
        not c["running"]
        and not c.get("thrust")
        and moving < 0.01
        and abs(c["side"]) < 0.01
        and abs(c["rise"]) < 0.01
        and not c["flip"]
    ):
        c["speed"] = c["side"] = c["rise"] = 0.0
        c["temp"] = max(25, c["temp"] - dt * 1.5)
        c["rpm"] = 0.0
        return
    sand = z > 0 or abs(x - road(z, w["seed"])) > 4.6
    gas = "gas" in keys
    brake = "brake" in keys
    hand = "hand" in keys or not keys and not c["running"] and moving < 0.2
    c["brake"] = brake or hand
    if "auto" in keys:
        if moving < 0.5 and brake and not gas:
            c["gear"] = -1
        if c["gear"] < 0:
            if gas and moving < 0.5:
                c["gear"] = 1
            else:
                gas, brake = brake, gas
        else:
            if not c["gear"]:
                c["gear"] = 1
            if c["rpm"] > 4500:
                shift(c, 1)
            elif c["rpm"] < 1600 and c["gear"] > 1:
                shift(c, -1)
    gear = c["gear"]
    ratio = (ratios[gear - 1] if gear > 0 else -3.25 if gear else 0) * final
    # Low range on loose soil and clutch slip let a loaded tractor start uphill.
    low_range = model == "truck" and sand and (gear == 1 or (gear == -1 and trailer is not None))
    if low_range:
        ratio *= 1.56
    idle = 1850 if low_range and gas else 850
    target = max(idle, moving * abs(ratio) * 9.5493 / radius, 5500 if gas and not gear else 0)
    c["rpm"] += ((min(target, 6900) if c["running"] else 0) - c["rpm"]) * dt * 8
    rpm = c["rpm"]
    if c["running"] and c.get("throttle") and not gas and rpm > 3400 and not c["pop"]:
        c["pop"] = 0.17
        c["pop_tick"] = w["tick"]
    c["throttle"] = gas
    power = 0.0
    boost = (
        "boost" in keys
        and gas
        and gear > 0
        and c["running"]
        and c.get("nitro", 0) > 0
        and c["temp"] < 108
        and not missing(c)
    )
    c["boost"] = boost
    if boost:
        c["nitro"] = max(0, c["nitro"] - dt)
    if c["running"]:
        c["fuel"] = max(
            0, c["fuel"] - dt * engine[1] / fit * (0.001 + (0.009 + rpm * 0.000003 if gas else 0))
        )
        # Thermostat opens gradually. Airflow, fan and coolant govern heat rejection.
        fill = min(1, c["coolant"] / 5.0) if "radiator" in c["parts"] else 0
        thermostat = clamp((c["temp"] - 77) / 15, 0, 1)
        heat = (
            0.64 + rpm * 0.00012 + gas * (0.45 + 0.34 * bool(trailer)) + 2.8 * boost + 0.48 * (c["oil"] < 0.3)
        )
        cooling = (c["temp"] - 25) * (
            0.003 + fill * thermostat * (0.018 + 0.00054 * min(40, moving) + 0.019 * (c["temp"] > 96))
        )
        c["temp"] += dt * (heat - cooling)
        if c["temp"] > 108:
            c["coolant"] = max(0, c["coolant"] - dt * 0.012 * (c["temp"] - 108))
        if c["temp"] > 107 or c["oil"] < 0.3:
            c["health"] = max(0, c["health"] - dt * (0.7 if c["oil"] < 0.3 else 0.4))
        if gas and not missing(c):
            band = clamp(1 - ((rpm - 3550) / 4500) ** 2, 0.24, 1) * clamp((6800 - rpm) / 850, 0.06, 1)
            power = torque * band * ratio * 0.91 / (mass * radius)
            if c["temp"] > 105:
                power *= 0.48
    else:
        c["temp"] = max(25, c["temp"] - dt)
    sky = weather.conditions(w["seed"], w.get("tick", 0))
    wet = 0 if weather.sheltered(x, z) else sky.wet
    adhesion = 1 - wet * (0.09 if sand else 0.225)
    grip = (0.48 if sand else 1) * (0.35 if hand else 1) * adhesion
    steer = ("right" in keys) - ("left" in keys)
    # Bicycle steering saturates at tyre grip. Excess input scrubs speed instead
    # of multiplying lateral acceleration without bound at high road speeds.
    steering = 0.59 / (1 + 0.039 * moving + 0.0018 * moving * moving)
    c["turn"] += (steer * steering - c["turn"]) * min(1, dt * (5.8 if steer else 8.1))
    desired = v * tan(c["turn"]) / (length * 0.63)
    limit = (5.8 if sand else 9.35) * (0.86 if trailer else 1.0) * (0.83 if hand else 1.0)
    limit *= adhesion * (1.13 if model == "sport" and not sand else 1.0)
    max_yaw = min(1.05, limit / max(1.0, moving))
    if hand and steer and moving > 7 and not trailer and not c["flip"]:
        c["slide"] = min(1, c["slide"] + dt * 5.8)
    slip = c["slide"]
    grip *= 1 - 0.76 * slip
    yaw = clamp(desired, -max_yaw, max_yaw) * (1 + 1.05 * slip)
    traction = clamp(power, -4.25, 4.25) if low_range else clamp(power, -6, 6) * (0.58 if sand else 1)
    if boost:
        traction += 3.6
    if hand:
        traction *= 0.38
    acc = traction + clamp(c.get("thrust", 0) / mass, -14, 14) - 9.81 * sin(c["pitch"])
    friction = (0.9 if sand else 0.14) + (0.0013 if sand else 0.00042) * v * v
    friction += (
        int(brake) * (5 if sand else 10.4 if model == "sport" else 9) * adhesion
        + hand * 5 * adhesion
        + (not gas and gear != 0) * 0.48
    )
    friction += min(2.45, max(0.0, abs(desired * v) - limit) * 0.17)
    v += acc * dt
    v -= clamp(v, -friction * dt, friction * dt)
    lateral = yaw * v
    if moving > 3 and sky.storm and not weather.sheltered(x, z):
        c["side"] += sky.wind * dt * (0.18 if trailer else 0.081)
    c["side"] += (-lateral - c["side"] * grip * 8.6) * dt
    c["side"] = clamp(c["side"], -min(moving * 0.55, 5.5), min(moving * 0.55, 5.5))
    # Tip only if an already tilted chassis is still being loaded on one side.
    unstable = abs(c["roll"]) > 0.55 and abs(lateral) > 5.0
    c["tip_time"] = clamp(c["tip_time"] + dt * (1 if unstable else -3), 0, 0.5)
    if c["tip_time"] > 0.38 and not c["flip"]:
        c["flip"] = 0.01
    if c["flip"]:
        c["flip"] = min(pi, c["flip"] + dt * 3.5)
        c["running"] = False
        v *= 0.94
        if c["flip"] == pi:
            v = 0
    # Side acceleration and air pressure act on unlatched doors.
    for slot, t in tuple(c["open"].items()):
        if slot.startswith("door_") and 0.015 < t < 1 and "goal:" + slot not in c["open"]:
            side = -1 if slot.endswith(("0", "2")) else 1
            force = -side * lateral * 0.46 - v * abs(v) * 0.009 * t
            if abs(force) > 0.24:
                c["hinges"][slot] = clamp(c["hinges"].get(slot, 0) + force * dt, -4, 4)
    a += yaw * dt
    dx, dz = rotate(c["side"] * dt, -v * dt, a)
    nx, nz = x + dx, z + dz

    def contact(lx, lz):
        ux, uz = rotate(lx, lz, a)
        return ground(nx + ux, nz + uz, w["seed"])

    half = length * 0.315
    fl, fr, bl, br = [contact(i * width * 0.45, j * half) for j in (-1, 1) for i in (-1, 1)]
    h = (fl + fr + bl + br) * 0.25
    c["rise"] += ((h - c["y"]) * 145 - 19 * c["rise"]) * dt
    c["y"] = max(h - 0.07, c["y"] + dt * c["rise"])
    c["pitch"] += (
        (atan2(fl + fr - bl - br, 4 * half) + clamp((v - c["speed"]) * 0.24, -0.06, 0.045) - c["pitch"])
        * dt
        * 7
    )
    c["roll"] += (
        (atan2(fr + br - fl - bl, width * 1.8) + clamp(lateral * 0.009, -0.21, 0.21) - c["roll"]) * dt * 7
    )
    for i, surface in enumerate((fl, fr, bl, br)):
        wheel_y = (
            c["y"]
            + (-1 if i % 2 == 0 else 1) * width * 0.45 * sin(c["roll"])
            + (1 if i < 2 else -1) * half * sin(c["pitch"])
        )
        c["travel"][i] += clamp(surface - wheel_y - c["travel"][i], -0.08, 0.08) * dt * 32
    if abs(nz) < 40 or moving > 0.01 or abs(c["side"]) > 0.01:
        blocks = list(obstacles(w, nz))
        for t in w.get("trailers", {}).values():
            if t is not trailer and dist(t, c) < 15:
                # A tractor may back under the raised front end to reach the pin.
                if model == "truck" and not t["tow"] and not t.get("ramp"):
                    u, d = rotate(0, 1.45, t["a"])
                    blocks.append((t["x"] + u, t["z"] + d, 2.49, 4.18, t["a"]))
                else:
                    blocks.append(haul.box(t))
        blocks.extend(
            carbox(o) for o in w["cars"].values() if c is not o and not o.get("carrier") and dist(c, o) < 10
        )
        for offset in (-1, 0, 1):
            qx, qz = rotate(0, offset * (length - width) * 0.5, a)
            if any(hit(nx + qx, nz + qz, b, width * 0.46) for b in blocks):
                severity = hypot(v, c["side"])
                c["speed"] = -v * 0.145
                c["side"] = 0.0
                impact(w, c, severity, offset)
                return
    if trailer:
        proposed = dict(c, x=nx, z=nz, a=a)
        if not haul.move(w, trailer, proposed, exclude=c):
            c["speed"] = -v * 0.08
            c["side"] = 0.0
            impact(w, c, moving * 0.63, 1)
            return
    c.update(x=nx, z=nz, a=a, speed=v)
    c["spin"] = (c["spin"] - v * dt / radius) % (2 * pi)
    c["km"] += hypot(dx, dz) / 1000


def impact(w, c, speed, end):
    if speed < 5.8 or c.get("impact", 0) > 0:
        return
    c["impact"] = 0.65
    for slot in c["parts"]:
        if slot.startswith("door_") and (speed > 18 or c["open"].get(slot, 0) > 0.02):
            c["open"].pop("goal:" + slot, None)
            c["hinges"][slot] = clamp(speed * 0.105, 0, 4)
    c["health"] = max(0, c["health"] - (speed - 5.8) * 0.76)
    if speed >= 28:
        for p in w["people"].values():
            if any(w["cars"].get(p.get(key)) is c for key in ("car", "cabin")):
                p["fatal"] = True
    if speed < 11:
        return
    from .interaction import anchor, attached
    from .sim import item, occupied

    key = next((i for i, o in w["cars"].items() if o is c), "")
    taken = occupied(w, key) if key else set()
    if end < 0:
        order = ["lamp_0", "lamp_1", "hood", "glass", "radiator", "wheel_0", "battery", "motor"]
    elif end > 0:
        order = ["trunk", "rear", "door_3", "door_2", "wheel_2", "wheel_3"]
    else:
        i = 0 if c["turn"] < 0 else 1
        order = [f"door_{i}", f"door_{i + 2}", "glass", f"wheel_{i}", "hood"]
    count = 1 + int((speed - 11) / 5.2)
    for j, s in enumerate([s for s in order if s in c["parts"] and s not in taken][:count]):
        x, _y, _z = anchor(c, s)
        xx, yy, zz = attached(c, s)
        pos = (xx, yy, zz)
        ident = item(w, s, c["model"], pos)
        o = w["items"][ident]
        w["moving"][ident] = True
        side = 1 if x > 0 or x == 0 and j % 2 else -1
        vx, vz = rotate(side * (2.5 + 0.054 * speed), -end * speed * 0.153, c["a"])
        o.update(
            vx=vx,
            vy=1.71 + j * 0.36,
            vz=vz,
            a=c["a"],
            spin=side * (2.0 + j),
            rust=c.get("rust", {}).pop(s, 1.0),
        )
        if s == "motor":
            o.update(health=c["health"], cylinders=c["cylinders"], model=c.get("engine_model", c["model"]))
        if s == "radiator":
            c["coolant"] *= 0.16
        c["parts"].remove(s)
        for d in (s, "goal:" + s):
            c["open"].pop(d, None)
        c.get("hinges", {}).pop(s, None)
    if missing(c):
        c["running"] = False
    if end == 0 and speed > 33 and abs(c["roll"]) > 0.093:
        c["flip"] = 0.01
