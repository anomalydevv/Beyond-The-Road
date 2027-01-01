"""Chassis motion away from tyre grip. Metres, kg, seconds, world-space impulses."""

from functools import lru_cache
from math import atan2, cos, hypot, sin

from .layout import MODELS, bike_transform, cabin, ground, rotate
from .mesh import cross, sub, unit

BIKE_IMPACT = 10.5
BIKE_TIP = 1.05
UP = (0, 1, 0)
ZERO = (0, 0, 0)


def dot(a, b):
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def add(a, b, scale=1):
    return a[0]+b[0]*scale, a[1]+b[1]*scale, a[2]+b[2]*scale


def frame(yaw, pitch, roll):
    # Columns of the same rotation used by layout.body_point and render.matrix.
    c, s = cos(yaw), sin(yaw)
    h, j = cos(pitch), sin(pitch)
    u, v = cos(roll), sin(roll)
    return ((c*u-s*j*v, h*v, s*u+c*j*v),
            (-c*v-s*j*u, h*u, -s*v+c*j*u),
            (-s*h, -j, c*h))


@lru_cache(maxsize=None)
def shape(model):
    width, length, mass = MODELS[model][1:4]
    front, rear, roof = cabin(model)
    height = roof + .05
    # Engines, chassis rails and axles concentrate the mass below the window line.
    hub = height * (.48 if model == "bike" else .39)
    inverse = tuple(12 / (mass * d) for d in (
        length**2 + height**2, length**2 + width**2, width**2 + height**2
    ))
    if model == "bike":
        points = [(0, 0, z) for z in (-.717, .717)]
        points += [(i * .31, y, z) for i in (-1, 1) for y, z in
                   ((.22, -.2), (.44, .5), (1.09, -.49), (.91, .75))]
    else:
        points = [(i*width*.45, 0, j*length*.315) for i in (-1, 1) for j in (-1, 1)]
        for sign in (-1, 1):
            points.extend((sign*width*.49, .32, j*length*.49) for j in (-1, 1))
            points.extend((sign*width*.5, height*.55, j*length*.38) for j in (-1, 1))
            points.extend((sign*width*.41, height, z) for z in (front+.33, rear-.14))
    return hub, inverse, [(x, y-hub, z) for x, y, z in points]


class Body:
    def __init__(self, car):
        self.car = car
        self.mass = MODELS[car["model"]][3]
        self.hub, self.inverse, self.points = shape(car["model"])
        x, y, z, a = car["x"], car["y"], car["z"], car["a"]
        pitch, roll = car["pitch"], car["roll"] + car["flip"]
        if car["model"] == "bike":
            x, y, z, a, pitch, roll = bike_transform(car)
        self.axes = frame(a, pitch, roll)
        self.center = add((x, y, z), self.axes[1], self.hub)
        vx, vz = rotate(car["side"], -car["speed"], a)
        self.velocity = vx, car["rise"], vz
        self.omega = car.get("motion", {}).get("omega", ZERO)

    def point_velocity(self, arm):
        return add(self.velocity, cross(self.omega, arm))

    def angular_response(self, torque):
        result = ZERO
        for axis, inverse in zip(self.axes, self.inverse):
            result = add(result, axis, dot(axis, torque)*inverse)
        return result

    def compliance(self, arm, direction):
        torque = cross(arm, direction)
        return 1/self.mass + dot(torque, self.angular_response(torque))

    def impulse(self, arm, direction, amount):
        self.velocity = add(self.velocity, direction, amount/self.mass)
        self.omega = add(self.omega, self.angular_response(cross(arm, direction)), amount)

    def advance(self, dt):
        self.velocity = add(self.velocity, UP, -9.81*dt)
        self.center = add(self.center, self.velocity, dt)
        rate = hypot(*self.omega)
        if rate > 1e-7:
            # Rotate about the angular velocity vector, even through a vertical nose dive.
            axis = unit(self.omega)
            s, c = sin(rate*dt), cos(rate*dt)
            self.axes = tuple(add(add(add(ZERO, v, c), cross(axis, v), s),
                                  axis, dot(axis, v)*(1-c)) for v in self.axes)

    def land(self, seed):
        right, up, back = self.axes
        contacts = []
        x, y, z = self.center
        for local in self.points:
            i, j, k = local
            arm = add(add(add(ZERO, right, i), up, j), back, k)
            u, v = x + arm[0], z + arm[2]
            depth = ground(u, v, seed) - y - arm[1]
            if depth >= -.002:
                contacts.append((depth, arm, local))
        if not contacts:
            return None
        contacts.sort(reverse=True)
        self.center = add(self.center, UP, max(0, contacts[0][0]))
        # A local terrain normal keeps the friction impulse tangent to the road.
        normal = unit((ground(x-.25,z,seed)-ground(x+.25,z,seed), .5,
                       ground(x,z-.25,seed)-ground(x,z+.25,seed)))
        peak = 0, ZERO
        for iteration in range(3):
            for _, arm, local in contacts:
                closing = -dot(self.point_velocity(arm), normal)
                if closing <= 0:
                    continue
                if closing > peak[0]:
                    peak = closing, local
                bounce = (.04 if self.car["model"] == "bike" else .18) if closing > 1.5 and not iteration else 0
                force = (1+bounce)*closing/self.compliance(arm, normal)
                self.impulse(arm, normal, force)
                velocity = self.point_velocity(arm)
                slip = add(velocity, normal, -dot(velocity, normal))
                tangent = unit(slip)
                friction = min(force*.62, hypot(*slip)/self.compliance(arm, tangent))
                self.impulse(arm, tangent, -friction)
        return peak

    def write(self, free, quiet=0):
        car = self.car
        vx, vy, vz = self.velocity
        if free:
            right, up, back = self.axes
            x, y, z = add(self.center, up, -self.hub)
            roll = atan2(right[1], up[1])
            tipped = abs(roll) > (BIKE_TIP if car["model"] == "bike" else .8)
            car.update(x=x, y=y, z=z, a=atan2(-back[0], back[2]),
                       pitch=atan2(-back[1], hypot(back[0], back[2])),
                       flip=roll if tipped else 0., roll=0. if tipped else roll, travel=[0.]*4,
                       motion={"omega": list(self.omega), "quiet": quiet})
            if car["model"] == "bike":
                car.update(wheelie=0., lift_rate=0., lift_input=0., bank=0.)
            if up[1] < .68:
                car.update(running=False, boost=False, rpm=0.)
        side, backward = rotate(vx, vz, -car["a"])
        car.update(speed=-backward, side=side, rise=vy)


def advance(car, dt, seed):
    body = Body(car)
    quiet = car["motion"]["quiet"]
    peak = None
    for _ in range(2):
        body.advance(dt/2)
        hit = body.land(seed)
        if hit and (not peak or hit[0] > peak[0]):
            peak = hit
    vx, vy, vz = body.velocity
    rate = hypot(*body.omega)
    upright = body.axes[1][1] > .95
    still = peak and abs(vy) < .28 and rate < .39
    quiet = quiet + dt if still and (upright or hypot(vx, vz) < .32) else 0
    if quiet >= .28:
        body.omega = ZERO
        if not upright:
            body.velocity = ZERO
    body.write(True, quiet)
    car["km"] += hypot(vx, vz)*dt/1000
    if quiet >= .28:
        if upright:
            car.pop("motion")
            car["rise"] = 0.
        else:
            car["motion"]["asleep"] = True
    return peak


def overlap(first, second, travel=(0, 0)):
    """Separating axes of two oriented footprints. Normal points toward the first."""
    x, z, w, l, a = first
    u, v, width, length, b = second
    dx, dz = x-u, z-v
    if abs(dx)+abs(dz) > (w+l+width+length)*.5:
        return None
    ca, sa, cb, sb = cos(a), sin(a), cos(b), sin(b)
    c, s = abs(ca*cb + sa*sb), abs(ca*sb - sa*cb)
    best, last_entry = float("inf"), 0
    for nx, nz, ra, rb, ta, tb in (
        (ca, sa, w, width*c+length*s, l, width*s+length*c),
        (-sa, ca, l, width*s+length*c, w, width*c+length*s),
        (cb, sb, w*c+l*s, width, w*s+l*c, length),
        (-sb, cb, w*s+l*c, length, w*c+l*s, width),
    ):
        distance = dx*nx + dz*nz
        depth = (ra+rb)*.5 - abs(distance)
        if depth <= 0:
            return None
        # After a long step the shallowest penetration may be through the *side*
        # of a thin obstacle. Use the last axis entered along the approach instead.
        shift = travel[0]*nx + travel[1]*nz
        start = distance - shift
        entry = (abs(start) - (ra+rb)*.5) / abs(shift) if shift else -1
        if entry > last_entry or (not last_entry and depth < best):
            if entry > 0:
                last_entry = entry
                depth = (ra+rb)*.5 - (distance if start > 0 else -distance)
                distance = start
            best = depth
            if distance < 0:
                nx, nz = -nx, -nz
            # Centre of the overlapping face, not the centres of both vehicles.
            offset = dx*nz - dz*nx
            t = (max(-ta*.5, offset-tb*.5) + min(ta*.5, offset+tb*.5))*.5
            d = (depth-ra)*.5
            result = depth, (nx, 0, nz), (x+nx*d-nz*t, z+nz*d+nx*t)
    return result


def vertical_overlap(first, second):
    def span(car):
        body = Body(car)
        heights = [body.center[1] + sum(v*axis[1] for v, axis in zip(point, body.axes))
                   for point in body.points]
        return min(heights), max(heights)

    low, high = span(first)
    bottom, top = span(second)
    return low < top and bottom < high


def collide(car, other, contact):
    depth, normal, (x, z) = contact
    a = Body(car)
    b = Body(other) if other else None
    share = b.mass/(a.mass+b.mass) if b else 1
    # Low bumpers catch below the centre of mass. The lever arm determines the rotation.
    y = a.center[1] - a.hub*.61
    if b:
        y = max(y, b.center[1] - b.hub*.61)
    arm = sub((x, y, z), a.center)
    relative = a.point_velocity(arm)
    if b:
        opposite = sub((x, y, z), b.center)
        relative = sub(relative, b.point_velocity(opposite))
    closing = max(0, -dot(relative, normal))
    free_a = bool(car.get("motion") or closing*share > (BIKE_IMPACT if car["model"] == "bike" else 7) and not car.get("trailer"))
    free_b = b and (other.get("motion") or closing*(1-share) > (BIKE_IMPACT if other["model"] == "bike" else 7) and not other.get("trailer"))
    inverse = a.compliance(arm, normal) if free_a else 1/a.mass
    if b:
        inverse += b.compliance(opposite, normal) if free_b else 1/b.mass
    impulse = 1.14*closing/inverse
    for body, lever, fraction, free, sign in (
        (a, arm, share, free_a, 1),
        (b, opposite if b else ZERO, 1-share, free_b, -1),
    ):
        if not body:
            continue
        body.impulse(lever, normal, sign*impulse)
        body.write(free)
        body.car["x"] += normal[0]*sign*fraction*(depth+.001)
        body.car["z"] += normal[2]*sign*fraction*(depth+.001)
    return closing*share, closing*(1-share)
