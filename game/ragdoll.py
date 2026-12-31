"""Joint constraints, protective reflexes and loose bodies in a local frame."""

from math import cos, hypot, sin

from .actors import axes, bone, mix, pose
from .dynamics import add, dot
from .layout import clamp, ground, rotate
from .mesh import sub, unit

LIFETIME = 60 * 55
CASH = 5
RUNNER_CASH = 10
CHAMPION_CASH = 20
SETTLE = 60 * 2
RADII = (0.23, 0.24, 0.316, 0.105, 0.113, 0.08, 0.092, 0.105, 0.113, 0.08, 0.092, 0.04, 0.068)
LINKS = (
    (0, 1, 0.61),
    (1, 2, 0.33),
    (0, 2, 0.94),
    (3, 4, 0.217),
    (5, 6, 0.34),
    (7, 8, 0.217),
    (9, 10, 0.34),
    (11, 12, 0.8),
)


def frame(nodes):
    x, y, z = unit(sub(nodes[1], nodes[0]))
    q = unit((z, 0, -x, 1 + y)) if y > -0.999 else (1, 0, 0, 0)
    return q, axes(q)


def offset(origin, basis, x, y=0, z=0):
    return tuple(p + a * x + b * y + c * z for p, (a, b, c) in zip(origin, basis))


def fall(w, key, angle, power):
    z = w["zombies"].pop(key)
    w.setdefault("cash_drops", {})[key] = dict(
        x=z["x"], y=z["y"], z=z["z"],
        value=CHAMPION_CASH if z.get("champion") else RUNNER_CASH if z.get("runner") else CASH
    )
    parts = list(pose(phase=z["stride"], gait=z["gait"], target=z["target"], grip=1, hand_side=1))
    hip = (parts[3][1][0], parts[3][1][1] - 0.31, 0)
    nodes = [hip, (hip[0], hip[1] + 0.61, 0), parts[0][1]]
    for i in (4, 11):
        foot = parts[i + 2][1]
        ankle = (foot[0], foot[1], foot[2] + 0.042)
        wrist = parts[i + 5][1]
        for mid, end in ((parts[i + 1][1], ankle), (parts[i + 4][1], wrist)):
            nodes.extend([tuple(2 * a - b for a, b in zip(mid, end)), end])
    swing = max(0, 1 - abs(z["attack"] - 1) * 3.8)
    tilt = -0.28 - 1.52 * swing
    x, y, d = nodes[10]
    nodes.extend((x, y + h * cos(tilt), d + h * sin(tilt)) for h in (-0.13, 0.67))
    dx, dz = rotate(0, -power, angle - z["a"])
    prev = []
    for i, (x, y, d) in enumerate(nodes):
        k = (0.15 + min(y, 1.3) * 0.84) / 30
        spread = (-1 if i < 7 else 1) * (0.018 if i in (5, 6, 9, 10, 11, 12) else 0.003)
        prev.append([x - dx * k - spread, y - 0.18 * power * k, d - dz * k])
    # Give the released club an independent tumble even for a head-on hit.
    prev[12][0] -= 0.046
    prev[12][2] -= 0.025
    bodies = w.setdefault("bodies", {})
    bodies[key] = {
        "x": z["x"],
        "y": z["y"],
        "z": z["z"],
        "a": z["a"],
        "born": w["tick"],
        "nodes": list(map(list, nodes)),
        "prev": prev,
    }


def constrain(a, b, length, weight=0.5):
    x, y, z = sub(b, a)
    correction = 1 - length / max(0.0001, hypot(x, y, z))
    for i, v in enumerate((x, y, z)):
        b[i] -= v * correction * (1 - weight)
        if weight:
            a[i] += v * correction * weight


def reflex(nodes, velocity, clearance, age, dt):
    """Reach along the fall, tuck the knees, then soften the arms on contact."""
    _, basis = frame(nodes)
    speed = max(1., hypot(velocity[0], velocity[2]))
    dx, dz = velocity[0]/speed, velocity[2]/speed
    strength = clamp(1-age/1.1, 0, 1)
    brace = clamp(1-clearance/.85, 0, 1)
    for side, i in ((-1, 3), (1, 7)):
        shoulder = offset(nodes[1], basis, side*.248)
        hand = (shoulder[0]+.38*dx+side*.14, shoulder[1]+.13-.57*brace, shoulder[2]+.38*dz)
        nodes[i+3][:] = mix(nodes[i+3], hand, dt*strength*(4+5*brace))
        knee = offset(nodes[0], basis, side*.17, -.1, -.15)
        nodes[i][:] = mix(nodes[i], knee, dt*strength*4)
        ankle = offset(nodes[0], basis, side*.19, -.32, .015)
        nodes[i+1][:] = mix(nodes[i+1], ankle, dt*strength*3)


def constrain_pose(nodes):
    for i, j, length in LINKS:
        if j < len(nodes):
            constrain(nodes[i], nodes[j], length)
    _, basis = frame(nodes)
    up = tuple(row[1] for row in basis)
    for side, i in ((-1, 3), (1, 7)):
        hip = offset(nodes[0], basis, side*.165, .04)
        shoulder = offset(nodes[1], basis, side*.248)
        # Keep folded legs below the pelvis in the body's frame, even upside down.
        for joint, limit in ((nodes[i], .015), (nodes[i+1], -.145)):
            excess = dot(sub(joint, hip), up) - limit
            if excess > 0:
                joint[:] = add(joint, up, -excess)
        constrain(hip, nodes[i], .22, 0)
        constrain(shoulder, nodes[i+2], .34, 0)
        for joint in (nodes[i+2], nodes[i+3]):
            if hypot(*sub(joint, nodes[2])) < .38:
                constrain(nodes[2], joint, .38, 0)


def advance(w):
    bodies = w.get("bodies", {})
    for key, body in list(bodies.items()):
        age = w["tick"] - body["born"]
        if age >= LIFETIME:
            del bodies[key]
            continue
        if age >= SETTLE:
            if body.pop("prev", None):
                body["nodes"] = [[round(v, 3) for v in node] for node in body["nodes"]]
            continue
        if age % 2 or not age:
            continue
        nodes = body["nodes"]
        hip_velocity = tuple(d*30 for d in sub(nodes[0], body["prev"][0]))
        floors = []
        for p, last, r in zip(nodes, body["prev"], RADII):
            for axis in range(3):
                velocity = (p[axis] - last[axis]) * 0.985
                last[axis] = p[axis]
                p[axis] += velocity
            p[1] -= 9.81 / 900
            x, z = rotate(p[0], p[2], body["a"])
            floors.append(ground(body["x"] + x, body["z"] + z, w["seed"]) - body["y"] + r)
        if age < 45:
            reflex(nodes, hip_velocity, nodes[0][1]-floors[0], age/40, 1/30)
        for _ in range(4):
            constrain_pose(nodes)
            for p, h in zip(nodes, floors):
                p[1] = max(h, p[1])
        for p, last, h in zip(nodes, body["prev"], floors):
            if p[1] <= h + 0.001:
                last[1] = h
                for axis in (0, 2):
                    last[axis] += 0.48 * (p[axis] - last[axis])


def fallen_pose(nodes):
    hip, chest, head = nodes[:3]
    q, basis = frame(nodes)
    one = (1, 1, 1)
    yield "head", head, q, one
    for side in (-1, 1):
        yield "eye", offset(head, basis, side * 0.111, -0.018, -0.301), q, one
    yield "body", mix(hip, chest, 0.51), q, one
    for side, i in ((-1, 3), (1, 7)):
        knee, ankle, elbow, wrist = nodes[i : i + 4]
        yield bone("leg", offset(hip, basis, side * 0.165, 0.04), knee, 0.21)
        yield bone("leg", knee, ankle, 0.21)
        yield "foot", offset(ankle, basis, 0, 0, -0.042), q, one
        yield bone("arm", offset(chest, basis, side * 0.248), elbow, 0.34)
        fore = bone("arm", elbow, wrist, 0.34)
        yield fore
        yield "hand", wrist, fore[2], one
        yield "thumb", offset(wrist, basis, -side * 0.074, 0.03, -0.065), q, one
