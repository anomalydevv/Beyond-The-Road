"""Shared Blender and runtime poses. Local +Y points up, forward is -Z."""

import json
from array import array
from bisect import bisect_right
from functools import lru_cache
from math import cos, hypot, pi, sin, sqrt
from pathlib import Path

from .mesh import Geo, color, cross, sub, unit

SEGMENTS = json.loads((Path(__file__).resolve().parents[1] / "assets" / "mannequin.json").read_text("utf8"))
IDENTITY = (0, 0, 0, 1)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def bone(name, start, end, length, thickness=1):
    delta = sub(start, end)
    x, y, z = unit(delta)
    rotation = unit((z, 0, -x, 1 + y)) if y > -0.99999 else (1, 0, 0, 0)
    scale = max(.01, hypot(*delta) / length)
    if name == "leg":
        cap = .108
        scale = (hypot(*delta) + 1.65 * cap * thickness) / (length + 2 * cap)
    return name, mix(start, end, 0.5), rotation, (thickness, scale, thickness)


def reach(shoulder, target, limit=.735):
    length = hypot(*sub(target, shoulder))
    return target if length <= limit else mix(shoulder, target, limit / length)


def weapon_grip(slot, side, angle):
    if side > 0:
        h, d = -.098, .041
    elif slot == "pistol":
        h, d = -.093, .003
    else:
        h, d = -.071, -.226
    return side*.033, h*cos(angle) - d*sin(angle), h*sin(angle) + d*cos(angle)


def arm(shoulder, wrist, side, pole, size=1., spread=0.):
    """Solve two links in the plane through the desired hand and the elbow guide."""
    delta = sub(wrist, shoulder)
    distance = hypot(*delta)
    if distance < .05:
        wrist = shoulder[0], shoulder[1] - .05, shoulder[2]
        delta = sub(wrist, shoulder)
        distance = .05
    axis = unit(delta)
    normal = cross(axis, pole)
    if hypot(*normal) < .05:
        normal = cross(axis, (0, 0, 1))
    bend = unit(cross(normal, axis))
    height = sqrt(max(0., (.35*size)**2 - (.5*distance)**2)) * (1-spread)
    elbow = tuple(m + height*d for m, d in zip(mix(shoulder, wrist, .5), bend))
    yield bone("arm", shoulder, elbow, .34, size)
    fore = bone("arm", elbow, wrist, .34, size)
    yield fore
    yield "hand", wrist, fore[2], (size,)*3
    thumb = tuple(h - size*(side*.062*x + .05*z) for h, (x, _, z) in zip(wrist, axes(fore[2])))
    yield "thumb", thumb, fore[2], (size,)*3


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

    aiming = carry if weapon and target else 0
    if not first:
        head = spine(0.94)
        head = (head[0] - .05*aiming, head[1], head[2] + .062*aiming)
        size = 1 - 0.21 * sit - 0.12 * duck
        yield "head", head, tilt, (size,) * 3
        for side in (-1, 1):
            eye = (head[0] + side * 0.111 * size, head[1] - 0.018, head[2] - 0.301 * size)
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
        if aiming:
            # Bring the support shoulder forward, leaving room for the stock.
            shoulder = (shoulder[0] + .035*aiming, sy + .026*aiming,
                        sz - (.115 if side < 0 else .018)*aiming)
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
            offset = weapon_grip(slot, side, angle)
            wrist = mix(wrist, tuple(a+b for a, b in zip(target, offset)), carry)
            weight = carry
        elif carry:
            goal = target or (0, 1.05, -0.78)
            weight = carry
            wrist = mix(wrist, (goal[0] + side * 0.115, goal[1] - 0.055, goal[2] + 0.07), weight)
        elif target and side == (hand_side or (-1 if target[0] < 0 else 1)):
            weight = grip
            wrist = mix(wrist, target, weight)
        wrist = reach(shoulder, wrist)
        pole = (side*(.38 + .23*weight), -.48 - .62*weight - .34*sit, .82)
        if pov and wheel:
            pole = (side*.41, -1.45, .54)
        yield from arm(shoulder, wrist, side, pole, 1 - .065*sit, spread)


def rider_pose(car, mount, breath):
    """Swing the right leg over, then tuck at speed with both hands on the bars."""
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
    yield "head", head, angle, (0.75,) * 3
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
        shoulder = x + side*.216, y, z
        turn = car["turn"]
        wrist = (side*.29*cos(turn) - .047*sin(turn), .982, -.445 + side*.29*sin(turn) + .047*cos(turn))
        wrist = reach(shoulder, wrist, .69)
        yield from arm(shoulder, wrist, side, (side*.67, -.95, .58 + .35*tuck), .91)


def axes(q):
    x, y, z, w = q
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)),
        (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)),
        (2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)),
    )


@lru_cache(maxsize=1)
def reference_pose():
    return tuple(pose(spread=1, gait=0))


def palette(parts):
    # Three rows of each transformation, relative to Blender's T pose.
    rows = []
    for (_, rest, q0, s0), (_, pos, q, s) in zip(reference_pose(), parts, strict=True):
        ref = axes(q0)
        for r, b in zip(axes(q), pos):
            u, v, w = (x * a / d for x, a, d in zip(r, s, s0))
            x, y, z = (u * i + v * j + w * k for i, j, k in ref)
            rows.append((x, y, z, b - x * rest[0] - y * rest[1] - z * rest[2]))
    return rows


# Cross-sections of the original fused Blender mesh, measured along each outstretched arm.
SECTIONS = (.248, .27, .29, .31, .332, .355, .382, .415, .46, .50,
            .54, .574, .604, .634, .668, .708, .748, .82, .96)
BONE_ROWS = 3 * (18 + 2*len(SECTIONS)) + 1
ARMS = (7, 8, 9, 14, 15, 16)


def arm_path(start, outward, shoulder, elbow, hand):
    """Round both turns, retaining the actual wrist position and the torso tangent."""
    guide = tuple(x + .16*u for x, u in zip(start, outward))
    upper = tuple(x + .058*u for x, u in zip(mix(shoulder, elbow, .64), outward))
    for x in SECTIONS:
        if x <= .46:
            t = (x-.248)/.356
            a, b, c = mix(start, guide, t), mix(guide, upper, t), mix(upper, elbow, t)
            last = mix(mix(a, b, t), mix(b, c, t), t)
            yield last
        elif x < .748:
            t = (x-.46)/.288
            wrist_side = mix(elbow, hand, .144/.356)
            yield mix(mix(last, elbow, t), mix(elbow, wrist_side, t), t)
        else:
            yield mix(elbow, hand, (x-.604)/.356)


def soft_palette(parts):
    """Carry a transverse frame along each arm so a bend never twists the skin shut."""
    rows = palette(parts)
    for side, index in ((-1, 7), (1, 14)):
        hand = parts[index+2][1]
        elbow = mix(hand, parts[index+1][1], 2)
        shoulder = mix(elbow, parts[index][1], 2)
        body = rows[9:12]
        start = tuple(x*side*.248+y*1.09+d for x, y, z, d in body)
        right = unit(tuple(row[0] for row in body))
        up = unit(tuple(row[1] for row in body))
        outward = tuple(v*side for v in right)
        path = list(arm_path(start, outward, shoulder, elbow, hand))
        for k, (x, center) in enumerate(zip(SECTIONS, path)):
            if not k:
                rows.extend(body)
                continue
            delta = sub(path[min(k+1, len(path)-1)], path[k-1])
            if hypot(*delta) < .0001:
                rows.extend(rows[-3:])
                continue
            tangent = unit(tuple(side*v for v in delta))
            # Parallel transport. Only bend the frame, never inherit an arbitrary
            # twist from a bone's rest rotation when the elbow changes direction.
            turn = sum(a*b for a, b in zip(right, tangent))
            if turn > -.999:
                factor = sum(a*b for a, b in zip(up, tangent))/(1+turn)
                up = unit(tuple(a-factor*(b+c) for a, b, c in zip(up, right, tangent)))
            right = tangent
            back = cross(right, up)
            size = parts[index][3][0]
            y = 1.09 + (x-.248)*.026/.712
            for v, a, b, c in zip(center, right, up, back):
                rows.append((a, b*size, c*size, v-a*side*x-b*size*y))
    return rows


def smooth(x):
    t = min(1., max(0., x))
    return t*t*(3-2*t)


def skin_weight(point, original):
    x, y, z = point
    u = abs(x)
    if u < .35 and y > 1.08:
        # The neck rolls into the shoulders. Fade to the head over a wider band
        # at the centre, without pulling the top of either sleeve up with it.
        edge = smooth((u-.17)/.078)
        neck = smooth((y-1.08-.101*edge)/(.15-.055*edge))
        if neck or u <= .248:
            return 3, 0, neck
    if u <= .248 or y < .9:
        return original
    # Leave the chest and armpit anchored. The sleeve blends out radially,
    # so near neighbours on either side of the crease move together.
    influence = smooth((.142-hypot(y-1.09, z))/.058)*smooth((1.181-y)/.025)
    influence += (1-influence)*smooth((u-.264)/.087)*smooth((y-.95)/.064)
    if not influence:
        return 3, 3, 0.
    distance = .248 + influence*(u-.248)
    section = min(len(SECTIONS)-2, bisect_right(SECTIONS, distance)-1)
    lo, hi = SECTIONS[section:section+2]
    arm = (7 if x < 0 else 14) + (u > .604) + (u > .88)
    return arm, section, min(1., (distance-lo)/(hi-lo))


def binding(weight):
    arm, section, t = weight
    if arm not in ARMS:
        return weight
    index = 18 + (len(SECTIONS) if arm >= 14 else 0) + section
    return index, index+1, t


@lru_cache(maxsize=2)
def surface(first):
    """Keep the connected skin. Refine only triangles that span a bending zone."""
    original, directions, faces, weights = SEGMENTS["skin"]
    points, normals = list(original), list(directions)
    weights = [skin_weight(p, w) for p, w in zip(original, weights)]
    indices, splits = [], {}

    # Bisect in a fixed, one-dimensional parameter. Adjacent triangles share
    # each new vertex, even along the boundary of the stationary torso.
    span = [max(0., abs(x)-.248) if w[0] in ARMS else 0.
            for (x, _, _), w in zip(points, weights)]

    def triangle(a, b, c):
        edges = ((a, b, c), (b, c, a), (c, a, b))
        length, i, j, k = max((abs(span[i]-span[j]), i, j, k) for i, j, k in edges)
        if length <= .032:
            if not first or all(weights[v][0] in ARMS and abs(points[v][0]) > .33 for v in (a, b, c)):
                indices.extend((a, b, c))
            return
        edge = min(i, j), max(i, j)
        if edge not in splits:
            splits[edge] = len(points)
            p = mix(points[i], points[j], .5)
            points.append(p)
            normals.append(unit(mix(normals[i], normals[j], .5)))
            span.append((span[i]+span[j])*.5)
            weights.append(skin_weight(p, (3, 3, 0.)))
        mid = splits[edge]
        triangle(i, mid, k)
        triangle(mid, j, k)

    for a, b, c in zip(*[iter(faces)] * 3):
        triangle(a, b, c)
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
        i, j, t = binding(weights[k])
        g.uv.extend((i * 64 + j, t))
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
    rows = soft_palette(parts)
    points, normals, indices, weights = surface(first)
    g = Geo()
    verts = []
    ns = []
    for (x, y, z), (a, b, c), weight in zip(points, normals, weights):
        i, j, t = binding(weight)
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
