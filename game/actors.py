"""Shared Blender and runtime poses. Local +Y points up, forward is -Z."""

import json
from array import array
from math import cos, hypot, pi, sin
from pathlib import Path

from .mesh import Geo, color, sub, unit

SEGMENTS = json.loads((Path(__file__).resolve().parents[1] / "assets" / "mannequin.json").read_text("utf8"))
IDENTITY = (0, 0, 0, 1)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def bone(name, start, end, length, thickness=1):
    delta = sub(start, end)
    x, y, z = unit(delta)
    rotation = unit((z, 0, -x, 1 + y)) if y > -0.99999 else (1, 0, 0, 0)
    # Keep rounded caps inside the wrist even at full extension.
    cap = 0.082 if name == "arm" else 0.108
    scale = (hypot(*delta) + 1.65 * cap * thickness) / (length + 2 * cap)
    return name, mix(start, end, 0.5), rotation, (thickness, scale, thickness)


def pose(
    sit=0,
    phase=0,
    carry=0,
    duck=0,
    first=False,
    target=None,
    grip=0,
    spread=0,
    gait=1,
    breath=0,
    hand_side=0,
    wheel=None,
    weapon=None,
    pov=False,
):
    stride = sin(pi * phase / 6) * gait * (1 - sit)
    duck *= 1 - sit
    sway = 0.031 * stride
    hip = 0.48 + 0.025 * stride**2 - 0.18 * duck + 0.09 * sit
    lean = -0.46 * duck - 0.09 * carry - 0.08 * sit
    tilt = (sin(lean / 2), 0, 0, cos(lean / 2))
    height = 1 - 0.31 * duck - 0.27 * sit + 0.006 * breath

    def spine(h):
        return sway, hip + h * height * cos(lean), h * height * sin(lean)

    if not first:
        head = spine(0.94)
        size = 1 - 0.21 * sit - 0.12 * duck
        yield "head", head, IDENTITY, (size,) * 3
        for side in (-1, 1):
            eye = (sway + side * 0.111 * size, head[1] - 0.018, head[2] - 0.301 * size)
            yield "eye", eye, IDENTITY, (size,) * 3
        yield "body", spine(0.31), tilt, (1 - 0.16 * sit, height, 1 - 0.1 * sit)

    for side in (-1, 1):
        x = side * 0.165
        swing = side * stride
        lift = max(0, side * cos(pi * phase / 6)) * abs(gait) * (1 - sit)
        ankle = (x, 0.105 + 0.105 * lift + 0.19 * sit, -0.245 * swing - 0.26 * sit)
        thigh = (x + sway, hip + 0.04, 0)
        knee = mix(thigh, ankle, 0.5)
        knee = (x, knee[1] + 0.12 * sit, knee[2] - 0.012 - 0.12 * duck - 0.15 * sit - 0.09 * lift)
        yield bone("leg", thigh, knee, 0.21)
        yield bone("leg", knee, ankle, 0.21)
        yield "foot", (x, ankle[1], ankle[2] - 0.042), IDENTITY, (1, 1, 1)

        sx, sy, sz = spine(0.61)
        shoulder = (sx + side * (0.248 - 0.05 * sit), sy, sz)
        wrist = (
            side * 0.413,
            sy - 0.63 + 0.12 * swing**2,
            sz + 0.32 * swing - 0.055,
        )
        resting = (side * 0.164, 0.69, -0.29)
        if wheel:
            depth, angle = wheel
            dy = side * 0.173 * sin(angle)
            resting = (side * 0.173 * cos(angle), 0.894 + dy * cos(0.316), depth - dy * sin(0.316))
        wrist = mix(wrist, resting, sit)
        wrist = mix(wrist, (side * 0.96, sy + 0.026, 0), spread)
        weight = 0
        if weapon and target:
            slot, angle = weapon
            h, d = (-0.086, 0.035) if side > 0 else ((-0.085, 0.008) if slot == "pistol" else (-0.068, -0.3))
            wrist = mix(
                wrist,
                (
                    target[0] + side * 0.033,
                    target[1] + h * cos(angle) - d * sin(angle),
                    target[2] + h * sin(angle) + d * cos(angle),
                ),
                carry,
            )
            weight = carry
        elif carry:
            goal = target or (0, 1.05, -0.78)
            weight = carry
            wrist = mix(wrist, (goal[0] + side * 0.115, goal[1] - 0.055, goal[2] + 0.07), weight)
        elif target and side == (hand_side or (-1 if target[0] < 0 else 1)):
            weight = grip
            wrist = mix(wrist, target, weight)
        # An extended reach moves the object, not the length of the arms.
        distance = hypot(*sub(wrist, shoulder))
        if carry and distance > 0.78:
            wrist = mix(shoulder, wrist, 0.78 / distance)
        mid = mix(shoulder, wrist, 0.5)
        bend = (1 - spread) * (0.045 + 0.11 * sit + 0.13 * weight)
        elbow = (mid[0] + side * bend * 0.36, mid[1] - bend, mid[2] + 0.066 * (1 - spread))
        if pov and wheel:
            # Keep the elbow below the camera near plane when looking at the wheel.
            elbow = (side * 0.31, 0.52, 0.17)
            shoulder = mix(wrist, elbow, 2)
        thin = max(0.57, min(1, (0.74 / max(0.1, hypot(*sub(wrist, shoulder)))) ** 0.38))
        yield bone("arm", shoulder, elbow, 0.34, thin)
        fore = bone("arm", elbow, wrist, 0.34, thin)
        yield fore
        yield "hand", wrist, fore[2], (1, 1, 1)
        thumb = (wrist[0] - side * 0.074, wrist[1] - 0.046 + weight * 0.077, wrist[2] - 0.065)
        yield "thumb", thumb, IDENTITY, (1, 1, 1)


def rider_pose(car, mount, breath):
    """Use the existing skin weights. Swing the right leg over, then tuck at speed."""
    tuck = min(1, abs(car["speed"]) / 33)
    lean = -0.31 - 0.32 * tuck + 0.16 * car.get("wheelie", 0)
    swing = sin(pi * mount)
    hip_x = -0.42 * (1 - mount)
    hip_y = 0.934 + 0.10 * swing
    hip_z = 0.208 + 0.028 * tuck
    shift = 0.13 * car["roll"]
    height = 0.73 + 0.006 * breath
    angle = (sin(lean / 2), 0, 0, cos(lean / 2))

    def spine(k):
        return hip_x + shift*k, hip_y + k*height*cos(lean), hip_z + k*height*sin(lean)

    head = spine(0.94)
    yield "head", head, IDENTITY, (0.75,) * 3
    for side in (-1, 1):
        yield "eye", (head[0]+side*.083, head[1]-.01, head[2]-.226), IDENTITY, (.75,) * 3
    yield "body", spine(0.31), angle, (.83, height, .89)
    for side in (-1, 1):
        hip = hip_x + side*.136, hip_y+.015, hip_z
        foot_down = max(1 - mount, max(0, 1 - abs(car["speed"])/2.3) if side == -1 else 0)
        ankle = mix((side*.274,.414,.255), (-.447,.109,.286), foot_down)
        knee = mix((side*.261 + shift*.35,.653,-.087), (-.46,.529,.095), foot_down)
        if side == 1:
            ankle = (ankle[0], ankle[1]+.87*swing, ankle[2]+.52*swing)
            knee = (knee[0], knee[1]+.49*swing, knee[2]+.45*swing)
        yield bone("leg", hip, knee, .21, .91)
        yield bone("leg", knee, ankle, .21, .89)
        yield "foot", (ankle[0],ankle[1],ankle[2]-.051), IDENTITY, (.84,.84,.91)
        x,y,z = spine(.61)
        shoulder = x + side*.201, y, z
        turn = car["turn"]
        wrist = (side*.29*cos(turn) - .047*sin(turn), .982, -.445 + side*.29*sin(turn) + .047*cos(turn))
        mid = mix(shoulder, wrist, .5)
        elbow = mid[0]+side*.114, mid[1]-.13-.06*tuck, mid[2]+.104
        yield bone("arm", shoulder, elbow, .34, .9)
        fore = bone("arm", elbow, wrist, .34, .91)
        yield fore
        yield "hand", wrist, fore[2], (.9,)*3
        yield "thumb", (wrist[0]-side*.055, wrist[1]-.045, wrist[2]-.039), IDENTITY, (.86,)*3


def axes(q):
    x, y, z, w = q
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


def palette(parts):
    # Three rows of each transformation, relative to Blender's T pose.
    rows = []
    for (_, rest, q0, s0), (_, pos, q, s) in zip(pose(spread=1, gait=0), parts, strict=True):
        ref = axes(q0)
        for r, b in zip(axes(q), pos):
            u, v, w = (x * a / d for x, a, d in zip(r, s, s0))
            x, y, z = (u * i + v * j + w * k for i, j, k in ref)
            rows.append((x, y, z, b - x * rest[0] - y * rest[1] - z * rest[2]))
    return rows


def surface(first):
    points, normals, indices, weights = SEGMENTS["skin"]
    if first:
        indices = [
            i
            for tri in zip(*[iter(indices)] * 3)
            if all(weights[k][0] in (7, 8, 9, 14, 15, 16) for k in tri)
            for i in tri
        ]
    return points, normals, indices, weights


def skin(first, enemy=False, champion=False):
    points, normals, indices, weights = surface(first)
    g = Geo()
    g.uv = array("f")
    for k in indices:
        x, y, z = points[k]
        if champion:
            # Broaden shoulders and taper the torso towards the waist.
            bulk = max(0, 1 - abs(y - 1.02) / 0.34)
            arm = 0.48 * max(0, 1 - abs(abs(x) - 0.52) / 0.43)
            if abs(x) < 0.28 and z < 0:
                chest = max(0, 1 - ((abs(x) - 0.13) / 0.14) ** 2 - ((y - 1.01) / 0.115) ** 2)
                z -= chest * 0.08
            x *= 1 + 0.42 * bulk * min(1, (1.07 - abs(x)) * 2)
            if y < 0.6:
                x *= 1.16
            z *= 1 + 0.28 * bulk + arm
            y += (y - 1.09) * arm
        g.v.extend((x, y, z))
        g.n.extend(normals[k])
        i, j, t = weights[k]
        if first and j == 3:
            t = 0
        g.uv.extend((i * 32 + j, t))
    g.c.extend(bytes(color(0xD6A165 if champion else 0x829572 if enemy else 0xFFFFFF, 230)) * len(indices))
    return g


def segment(name):
    points, normals, indices = SEGMENTS[name]
    g = Geo()
    for k in indices:
        g.v.extend(points[k])
        g.n.extend(normals[k])
    g.c.extend(bytes(color(0x101018, 231)) * len(indices))
    return g


def person(seated, phase=0, carry=False, duck=False, first=False):
    parts = list(pose(seated, phase, carry, duck, gait=float(bool(phase))))
    rows = palette(parts)
    points, normals, indices, weights = surface(first)
    g = Geo()
    verts = []
    ns = []
    for (x, y, z), (a, b, c), (i, j, t) in zip(points, normals, weights):
        transform = [mix(rows[i * 3 + k], rows[j * 3 + k], t) for k in range(3)]
        verts.append(tuple(x * u + y * v + z * w + d for u, v, w, d in transform))
        ns.append(unit(tuple(a * u + b * v + c * w for u, v, w, d in transform)))
    for k in indices:
        g.v.extend(verts[k])
        g.n.extend(ns[k])
    g.c.extend(bytes(color(0xFFFFFF)) * len(indices))
    if not first:
        eye = segment("eye")
        for _, pos, _, scale in parts[1:3]:
            g.v.extend(v * scale[i % 3] + pos[i % 3] for i, v in enumerate(eye.v))
            g.n.extend(eye.n)
            g.c.extend(bytes(color(0x101018)) * (len(eye.v) // 3))
    return g
