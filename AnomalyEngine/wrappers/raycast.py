"""3D raycast sarmalayıcısı (görsel değil; gerçek çarpışma testleri)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()

Vec3 = Sequence[float]


@dataclass(frozen=True)
class RayHit:
    hit: bool
    distance: float
    point: tuple
    normal: tuple

    @classmethod
    def from_collision(cls, collision) -> "RayHit":
        return cls(
            hit=bool(collision.hit),
            distance=float(collision.distance),
            point=(float(collision.point.x), float(collision.point.y), float(collision.point.z)),
            normal=(
                float(collision.normal.x),
                float(collision.normal.y),
                float(collision.normal.z),
            ),
        )


class Raycaster:
    """Ekrandan veya kökendən ışın atar; kututsal/küre/üçgen/mesh çarpışması döndürür."""

    def __init__(self, ray) -> None:
        self._ray = ray

    @classmethod
    def from_ray(cls, origin: Vec3, direction: Vec3) -> "Raycaster":
        rl = require()
        _LOG.debug("Raycaster.from_ray(%s, %s)", origin, direction)
        ray = rl.Ray(
            rl.Vector3(float(origin[0]), float(origin[1]), float(origin[2])),
            rl.Vector3(float(direction[0]), float(direction[1]), float(direction[2])),
        )
        return cls(ray)

    @classmethod
    def from_screen(cls, x: float, y: float, camera) -> "Raycaster":
        rl = require()
        _LOG.debug("Raycaster.from_screen(%s, %s)", x, y)
        ray = rl.get_screen_to_world_ray(rl.Vector2(float(x), float(y)), camera)
        return cls(ray)

    @property
    def origin(self) -> tuple:
        return (float(self._ray.position.x), float(self._ray.position.y), float(self._ray.position.z))

    @property
    def direction(self) -> tuple:
        return (
            float(self._ray.direction.x),
            float(self._ray.direction.y),
            float(self._ray.direction.z),
        )

    def cast_sphere(self, center: Vec3, radius: float) -> RayHit:
        rl = require()
        _LOG.debug("Raycaster.cast_sphere(%s, %s)", center, radius)
        collision = rl.get_ray_collision_sphere(
            self._ray, rl.Vector3(float(center[0]), float(center[1]), float(center[2])), float(radius)
        )
        return RayHit.from_collision(collision)

    def cast_box(self, box) -> RayHit:
        rl = require()
        _LOG.debug("Raycaster.cast_box")
        bounding = box if hasattr(box, "min") else self._bounding_box(box)
        collision = rl.get_ray_collision_box(self._ray, bounding)
        return RayHit.from_collision(collision)

    def cast_triangle(self, p1: Vec3, p2: Vec3, p3: Vec3) -> RayHit:
        rl = require()
        _LOG.debug("Raycaster.cast_triangle")
        collision = rl.get_ray_collision_triangle(
            self._ray, self._v3(p1), self._v3(p2), self._v3(p3)
        )
        return RayHit.from_collision(collision)

    def cast_mesh(self, mesh, transform=None) -> RayHit:
        rl = require()
        _LOG.debug("Raycaster.cast_mesh")
        matrix = transform if transform is not None else self._identity()
        collision = rl.get_ray_collision_mesh(self._ray, mesh, matrix)
        return RayHit.from_collision(collision)

    @staticmethod
    def nearest(hits: Iterable[RayHit]) -> Optional[RayHit]:
        valid = [h for h in hits if h.hit]
        if not valid:
            _LOG.debug("Raycaster.nearest: isabet yok")
            return None
        result = min(valid, key=lambda h: h.distance)
        _LOG.debug("Raycaster.nearest: mesafe=%s", result.distance)
        return result

    def _bounding_box(self, box):
        rl = require()
        lower, upper = box
        return rl.BoundingBox(self._v3(lower), self._v3(upper))

    @staticmethod
    def _v3(value: Vec3):
        rl = require()
        return rl.Vector3(float(value[0]), float(value[1]), float(value[2]))

    @staticmethod
    def _identity():
        rl = require()
        return rl.Matrix(1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)
