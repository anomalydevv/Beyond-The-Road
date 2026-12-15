"""Saf Python CSG geometri cekirdegi: duzlem, poligon kesme, bolme, ters cevirme.

Kanonik CSG.js yaklasiminin toleransli halidir; raylib'e bagimli degildir.
Butun fonksiyonlar tuple tabanli (x, y, z) noktalarla calisir.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

Vec3 = Tuple[float, float, float]

# Kucuk sayisal tolerans (metre olceginde ~0.01 mm).
EPS = 1e-5

COPLANAR = 0
FRONT = 1
BACK = 2
SPANNING = FRONT | BACK

# Sifir alanli ucgen/kenar temizligi icin esik.
_AREA_EPS = 1e-9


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


def normalize(a: Vec3) -> Vec3:
    magnitude = length(a)
    if magnitude < 1e-12:
        return (0.0, 0.0, 0.0)
    inverse = 1.0 / magnitude
    return (a[0] * inverse, a[1] * inverse, a[2] * inverse)


def lerp(a: Vec3, b: Vec3, t: float) -> Vec3:
    return (
        a[0] + (b[0] - a[0]) * t,
        a[1] + (b[1] - a[1]) * t,
        a[2] + (b[2] - a[2]) * t,
    )


def rotate_vector(point: Vec3, rotation_deg: Sequence[float]) -> Vec3:
    """Noktayi X, sonra Y, sonra Z ekseninde derece cinsinden dondurur."""
    rx = math.radians(float(rotation_deg[0]))
    ry = math.radians(float(rotation_deg[1]))
    rz = math.radians(float(rotation_deg[2]))
    x, y, z = point
    if rx:
        cos_x, sin_x = math.cos(rx), math.sin(rx)
        y, z = y * cos_x - z * sin_x, y * sin_x + z * cos_x
    if ry:
        cos_y, sin_y = math.cos(ry), math.sin(ry)
        x, z = x * cos_y + z * sin_y, -x * sin_y + z * cos_y
    if rz:
        cos_z, sin_z = math.cos(rz), math.sin(rz)
        x, y = x * cos_z - y * sin_z, x * sin_z + y * cos_z
    return (x, y, z)


def polygon_normal(points: Sequence[Vec3]) -> Vec3:
    """Newell yontemiyle poligon duzlem normali (normalize, yon korunur)."""
    nx = ny = nz = 0.0
    count = len(points)
    for index in range(count):
        current = points[index]
        following = points[(index + 1) % count]
        nx += (current[1] - following[1]) * (current[2] + following[2])
        ny += (current[2] - following[2]) * (current[0] + following[0])
        nz += (current[0] - following[0]) * (current[1] + following[1])
    return normalize((nx, ny, nz))


def polygon_centroid(points: Sequence[Vec3]) -> Vec3:
    count = len(points)
    if not count:
        return (0.0, 0.0, 0.0)
    x = sum(point[0] for point in points) / count
    y = sum(point[1] for point in points) / count
    z = sum(point[2] for point in points) / count
    return (x, y, z)


def polygon_bounds(points: Sequence[Vec3]) -> Tuple[Vec3, Vec3]:
    if not points:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    minimum = [points[0][0], points[0][1], points[0][2]]
    maximum = list(minimum)
    for point in points[1:]:
        for axis in range(3):
            if point[axis] < minimum[axis]:
                minimum[axis] = point[axis]
            if point[axis] > maximum[axis]:
                maximum[axis] = point[axis]
    return (minimum[0], minimum[1], minimum[2]), (maximum[0], maximum[1], maximum[2])


class Plane:
    """Duzlem denklemi: dot(normal, point) - offset = 0; disari signed_distance > 0."""

    __slots__ = ("normal", "offset")

    def __init__(self, normal: Vec3, offset: float) -> None:
        magnitude = length(normal)
        if magnitude < 1e-12:
            raise ValueError("Plane normali sifir olamaz")
        inverse = 1.0 / magnitude
        self.normal = (normal[0] * inverse, normal[1] * inverse, normal[2] * inverse)
        self.offset = float(offset) * inverse

    def distance(self, point: Vec3) -> float:
        return dot(self.normal, point) - self.offset

    def flipped(self) -> "Plane":
        return Plane(neg(self.normal), -self.offset)

    @classmethod
    def from_points(cls, a: Vec3, b: Vec3, c: Vec3) -> "Plane":
        normal = normalize(cross(sub(b, a), sub(c, a)))
        return cls(normal, dot(normal, a))

    def __repr__(self) -> str:
        return "Plane(normal={0}, offset={1:.4f})".format(self.normal, self.offset)


def classify_point(plane: Plane, point: Vec3, eps: float = EPS) -> int:
    distance = plane.distance(point)
    if distance < -eps:
        return BACK
    if distance > eps:
        return FRONT
    return COPLANAR


def classify_polygon(points: Sequence[Vec3], plane: Plane, eps: float = EPS) -> int:
    kind = COPLANAR
    for point in points:
        kind |= classify_point(plane, point, eps)
    return kind


def _intersect(a: Vec3, b: Vec3, plane: Plane) -> Vec3:
    distance_a = plane.distance(a)
    distance_b = plane.distance(b)
    denominator = distance_a - distance_b
    if abs(denominator) < 1e-12:
        return a
    return lerp(a, b, distance_a / denominator)


def _near(a: Vec3, b: Vec3, eps: float) -> bool:
    return length_sq(sub(a, b)) <= eps * eps


def _collinear(a: Vec3, b: Vec3, c: Vec3) -> bool:
    area = length(cross(sub(b, a), sub(c, b)))
    return area <= _AREA_EPS


def clean_polygon(points: Sequence[Vec3], eps: float = EPS) -> List[Vec3]:
    """Tekrar eden ve dogrusal noktalari atar; 3'ten az nokta kalirsa bos doner."""
    if not points:
        return []
    result: List[Vec3] = []
    for point in points:
        if not result or not _near(point, result[-1], eps):
            result.append(point)
    while len(result) >= 2 and _near(result[0], result[-1], eps):
        result.pop()
    if len(result) < 3:
        return []
    changed = True
    while changed and len(result) >= 3:
        changed = False
        cleaned: List[Vec3] = []
        count = len(result)
        for index in range(count):
            prev = result[(index - 1) % count]
            current = result[index]
            following = result[(index + 1) % count]
            if _collinear(prev, current, following):
                changed = True
                continue
            cleaned.append(current)
        result = cleaned
        if len(result) < 3:
            return []
    return result


def split_polygon(
    points: Sequence[Vec3],
    plane: Plane,
    eps: float = EPS,
) -> Tuple[List[Vec3], List[Vec3]]:
    """Poligonu duzlemle ikiye boler: (on/outside, arka/inside).

    Tamamen duzleme denk gelen poligon her iki tarafa da kopyalanir (CSG.js).
    """
    count = len(points)
    if count < 3:
        return [], []
    types = []
    polygon_type = COPLANAR
    for point in points:
        point_type = classify_point(plane, point, eps)
        types.append(point_type)
        polygon_type |= point_type
    if polygon_type == COPLANAR:
        return list(points), list(points)
    if polygon_type == FRONT:
        return list(points), []
    if polygon_type == BACK:
        return [], list(points)
    front: List[Vec3] = []
    back: List[Vec3] = []
    for index in range(count):
        following = (index + 1) % count
        type_current = types[index]
        type_following = types[following]
        current = points[index]
        following_point = points[following]
        if type_current != BACK:
            front.append(current)
        if type_current != FRONT:
            back.append(current)
        if (type_current | type_following) == SPANNING:
            intersection = _intersect(current, following_point, plane)
            front.append(intersection)
            back.append(intersection)
    return front, back


def clip_polygon(
    points: Sequence[Vec3],
    plane: Plane,
    keep_front: bool = True,
    eps: float = EPS,
) -> List[Vec3]:
    """Sutherland-Hodgman: poligonun duzlemin bir tarafinda kalan parcasini dondurur."""
    if len(points) < 3:
        return []
    sign = 1.0 if keep_front else -1.0
    result: List[Vec3] = []
    count = len(points)
    previous = points[count - 1]
    previous_inside = sign * plane.distance(previous) >= -eps
    for index in range(count):
        current = points[index]
        inside = sign * plane.distance(current) >= -eps
        if inside:
            if not previous_inside:
                result.append(_intersect(previous, current, plane))
            result.append(current)
        elif previous_inside:
            result.append(_intersect(previous, current, plane))
        previous = current
        previous_inside = inside
    return clean_polygon(result, eps)


def flip_polygon(points: Sequence[Vec3]) -> List[Vec3]:
    """Poligon yonunu ters cevirir (normal de ters doner)."""
    return list(reversed(points))
