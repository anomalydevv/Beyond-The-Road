"""Carpisma testleri ve temas (contact) uretimi.

Desteklenen ciftler: sphere-sphere, sphere-AABB, AABB-AABB, sphere-plane,
AABB-plane. `collide` normali **a'dan b'ye** dondurur; penetrasyon her zaman
pozitiftir. Cozumleme icin a -normal, b +normal yonunde itilir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from .math3d import (
    Vec3,
    add,
    clamp,
    cross,
    dot,
    length,
    mul,
    neg,
    normalize,
    sub,
    vec,
)
from .shapes import AABB, Plane, Sphere, shape_center


@dataclass
class Contact:
    normal: Vec3
    penetration: float
    point: Vec3


@dataclass
class RayHit:
    distance: float
    point: Vec3
    normal: Vec3


def collide(a, b) -> Optional[Contact]:
    if isinstance(a, Sphere) and isinstance(b, Sphere):
        return sphere_sphere(a, b)
    if isinstance(a, AABB) and isinstance(b, AABB):
        return aabb_aabb(a, b)
    if isinstance(a, Sphere) and isinstance(b, AABB):
        return sphere_aabb(a, b)
    if isinstance(a, AABB) and isinstance(b, Sphere):
        contact = sphere_aabb(b, a)
        if contact is None:
            return None
        return Contact(neg(contact.normal), contact.penetration, contact.point)
    if isinstance(a, Sphere) and isinstance(b, Plane):
        return sphere_plane(a, b)
    if isinstance(a, Plane) and isinstance(b, Sphere):
        contact = sphere_plane(b, a)
        if contact is None:
            return None
        return Contact(neg(contact.normal), contact.penetration, contact.point)
    if isinstance(a, AABB) and isinstance(b, Plane):
        return aabb_plane(a, b)
    if isinstance(a, Plane) and isinstance(b, AABB):
        contact = aabb_plane(b, a)
        if contact is None:
            return None
        return Contact(neg(contact.normal), contact.penetration, contact.point)
    return None


def sphere_sphere(a: Sphere, b: Sphere) -> Optional[Contact]:
    delta = sub(b.center, a.center)
    distance = length(delta)
    radius_sum = a.radius + b.radius
    if distance >= radius_sum:
        return None
    if distance < 1e-9:
        normal = vec(0.0, 1.0, 0.0)
        distance = 0.0
    else:
        normal = mul(delta, 1.0 / distance)
    penetration = radius_sum - distance
    point = add(a.center, mul(normal, a.radius - penetration * 0.5))
    return Contact(normal, penetration, point)


def sphere_aabb(sphere: Sphere, box: AABB) -> Optional[Contact]:
    center = sphere.center
    closest = (
        clamp(center[0], box.minimum[0], box.maximum[0]),
        clamp(center[1], box.minimum[1], box.maximum[1]),
        clamp(center[2], box.minimum[2], box.maximum[2]),
    )
    inside = closest == center
    if not inside:
        delta = sub(closest, center)
        distance = length(delta)
        if distance >= sphere.radius:
            return None
        if distance < 1e-9:
            normal = vec(0.0, 1.0, 0.0)
            penetration = sphere.radius
        else:
            normal = mul(delta, 1.0 / distance)
            penetration = sphere.radius - distance
        return Contact(normal, penetration, closest)

    distances = (
        center[0] - box.minimum[0],
        box.maximum[0] - center[0],
        center[1] - box.minimum[1],
        box.maximum[1] - center[1],
        center[2] - box.minimum[2],
        box.maximum[2] - center[2],
    )
    index = min(range(6), key=lambda i: distances[i])
    nearest = distances[index]
    axis = index // 2
    sign = -1.0 if index % 2 == 0 else 1.0
    outward = [0.0, 0.0, 0.0]
    outward[axis] = sign
    outward = (outward[0], outward[1], outward[2])
    normal = neg(outward)
    penetration = sphere.radius + nearest
    point = add(center, mul(outward, nearest))
    return Contact(normal, penetration, point)


def aabb_aabb(a: AABB, b: AABB) -> Optional[Contact]:
    overlap_x = min(a.maximum[0], b.maximum[0]) - max(a.minimum[0], b.minimum[0])
    overlap_y = min(a.maximum[1], b.maximum[1]) - max(a.minimum[1], b.minimum[1])
    overlap_z = min(a.maximum[2], b.maximum[2]) - max(a.minimum[2], b.minimum[2])
    if overlap_x <= 0.0 or overlap_y <= 0.0 or overlap_z <= 0.0:
        return None

    center_a = shape_center(a)
    center_b = shape_center(b)
    pen_x = overlap_x
    pen_y = overlap_y
    pen_z = overlap_z
    if pen_x <= pen_y and pen_x <= pen_z:
        sign = 1.0 if center_b[0] >= center_a[0] else -1.0
        normal = (sign, 0.0, 0.0)
        penetration = pen_x
        point = (
            0.5 * (max(a.minimum[0], b.minimum[0]) + min(a.maximum[0], b.maximum[0])),
            center_a[1],
            center_a[2],
        )
    elif pen_y <= pen_z:
        sign = 1.0 if center_b[1] >= center_a[1] else -1.0
        normal = (0.0, sign, 0.0)
        penetration = pen_y
        point = (
            center_a[0],
            0.5 * (max(a.minimum[1], b.minimum[1]) + min(a.maximum[1], b.maximum[1])),
            center_a[2],
        )
    else:
        sign = 1.0 if center_b[2] >= center_a[2] else -1.0
        normal = (0.0, 0.0, sign)
        penetration = pen_z
        point = (
            center_a[0],
            center_a[1],
            0.5 * (max(a.minimum[2], b.minimum[2]) + min(a.maximum[2], b.maximum[2])),
        )
    return Contact(normal, penetration, point)


def sphere_plane(sphere: Sphere, plane: Plane) -> Optional[Contact]:
    signed = dot(plane.normal, sphere.center) - plane.offset
    if signed > sphere.radius:
        return None
    normal = neg(plane.normal)
    penetration = sphere.radius - signed
    point = sub(sphere.center, mul(plane.normal, signed))
    return Contact(normal, penetration, point)


def aabb_plane(box: AABB, plane: Plane) -> Optional[Contact]:
    corners = [
        (x, y, z)
        for x in (box.minimum[0], box.maximum[0])
        for y in (box.minimum[1], box.maximum[1])
        for z in (box.minimum[2], box.maximum[2])
    ]
    best = min(corners, key=lambda corner: dot(plane.normal, corner))
    signed = dot(plane.normal, best) - plane.offset
    if signed >= 0.0:
        return None
    return Contact(neg(plane.normal), -signed, best)


def ray_sphere(origin: Vec3, direction: Vec3, sphere: Sphere) -> Optional[RayHit]:
    direction = normalize(direction)
    oc = sub(origin, sphere.center)
    b = dot(oc, direction)
    c = dot(oc, oc) - sphere.radius * sphere.radius
    discriminant = b * b - c
    if discriminant < 0.0:
        return None
    root = math.sqrt(discriminant)
    distance = -b - root
    if distance < 0.0:
        distance = -b + root
        if distance < 0.0:
            return None
    point = add(origin, mul(direction, distance))
    normal = normalize(sub(point, sphere.center))
    return RayHit(distance, point, normal)


def ray_aabb(origin: Vec3, direction: Vec3, box: AABB) -> Optional[RayHit]:
    direction = normalize(direction)
    t_min = -float("inf")
    t_max = float("inf")
    normal_axis = 0
    normal_sign = 0.0
    for axis in range(3):
        if abs(direction[axis]) < 1e-9:
            if origin[axis] < box.minimum[axis] or origin[axis] > box.maximum[axis]:
                return None
            continue
        inverse = 1.0 / direction[axis]
        near = (box.minimum[axis] - origin[axis]) * inverse
        far = (box.maximum[axis] - origin[axis]) * inverse
        sign = -1.0
        if near > far:
            near, far = far, near
            sign = 1.0
        if near > t_min:
            t_min = near
            normal_axis = axis
            normal_sign = sign
        if far < t_max:
            t_max = far
        if t_min > t_max:
            return None
    distance = t_min
    if distance < 0.0:
        distance = t_max
        if distance < 0.0:
            return None
    point = add(origin, mul(direction, distance))
    normal = [0.0, 0.0, 0.0]
    normal[normal_axis] = normal_sign
    return RayHit(distance, point, (normal[0], normal[1], normal[2]))
