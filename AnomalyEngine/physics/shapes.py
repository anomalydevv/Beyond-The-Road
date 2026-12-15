"""Carpisma sekilleri: Sphere, AABB (kutu), Plane (sonsuz duzlem).

Sekiller kendi koordinatlarinda saklanir. `RigidBody` bunlari tasir; `translate`
ile sekil yerinde oynatilir (kopya uretmeden).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Tuple

from .math3d import Vec3, add, dot, mul, sub, vec

Bounds = Tuple[Vec3, Vec3]


@dataclass
class Sphere:
    center: Vec3 = (0.0, 0.0, 0.0)
    radius: float = 0.5

    def __post_init__(self) -> None:
        self.center = (float(self.center[0]), float(self.center[1]), float(self.center[2]))
        self.radius = float(self.radius)


@dataclass
class AABB:
    minimum: Vec3 = (-0.5, -0.5, -0.5)
    maximum: Vec3 = (0.5, 0.5, 0.5)

    def __post_init__(self) -> None:
        self.minimum = (float(self.minimum[0]), float(self.minimum[1]), float(self.minimum[2]))
        self.maximum = (float(self.maximum[0]), float(self.maximum[1]), float(self.maximum[2]))

    @classmethod
    def from_center(cls, center: Vec3, half_extents: Vec3) -> "AABB":
        half = (abs(half_extents[0]), abs(half_extents[1]), abs(half_extents[2]))
        return cls(sub(center, half), add(center, half))

    @property
    def center(self) -> Vec3:
        return mul(add(self.minimum, self.maximum), 0.5)

    @property
    def half_extents(self) -> Vec3:
        return mul(sub(self.maximum, self.minimum), 0.5)


@dataclass
class Plane:
    """n . x = offset. Normal birim kabul edilir (plane_through bunu garanti eder)."""

    normal: Vec3 = (0.0, 1.0, 0.0)
    offset: float = 0.0

    def __post_init__(self) -> None:
        nx, ny, nz = float(self.normal[0]), float(self.normal[1]), float(self.normal[2])
        magnitude = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        self.normal = (nx / magnitude, ny / magnitude, nz / magnitude)
        self.offset = float(self.offset)

    @classmethod
    def through(cls, point: Vec3, normal: Vec3) -> "Plane":
        nx, ny, nz = float(normal[0]), float(normal[1]), float(normal[2])
        magnitude = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        unit = (nx / magnitude, ny / magnitude, nz / magnitude)
        return cls(unit, dot(unit, point))


def shape_center(shape) -> Vec3:
    if isinstance(shape, Sphere):
        return shape.center
    if isinstance(shape, AABB):
        return mul(add(shape.minimum, shape.maximum), 0.5)
    if isinstance(shape, Plane):
        return mul(shape.normal, shape.offset)
    raise TypeError("bilinmeyen sekil: {0}".format(type(shape).__name__))


def shape_bounds(shape) -> Bounds:
    if isinstance(shape, Sphere):
        radius = abs(shape.radius)
        return (
            (shape.center[0] - radius, shape.center[1] - radius, shape.center[2] - radius),
            (shape.center[0] + radius, shape.center[1] + radius, shape.center[2] + radius),
        )
    if isinstance(shape, AABB):
        return (shape.minimum, shape.maximum)
    if isinstance(shape, Plane):
        inf = float("inf")
        return ((-inf, -inf, -inf), (inf, inf, inf))
    raise TypeError("bilinmeyen sekil: {0}".format(type(shape).__name__))


def translate(shape, delta: Vec3) -> None:
    if isinstance(shape, Sphere):
        shape.center = add(shape.center, delta)
    elif isinstance(shape, AABB):
        shape.minimum = add(shape.minimum, delta)
        shape.maximum = add(shape.maximum, delta)
    elif isinstance(shape, Plane):
        shape.offset += dot(shape.normal, delta)
    else:
        raise TypeError("bilinmeyen sekil: {0}".format(type(shape).__name__))
