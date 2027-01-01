from itertools import chain
from math import atan2, cos, hypot, pi, sin, tan

from . import customs, dynamics, falls, haul, weather
from .dynamics import dot
from .mesh import sub
from .layout import (
    CAPS,
    biome,
    ENGINES,
    cabin,
    world,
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
RUNAWAY_TIME = 7.0
RECOVERY_TIME = 3.0


def vehicle(model, x, y, z, complete=False):
    from .layout import SLOTS

    return {
        "model": model,
        "paint": customs.factory_paint(),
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
        "dome": False,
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
        return "Motorin doldur" if c.get("diesel") else "Benzin doldur"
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


def explode(w, c):
    from .sim import item, occupied, tell

    key = next(i for i, car in w["cars"].items() if car is c)
    seats = occupied(w, key)
    for j, slot in enumerate(tuple(c["parts"])):
        if slot in seats:
            continue
        angle = j * 2.39996
        dx, dz = sin(angle), sin(angle + pi / 2)
        # Start outside the chassis so scattered parts remain reachable.
        width, length = MODELS[c["model"]][1:3]
        radius = min((width / 2 + 0.25) / max(abs(dx), 0.001), (length / 2 + 0.25) / max(abs(dz), 0.001))
        pos = world(c, dx * radius, 1.05, dz * radius)
        ident = item(w, slot, c["model"], pos)
        o = w["items"][ident]
        vx, vz = rotate(dx * 4, dz * 4, c["a"])
        o.update(vx=vx, vz=vz, vy=2.6 + j % 4, spin=4 + j % 5, rust=c["rust"].pop(slot, 1))
        customs.transfer(c, slot, o)
        if slot == "motor":
            o.update(diesel=c.get("diesel", False), cylinders=c["cylinders"],
                     health=max(30, c["health"] * 0.6), model=c.get("engine_model", c["model"]))
        w["moving"][ident] = True
        c["parts"].remove(slot)
    c.update(running=False, speed=0, side=0, rpm=0, temp=85, gear=0, open={}, hinges={},
             lights=False, runaway=0, rescue=0, blast_tick=w["tick"], shake=0.7, kick=1,
             oil=min(4, c["oil"]), boost=False, throttle=False)
    for p in w["people"].values():
        if p["car"] == key:
            tell(p, "Patlama! Parçaları toplayıp aracı onar")


def step_car(w, c, keys, dt):
    model = c["model"]
    _, width, length, mass, torque, ratios, final, _ = MODELS[model]
    x, z, a, v = c["x"], c["z"], c["a"], c["speed"]
    moving = abs(v)
    crosswind, headwind, turbulence = c.pop("gust", (0, 0, 0))
    c["impact"] = max(0.0, c.get("impact", 0.0) - dt)
    bike = model == "bike"
    radius = 0.49 if model == "truck" else 0.325 if bike else 0.36
    engine = ENGINES[c.get("cylinders", FACTORY[model])]
    baseline = ENGINES[FACTORY[model]]
    fit = efficiency(c)
    torque *= engine[0] / baseline[0] * fit
    c["pop"] = max(0, c.get("pop", 0) - dt)
    c["slide"] = max(0, c.get("slide", 0) - dt * 1.85)
    trailer = w.get("trailers", {}).get(c.get("trailer", ""))
    if c["flip"] and not c.get("motion"):
        # Old saves stored the upside-down height only in the renderer.
        c["y"] += (cabin(model)[2] + .054) * .5 * (1 - cos(c["flip"]))
        dynamics.Body(c).write(True)
    if not trailer and not c.get("motion") and (
        abs(c["side"]) > 6 or c["rise"] > 3 or c["y"] > ground(x, z, w["seed"]) + .22
        or bike and (abs(c["roll"]) > dynamics.BIKE_TIP or abs(c["pitch"]) > 1.18)
    ) and not any(haul.on_ramp(t, c) for t in w.get("trailers", {}).values()):
        dynamics.Body(c).write(True)
    if c.get("motion"):
        if bike and (abs(c["flip"]) > dynamics.BIKE_TIP or abs(c["pitch"]) > 1.18):
            falls.eject(w, c, max(8, hypot(v, c["side"])), dynamics.Body(c).velocity, overturn=True)
        if c["motion"].get("asleep"):
            return
        c["boost"] = False
        c["temp"] = max(25, c["temp"] - dt)
        landing = dynamics.advance(c, dt, w["seed"])
        if landing:
            speed, (u, _, j) = landing
            impact(w, c, speed, -1 if j < -length*.27 else 1 if j > length*.27 else 0, u)
        blocks = list(obstacles(w, c["z"]))
        blocks.extend(haul.box(t) for t in w.get("trailers", {}).values() if dist(t, c) < 15)
        resolve_contacts(w, c, blocks, (c["x"] - x, c["z"] - z))
        return
    c["handbrake"] = "hand" in keys or c.get("parked", False)
    clutch = c["clutch"] = "run" in keys and "auto" not in keys
    diesel = c.get("diesel", False)
    if diesel and c["running"] and c["oil"] >= CAPS["oil"] - 1e-6 and not fault(c):
        c.setdefault("rescue", 0)
        if not c.get("runaway"):
            c["runaway"] = RUNAWAY_TIME
    if c.get("runaway"):
        c["runaway"] -= dt
        c["rescue"] = c["rescue"] + dt if "gas" in keys and "hand" in keys else 0
        c.update(running=True, rpm=6550 + 280 * sin(w["tick"]), shake=0.22, kick=sin(w["tick"]))
        if c["rescue"] >= RECOVERY_TIME - 1e-6:
            c.update(running=False, oil=4, runaway=0, rescue=0, rpm=0, gear=0)
            for p in w["people"].values():
                if w["cars"].get(p["car"]) is c:
                    p.update(msg="Motor durdu • Yağ 4 L", timer=3)
            return
        if c["runaway"] <= 1e-6:
            explode(w, c)
            return
    if trailer and trailer.get("ramp"):
        c.update(speed=0.0, side=0.0, brake=True)
        return
    if trailer:
        mass += 1320 + (560 if trailer.get("box") else 0) + trailer.get("payload", 0)
    c["boost"] = False
    c["brake"] = "brake" in keys or c["handbrake"]
    if c["running"] and not c.get("runaway") and fault(c):
        c["running"] = False
    steer = ("right" in keys) - ("left" in keys)
    steering = 0.59 / (1 + 0.039 * moving + 0.0018 * moving * moving)
    if bike:
        bank = c.get("bank", 0.)
        rate = 1.72 if steer and steer*bank >= 0 else 3.65
        bank += clamp(steer - bank, -rate*dt, rate*dt)
        c["bank"] = bank if moving > .5 else 0.
        steering *= .32 + .68*abs(bank)
    c["turn"] += (steer * steering - c["turn"]) * min(1, dt * (5.8 if steer else 8.1))
    if bike and moving < 0.1:
        c["wheelie"] = 0.0
        c["lift_rate"] = 0.0
        c["lift_input"] = 0.
        c["roll"] *= max(0, 1 - dt * 10)
    if (
        not c["running"]
        and not c.get("thrust")
        and not turbulence
        and moving < 0.01
        and abs(c["side"]) < 0.01
        and abs(c["rise"]) < 0.01
        and not c["flip"]
    ):
        c["speed"] = c["side"] = c["rise"] = 0.0
        c["temp"] = max(25, c["temp"] - dt * 1.5)
        c["rpm"] = 0.0
        return
    ramp = next((t for t in w.get("trailers", {}).values() if haul.on_ramp(t, c)), None)
    sand = ramp is None and (z > 0 or abs(x - road(z, w["seed"])) > 4.6)
    gas = "gas" in keys
    brake = "brake" in keys
    hand = c["handbrake"] or not keys and not c["running"] and moving < 0.2
    c["brake"] = brake or hand
    if "auto" in keys and not c.get("runaway"):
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
            if c["rpm"] > (3600 if diesel else 4500):
                shift(c, 1)
            elif c["rpm"] < 1600 and c["gear"] > 1:
                shift(c, -1)
    gear = c["gear"]
    ratio = (ratios[gear - 1] if gear > 0 else -3.25 if gear else 0) * final
    # Low range on loose soil and clutch slip let a loaded tractor start uphill.
    low_range = (model == "truck" and sand and (gear == 1 or (gear == -1 and trailer is not None))) or (
        ramp is not None and abs(gear) == 1
    )
    if low_range:
        ratio *= 1.56
    # Let first gear slip the clutch near stall speed on an uphill start.
    uphill = gear == 1 and c["pitch"] > 0.075 and moving < 4 and "auto" not in keys
    idle = 2200 if uphill and gas else 1850 if low_range and gas else 850
    if clutch:
        ratio = 0
        idle = 850
    target = max(idle, moving * abs(ratio) * 9.5493 / radius, 5500 if gas and (not gear or clutch) else 0)
    c["rpm"] += ((min(target, 6900) if c["running"] else 0) - c["rpm"]) * dt * 8
    if diesel and not c.get("runaway"):
        c["rpm"] = min(c["rpm"], 4750)
        torque *= 1.24 if c["rpm"] < 3200 else 0.92
    rpm = c["rpm"]
    if not diesel and c["running"] and c.get("throttle") and not gas and rpm > 3400 and not c["pop"]:
        c["pop"] = 0.17
        c["pop_tick"] = w["tick"]
    c["throttle"] = gas
    power = 0.0
    boost = (
        ramp is None and not clutch and "boost" in keys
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
            0, c["fuel"] - dt * (0.82 if diesel else 1) * engine[1] / fit * (0.001 + (0.009 + rpm * 0.000003 if gas else 0))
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
    dust = weather.dust(w["seed"], w.get("tick", 0), x, z)
    wet = 0 if weather.sheltered(x, z) else sky.wet
    adhesion = 1 - wet * (0.09 if sand else 0.225)
    if biome(z) == 2:
        adhesion *= 0.63 if sand else 0.86
    grip = (0.48 if sand else 1) * (0.35 if hand else 1) * adhesion
    grip *= 1 - 0.62 * turbulence
    wind_scale = (1240 / mass) ** 0.62
    # Bicycle steering saturates at tyre grip. Excess input scrubs speed instead
    # of multiplying lateral acceleration without bound at high road speeds.
    desired = v * tan(c["turn"]) / (length * 0.63)
    limit = (5.8 if sand else 9.35) * (0.86 if trailer else 1.0) * (0.83 if hand else 1.0)
    limit *= adhesion * (1.13 if model in ("sport", "poyraz") and not sand else 1.0)
    max_yaw = min(1.05, limit / max(1.0, moving))
    if bike:
        max_yaw *= 1.15 * (1 - 0.87 * c.get("wheelie", 0.0))
    if not bike and hand and steer and moving > 7 and not trailer and not c["flip"]:
        c["slide"] = min(1, c["slide"] + dt * 5.8)
    slip = c["slide"]
    grip *= 1 - 0.76 * slip
    yaw = clamp(desired, -max_yaw, max_yaw) * (1 + 1.05 * slip)
    traction = clamp(power, -4.25, 4.25) if low_range else clamp(power, -6, 6) * (0.58 if sand else 1)
    if bike:
        traction = clamp(power, -5, 9.8) * (0.46 if sand else adhesion)
    if ramp:
        # Low-gear throttle and engine drag vary continuously with wheel speed.
        traction *= adhesion * clamp(1.6 - moving * 0.32, 0, 1)
    elif boost:
        traction += 3.6
    if hand:
        traction *= 0.38
    acc = traction + clamp(c.get("thrust", 0) / mass, -14, 14) - 9.81 * sin(c["pitch"])
    acc += wind_scale * (headwind * 4.6 - v * turbulence * 0.125)
    friction = (0.9 if sand else 0.14) + (0.0013 if sand else 0.00042) * v * v
    friction += (
        int(brake) * (5 if sand else 10.4 if model in ("sport", "poyraz") else 9) * adhesion
        + hand * 5 * adhesion
        + (not gas and gear != 0 and not clutch) * 0.48
    )
    friction += min(2.45, max(0.0, abs(desired * v) - limit) * 0.17)
    if not clutch and not gas and gear and c["running"] and c["pitch"] < -0.055 and v > 0:
        friction += min(2.4, abs(ratio) * moving * 0.012)
    if ramp and gear and c["running"] and not clutch:
        friction += max(0, moving - 2) * 0.85
    v += acc * dt
    v -= clamp(v, -friction * dt, friction * dt)
    lateral = yaw * v
    if moving > 3 and sky.storm and not weather.sheltered(x, z):
        c["side"] += sky.wind * dt * (0.18 if trailer else 0.081)
    if moving > 2 and dust:
        c["side"] += dt * dust * (1.5 + 2.3 * sin(1.82 * sky.time))
    c["side"] += crosswind * wind_scale * dt * (6 if hand else 12)
    c["side"] += (-lateral - c["side"] * grip * 8.6) * dt
    side_limit = min(moving * 0.55 + 4 * turbulence, 5.5)
    c["side"] = clamp(c["side"], -side_limit, side_limit)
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
        surface = ground(nx + ux, nz + uz, w["seed"])
        if ramp:
            _, depth = rotate(nx + ux - ramp["x"], nz + uz - ramp["z"], -ramp["a"])
            return haul.deck_height(ramp, depth, surface)
        return surface

    half = 0.717 if bike else length * 0.315
    if bike:
        fl = fr = contact(0, -half)
        bl = br = contact(0, half)
    else:
        fl, fr, bl, br = [contact(i * width * 0.45, j * half) for j in (-1, 1) for i in (-1, 1)]
    h = (fl + fr + bl + br) * 0.25
    # Use a damped spring for deck transitions, including the change in slope at the hinge.
    if ramp:
        spring = 15 * (1240 / mass) ** 0.25
        c["rise"] += ((h - c["y"]) * spring**2 - 1.7 * spring * c["rise"]) * dt
    else:
        # The road can push the tyres up, but cannot pull them down over a crest.
        c["rise"] += max(-9.81, (h - c["y"]) * 145 - 19 * c["rise"]) * dt
    c["y"] = max(h - 0.07, c["y"] + dt * c["rise"])
    response = 12 if ramp else 7
    c["pitch"] += (
        (atan2(fl + fr - bl - br, 4 * half) + clamp((v - c["speed"]) * 0.24, -0.06, 0.045) - c["pitch"])
        * dt
        * response
    )
    if bike:
        # A damped torque response makes throttle lifts and brake landings continuous.
        lift = c.get("wheelie", 0.0)
        enabled = ("duck" in keys and gas and power > 0 and not brake and not hand
                   and not ramp and 2 < v < 47 and not c["flip"])
        lift_input = c["lift_input"] = min(1., c.get("lift_input", 0.) + dt / 1.28) if enabled else 0.
        target = (0.62 * lift_input * clamp((v - 2) / 5, 0, 1) * clamp((47 - v) / 12, 0, 1)
                  * (1 - min(0.78, abs(lateral) / 12)) * (0.65 if sand else adhesion)) if enabled else 0
        stiffness = 14 if brake else 8.5 if enabled else 5.4
        rate = c.get("lift_rate", 0) + dt * (stiffness**2 * (target - lift) - 1.68 * stiffness * c.get("lift_rate", 0))
        c["wheelie"] = clamp(lift + dt * rate, 0, 0.72)
        c["lift_rate"] = rate if 0 < c["wheelie"] < 0.72 else 0
        lean_limit = .52 * abs(c["bank"]) * clamp(moving / 9, 0, 1)
        lean = clamp(-atan2(lateral, 9.81), -lean_limit, lean_limit) - crosswind*.055
        c["roll"] += (lean - c["roll"]) * min(1, dt * 10)
    else:
        lean = (atan2(fr + br - fl - bl, width * 1.8) + clamp(lateral * 0.009, -0.21, 0.21)
                - crosswind * wind_scale * 0.14)
        c["roll"] += (lean - c["roll"]) * dt * 7
    for i, surface in enumerate(() if bike else (fl, fr, bl, br)):
        wheel_y = (
            c["y"]
            + (-1 if i % 2 == 0 else 1) * width * 0.45 * sin(c["roll"])
            + (1 if i < 2 else -1) * half * sin(c["pitch"])
        )
        c["travel"][i] += clamp(surface - wheel_y - c["travel"][i], -0.08, 0.08) * dt * 32
    if ramp or abs(nz) < 40 or moving > 0.01 or abs(c["side"]) > 0.01:
        blocks = list(obstacles(w, nz))
        for t in w.get("trailers", {}).values():
            if t is not trailer and dist(t, c) < 15:
                if haul.drive_lane(t, c, nx, nz, a):
                    # Only enter through the foot of the ramp, never through a wall.
                    if t is ramp or haul.loading_offset(t, c)[1] >= haul.RAMP_END + length / 2:
                        if not any(
                            not q["car"] and not q.get("dead") and hit(q["x"], q["z"], (nx, nz, width, length, a))
                            for q in w["people"].values()
                        ):
                            continue
                # A tractor may back under the raised front end to reach the pin.
                if model == "truck" and not t["tow"] and not t.get("ramp"):
                    u, d = rotate(0, 1.45, t["a"])
                    if t.get("box"):
                        u, d = rotate(0, 2.235, t["a"])
                        blocks.append((t["x"] + u, t["z"] + d, haul.BOX_WIDTH, 5.75, t["a"]))
                    else:
                        blocks.append((t["x"] + u, t["z"] + d, 2.49, 4.18, t["a"]))
                else:
                    blocks.append(haul.box(t))
        c.update(x=nx, z=nz, a=a, speed=v)
        if resolve_contacts(w, c, blocks, (dx, dz)):
            return
    if trailer:
        proposed = dict(c, x=nx, z=nz, a=a)
        if not haul.move(w, trailer, proposed, exclude=c):
            c.update(x=x, z=z, a=a-yaw*dt)
            c["speed"] = -v * 0.08
            c["side"] = 0.0
            impact(w, c, moving * 0.63, 1)
            return
    c.update(x=nx, z=nz, a=a, speed=v)
    # Mounted wheels share the chassis rotation. Loose tyres rotate in carry.loose.
    c["spin"] = (c["spin"] - v * dt / radius) % (2 * pi)
    c["km"] += hypot(dx, dz) / 1000


def resolve_contacts(w, c, blocks, travel):
    box = carbox(c)
    candidates = ((block, None) for block in blocks)
    others = ((carbox(o), o) for o in w["cars"].values()
              if c is not o and not o.get("carrier") and dist(c, o) < 11)
    for block, other in chain(candidates, others):
        contact = dynamics.overlap(box, block, travel)
        if not contact:
            continue
        if other and (c.get("motion") or other.get("motion")):
            if not dynamics.vertical_overlap(c, other):
                continue
        if not other and block[2:4] == (.84, .69) and w["tick"] - c.get("blast_tick", -600) > 240:
            if hypot(c["speed"], c["side"]) >= 2:
                falls.eject(w, c, hypot(c["speed"], c["side"]), dynamics.Body(c).velocity)
                explode(w, c)
                return True
        vx, vz = contact[1][0], contact[1][2]
        incoming = dynamics.Body(c).velocity
        other_velocity = dynamics.Body(other).velocity if other else None
        speeds = dynamics.collide(c, other, contact)
        for car, speed, sign, velocity in ((c, speeds[0], -1, incoming), (other, speeds[1], 1, other_velocity)):
            if car and speed > 0:
                side, longitudinal = rotate(sign*vx, sign*vz, -car["a"])
                end = (1 if longitudinal > 0 else -1) if abs(longitudinal) > abs(side) else 0
                impact(w, car, speed, end, side, velocity)
        return True
    return False


def impact(w, c, speed, end, hit_side=0, incoming=None):
    if speed < 5.8:
        return
    falls.eject(w, c, speed, incoming or dynamics.Body(c).velocity)
    if c.get("impact", 0) > 0:
        return
    c.update(impact=.26, shake=.46, kick=clamp(speed*.14, 1, 5))
    for slot in c["parts"]:
        if slot.startswith("door_") and (speed > 18 or c["open"].get(slot, 0) > 0.02):
            c["open"].pop("goal:" + slot, None)
            c["hinges"][slot] = clamp(speed * 0.105, 0, 4)
    c["health"] = max(0, c["health"] - (speed - 5.8) * 0.76)
    if speed < 11:
        return
    from .interaction import attached
    from .sim import occupied

    key = next((i for i, o in w["cars"].items() if o is c), "")
    taken = occupied(w, key) if key else set()
    i = 0 if hit_side < 0 else 1
    if c["model"] == "bike":
        order = ["lamp_0", "lamp_1", "wheel_0", "radiator"] if end < 0 else ["wheel_1", "battery"]
    elif end < 0:
        order = [f"lamp_{i}", f"lamp_{1-i}", "hood", "glass", "radiator", f"wheel_{i}", "battery", "motor"]
    elif end > 0:
        order = ["trunk", "rear", "door_3", "door_2", "wheel_2", "wheel_3"]
    else:
        order = [f"door_{i}", f"door_{i + 2}", "glass", f"wheel_{i}", f"wheel_{i+2}", "hood"]
    count = 1 + int((speed - 11) / 4.6)
    if speed > 30:
        order.extend(s for s in c["parts"] if s not in order and not s.startswith("seat"))
    body = dynamics.Body(c)
    for j, s in enumerate([s for s in order if s in c["parts"] and s not in taken][:count]):
        arm = sub(attached(c, s), body.center)
        vx, vy, vz = body.point_velocity(arm)
        lateral = dot(arm, body.axes[0])
        side = 1 if lateral > .01 or abs(lateral) <= .01 and j % 2 else -1
        dx, dz = rotate(side * (2.1 + .05*speed), -end*speed*.12, c["a"])
        detach(w, c, s, vx+dx, max(.7, vy+1.55+j*.29), vz+dz, side*(2.0+j))
    if missing(c):
        c["running"] = False


def detach(w, c, s, vx, vy, vz, spin):
    from .interaction import attached
    from .sim import item

    pos = attached(c, s)
    ident = item(w, s, c["model"], pos)
    o = w["items"][ident]
    w["moving"][ident] = True
    o.update(vx=vx, vy=vy, vz=vz, a=c["a"], spin=spin, rust=c.get("rust", {}).pop(s, 1.0))
    customs.transfer(c, s, o)
    if s == "motor":
        o.update(diesel=c.get("diesel", False), health=c["health"], cylinders=c["cylinders"], model=c.get("engine_model", c["model"]))
    if s == "radiator":
        c["coolant"] *= 0.16
    c["parts"].remove(s)
    for d in (s, "goal:" + s):
        c["open"].pop(d, None)
    c.get("hinges", {}).pop(s, None)
