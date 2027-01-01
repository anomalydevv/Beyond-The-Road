"""Player ejection, protective reflexes and recovery, simulated by the world owner."""

from math import hypot

from . import carry, dynamics, ragdoll
from .actors import mix, pose, rider_pose
from .layout import MODELS, PROFILE, ROOF, body_point, cabin, carbox, clamp, dist, ground, hit, obstacles, rotate, seat_base
from .mesh import sub

EXPOSED_HIT = 7.5
CAR_HIT = 18.5
STAND_TIME = .78


def joints(parts):
    # Same node order as ragdoll.fallen_pose, without the enemy's loose club.
    hip = mix(parts[3][1], parts[0][1], -.31/.63)
    nodes = [hip, mix(hip, parts[0][1], .61/.94), parts[0][1]]
    for i in (4, 11):
        foot, wrist = parts[i+2][1], parts[i+5][1]
        ankle = (foot[0], foot[1], foot[2]+.042)
        nodes.extend((mix(ankle, parts[i+1][1], 2), ankle, mix(wrist, parts[i+4][1], 2), wrist))
    return nodes


def eject(w, car, severity, incoming, overturn=False):
    bike = car["model"] == "bike"
    for p in w["people"].values():
        key = p["car"] or p.get("cabin")
        if not key or w["cars"].get(key) is not car or p.get("fall") or p.get("dead"):
            continue
        exposed = bike or p["seat"] == ROOF or not p["car"]
        threshold = dynamics.BIKE_IMPACT if bike else EXPOSED_HIT if exposed else CAR_HIT
        if not overturn and severity < threshold:
            continue
        if bike:
            base = (0, 0, 0)
            parts = list(rider_pose(car, 1, 0))
        elif p["car"]:
            x, y, z = seat_base(car["model"], p["seat"])
            base = x, y-.43 if p["seat"] == ROOF else min(y-.43, cabin(car["model"])[2]-1.57), z
            parts = list(pose(sit=1, gait=0))
        else:
            x, z = rotate(p["x"]-car["x"], p["z"]-car["z"], -car["a"])
            base = x, p["y"]-car["y"], z
            parts = list(pose(duck=1, gait=0))
        # Start at the seat in its actual tilt. Never place a rider beyond a wall.
        nodes = []
        for u, v, j in joints(parts):
            x, y, z = body_point(car, base[0]+u, base[1]+v, base[2]+j)
            u, j = rotate(x-car["x"], z-car["z"], -car["a"])
            nodes.append([u, y-car["y"], j])
        # Seated poses compress the torso. Release that compression before computing
        # the previous positions so it cannot add energy to the first simulation step.
        for _ in range(4):
            ragdoll.constrain_pose(nodes)
        # If a rotating frame has already pushed a joint through the road, move
        # the whole pose out together. A per-joint correction would fling it up.
        offset = 0.
        for (u, v, j), radius in zip(nodes, ragdoll.RADII):
            dx, dz = rotate(u, j, car["a"])
            floor = ground(car["x"]+dx, car["z"]+dz, w["seed"])
            offset = max(offset, floor + radius - car["y"] - v)
        for node in nodes:
            node[1] += offset
        vx, vy, vz = incoming
        lateral, depth = rotate(vx, vz, -car["a"])
        side = -1 if base[0] < 0 or (bike and car["roll"]+car["flip"] > 0) else 1
        # Retain some incoming momentum, plus the lateral shove when hit at rest.
        lateral = .48*lateral + .24*car["side"] + side*(1.5 if bike else 2.7)
        depth = .48*depth - .20*car["speed"]
        scale = min(1., (10.5 if exposed else 8.5)/max(.01, hypot(lateral, depth)))
        lateral, depth = lateral*scale, depth*scale
        lift = clamp(vy*.28 + .05*severity, .5, 2.4)
        previous = []
        for x, y, z in nodes:
            # Higher points move ahead of the pelvis, initiating a forward roll.
            factor = 1 + clamp(y-nodes[0][1], -.7, .8)*.36
            previous.append([x-lateral*factor/60, y-lift/60, z-depth*factor/60])
        if p["seat"] == "seat_0":
            car.update(running=False, boost=False, throttle=False)
            if bike:
                # Scraping the frame dissipates energy before the next ground impulse.
                body = dynamics.Body(car)
                vx, vy, vz = body.velocity
                scale = min(1., 8 / max(.01, hypot(vx, vz)))
                body.velocity = vx * scale, min(vy, 2.), vz * scale
                if not overturn:
                    body.omega = dynamics.add(body.omega, body.axes[2], side * 1.55)
                spin = max(1., hypot(*body.omega) / 5)
                body.omega = tuple(v / spin for v in body.omega)
                body.write(True)
        carry.release(w, p)
        p.pop("target", None)
        p.pop("pour", None)
        p.update(last_car=key, car="", seat="", cabin="", sit=0., grip=0., carry=0., gait=0.,
                 drag="", drag_car=None, brake_grip=0., vy=0., wrench=False, source="",
                 hp=max(0., p.get("hp", 100.) - min(85., severity*(1.36 if bike else 1.08))),
                 fall=dict(nodes=nodes, prev=previous, x=car["x"], y=car["y"], z=car["z"],
                           a=car["a"], side=side, age=0., still=0., impact=0.))
        follow(p)


def follow(p):
    fall = p["fall"]
    x, y, z = fall["nodes"][0]
    dx, dz = rotate(x, z, fall["a"])
    p.update(x=fall["x"]+dx, y=fall["y"]+y-.48, z=fall["z"]+dz)


def vehicle_boxes(w, p):
    """Transform chassis and cabins into the falling player's coordinate system."""
    f = p["fall"]
    for key, car in w["cars"].items():
        if dist(car, p) > 7:
            continue
        if key == p["last_car"] and not f.get("clear"):
            if f["age"] < .25 or hit(p["x"], p["z"], carbox(car), .32):
                continue
            f["clear"] = True
        model = car["model"]
        width, length = MODELS[model][1:3]
        front, rear, roof = cabin(model)
        waist = PROFILE[model][2]
        axes = dynamics.frame(car["a"]-f["a"], car["pitch"]+car.get("wheelie", 0), car["roll"]+car["flip"])
        for bottom, top, depth, z in ((.15, waist, length, 0), (waist, roof, rear-front, (rear+front)*.5)):
            x, y, z = body_point(car, 0, (bottom+top)*.5, z)
            u, v = rotate(x-f["x"], z-f["z"], -f["a"])
            yield (u, y-f["y"], v), axes, (width*.46, (top-bottom)*.5, depth*.49)


def deflect(node, last, radius, box):
    center, axes, extent = box
    offset = sub(node, center)
    depth = float("inf")
    for axis, limit in zip(axes, extent):
        distance = dynamics.dot(offset, axis)
        gap = limit + radius - abs(distance)
        if gap <= 0:
            return
        if gap < depth:
            depth, normal, sign = gap, axis, 1 if distance >= 0 else -1
    # Project onto the nearest face without turning the correction into launch speed.
    incoming = dynamics.dot(sub(node, last), normal)
    node[:] = dynamics.add(node, normal, sign*depth)
    last[:] = dynamics.add(last, normal, sign*depth + sign*min(0., sign*incoming))


def advance(w, p, dt):
    fall = p["fall"]
    nodes = fall["nodes"]
    if "stand" in fall:
        return stand(w, p, dt)
    fall["age"] += dt
    x, y, z, a = (fall[k] for k in ("x", "y", "z", "a"))
    blocks = [b for b in obstacles(w, p["z"]) if
              abs(b[0]-p["x"]) + abs(b[1]-p["z"]) < 5 + b[2] + b[3]]
    vehicles = list(vehicle_boxes(w, p))
    prev = fall["prev"]
    velocity = tuple(d/dt for d in sub(nodes[0], prev[0]))
    floors = []
    for node, last, radius in zip(nodes, prev, ragdoll.RADII):
        for k in range(3):
            speed = (node[k] - last[k]) * .995
            last[k] = node[k]
            node[k] += speed
        node[1] -= 9.81*dt*dt
        u, v = rotate(node[0], node[2], a)
        floors.append(ground(x+u, z+v, w["seed"]) - y + radius)
    ragdoll.reflex(nodes, velocity, nodes[0][1]-floors[0], fall["age"], dt)
    for _ in range(5):
        ragdoll.constrain_pose(nodes)
        for node, last, floor, radius in zip(nodes, prev, floors, ragdoll.RADII):
            for box in vehicles:
                deflect(node, last, radius, box)
            node[1] = max(node[1], floor)
            if blocks:
                u, v = rotate(node[0], node[2], a)
                for box in blocks:
                    if hit(x+u, z+v, box, radius):
                        # Stop the offending joint on the near side of the obstacle.
                        node[0], node[2] = last[0], last[2]
                        break
    for node, last, floor in zip(nodes, prev, floors):
        if node[1] <= floor+.001:
            impact = (last[1]-floor)/dt
            fall["impact"] = max(fall["impact"], impact)
            last[1] = floor - max(0., impact)*dt*.12
            for k in (0, 2):
                last[k] += .28*(node[k]-last[k])
    follow(p)
    grounded = any(nodes[i][1] <= floors[i]+.015 for i in (0, 1, 2))
    fall["still"] = fall["still"] + dt if grounded and hypot(*velocity) < .85 else 0.
    resting = hypot(*velocity) < 1.5 or any(n[1] <= h+.02 for n, h in zip(nodes, floors))
    if fall["still"] > .32 or (resting and fall["age"] > 3.6):
        p["hp"] = max(0, p["hp"] - clamp((fall["impact"]-3)*2.1, 0, 24))
        if not p["hp"]:
            p.pop("fall")
            return
        fall.pop("prev")
        fall.update(stand=0., spot=foothold(w, p), start=[list(node) for node in nodes])


def foothold(w, p):
    from .sim import blocked, landing

    if blocked(w, p["x"], p["z"]):
        spot = landing(w, p, p, nearby=True)
        if spot:
            return spot
    return p["x"], ground(p["x"], p["z"], w["seed"]), p["z"]


def stand(w, p, dt):
    fall = p["fall"]
    t = fall["stand"] = min(1, fall["stand"] + dt/STAND_TIME)
    x, y, z = fall["spot"]
    u, v = rotate(x-fall["x"], z-fall["z"], -fall["a"])
    # Push up into a crouch before straightening the legs.
    push = min(1., t/.58)
    push = push*push*(3-2*push)
    duck = clamp((1-t)/.52, 0., 1.)
    target = joints(list(pose(duck=duck, gait=0)))
    for i, (dx, dy, dz) in enumerate(target):
        goal = u+dx, y-fall["y"]+dy, v+dz
        fall["nodes"][i] = list(mix(fall["start"][i], goal, push))
    for _ in range(3):
        ragdoll.constrain_pose(fall["nodes"])
    for node, radius in zip(fall["nodes"], ragdoll.RADII):
        node[1] = max(node[1], y-fall["y"]+radius)
    follow(p)
    if t >= 1:
        # A skidding wreck can move over the original spot during the push-up.
        x, y, z = foothold(w, p)
        p.pop("fall")
        p.update(x=x, y=y, z=z, height=1.65, msg="Tekrar ayaktasın", timer=1.6)
