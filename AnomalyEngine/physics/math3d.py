"""Bagimliligi olmayan 3D vektor yardimcilari (tuple tabanli).

Tum fizik modulleri bu dosyayi kullanir; raylib'e bagimli degildir, boylece
GameCore fizik kodunu dogrudan raylib cagirmadan kullanabilir.
"""

from __future__ import annotations

import math
from typing import Tuple

Vec3 = Tuple[float, float, float]


def vec(x: float = 0.0, y: float = 0.0, z: float = 0.0) -> Vec3:
    return (float(x), float(y), float(z))


def add(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a: Vec3, b: Vec3) -> Vec3:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a: Vec3, scalar: float) -> Vec3:
    return (a[0] * scalar, a[1] * scalar, a[2] * scalar)


def neg(a: Vec3) -> Vec3:
    return (-a[0], -a[1], -a[2])


def dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec3, b: Vec3) -> Vec3:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def length_sq(a: Vec3) -> float:
    return a[0] * a[0] + a[1] * a[1] + a[2] * a[2]


def length(a: Vec3) -> float:
    return math.sqrt(length_sq(a))


def distance(a: Vec3, b: Vec3) -> float:
    return length(sub(a, b))


def normalize(a: Vec3) -> Vec3:
    magnitude = length(a)
    if magnitude < 1e-9:
        return (0.0, 0.0, 0.0)
    inverse = 1.0 / magnitude
    return (a[0] * inverse, a[1] * inverse, a[2] * inverse)


def lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def reflect(direction: Vec3, normal: Vec3) -> Vec3:
    return sub(direction, mul(normal, 2.0 * dot(direction, normal)))


def clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def almost_zero(a: Vec3, epsilon: float = 1e-6) -> bool:
    return length_sq(a) <= epsilon * epsilon


# ---------------------------------------------------------------------------
# Kuaterniyon (x, y, z, w) - pivot/rotasyon destegi
# ---------------------------------------------------------------------------

Quat = Tuple[float, float, float, float]


def quat_identity() -> Quat:
    return (0.0, 0.0, 0.0, 1.0)


def quat_normalize(q: Quat) -> Quat:
    x, y, z, w = q
    magnitude = math.sqrt(x * x + y * y + z * z + w * w)
    if magnitude < 1e-9:
        return (0.0, 0.0, 0.0, 1.0)
    inverse = 1.0 / magnitude
    return (x * inverse, y * inverse, z * inverse, w * inverse)


def quat_mul(a: Quat, b: Quat) -> Quat:
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def quat_from_axis_angle(axis: Vec3, angle_deg: float) -> Quat:
    unit = normalize(axis)
    if length_sq(unit) < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    half = math.radians(float(angle_deg)) * 0.5
    s = math.sin(half)
    return (unit[0] * s, unit[1] * s, unit[2] * s, math.cos(half))


def quat_from_euler(yaw_deg: float, pitch_deg: float, roll_deg: float = 0.0) -> Quat:
    q_yaw = quat_from_axis_angle((0.0, 1.0, 0.0), yaw_deg)
    q_pitch = quat_from_axis_angle((1.0, 0.0, 0.0), pitch_deg)
    q_roll = quat_from_axis_angle((0.0, 0.0, 1.0), roll_deg)
    return quat_normalize(quat_mul(quat_mul(q_yaw, q_pitch), q_roll))


def quat_rotate(q: Quat, v: Vec3) -> Vec3:
    x, y, z, w = quat_normalize(q)
    tx = 2.0 * (y * v[2] - z * v[1])
    ty = 2.0 * (z * v[0] - x * v[2])
    tz = 2.0 * (x * v[1] - y * v[0])
    return (
        v[0] + w * tx + (y * tz - z * ty),
        v[1] + w * ty + (z * tx - x * tz),
        v[2] + w * tz + (x * ty - y * tx),
    )


def quat_to_axis_angle(q: Quat) -> Tuple[Vec3, float]:
    x, y, z, w = quat_normalize(q)
    if w < 0.0:
        x, y, z, w = -x, -y, -z, -w
    w = -1.0 if w < -1.0 else 1.0 if w > 1.0 else w
    angle = math.degrees(2.0 * math.acos(w))
    sin_half = math.sqrt(max(0.0, 1.0 - w * w))
    if sin_half < 1e-6:
        return (1.0, 0.0, 0.0), 0.0
    return (x / sin_half, y / sin_half, z / sin_half), angle

