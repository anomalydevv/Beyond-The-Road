"""Menteseli parca modeli: aci, hedef ve kritik sonumlu yay.

Kapilar Y ekseninde, kaput X ekseninde doner. `sign` (+1/-1) acinin hangi
yonunun "acma" oldugunu belirler (sol/sag kapi farki). Sinirlarda yumusak
kelepce vardir: hedef siniri asarsa direnc artar, asiri kacis sasmaz.

Saf Python'dur; raylib'e bagimli degildir. Bu yuzden `selftest` raylib
yuklemeden calisir.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

from AnomalyEngine.physics import (
    add,
    clamp,
    mul,
    quat_from_axis_angle,
    quat_rotate,
    sub,
)

Vec3 = Tuple[float, float, float]

_AXES = {
    "x": (1.0, 0.0, 0.0),
    "y": (0.0, 1.0, 0.0),
    "z": (0.0, 0.0, 1.0),
}

_SOFT_MARGIN = 4.0
_FREE_FRICTION = 5.0


def _vec3(value: Sequence[float]) -> Vec3:
    return (float(value[0]), float(value[1]), float(value[2]))


# ---------------------------------------------------------------------------
# Ray isabeti yardimcilari (wrappers.RayHit, physics.RayHit ya da dict)
# ---------------------------------------------------------------------------


def ray_hit_ok(hit) -> bool:
    """Isabetin gecerli olup olmadigini dondurur (hit alani yoksa konum yeter)."""
    if hit is None:
        return False
    if isinstance(hit, dict):
        if "hit" in hit:
            return bool(hit["hit"])
        return "point" in hit or "distance" in hit
    flag = getattr(hit, "hit", None)
    if flag is not None:
        return bool(flag)
    return hasattr(hit, "point")


def ray_hit_point(hit) -> Optional[Vec3]:
    if hit is None:
        return None
    value = hit.get("point") if isinstance(hit, dict) else getattr(hit, "point", None)
    if value is None:
        return None
    try:
        return (float(value[0]), float(value[1]), float(value[2]))
    except (TypeError, ValueError, IndexError):
        return None


def ray_hit_distance(hit) -> Optional[float]:
    if hit is None:
        return None
    value = hit.get("distance") if isinstance(hit, dict) else getattr(hit, "distance", None)
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def ray_hit_name(hit) -> Optional[str]:
    if hit is None:
        return None
    value = hit.get("name") if isinstance(hit, dict) else getattr(hit, "name", None)
    if not value:
        return None
    return str(value)


class HingedPart:
    """Tek bir mentese: eksen, yerel pivot, aci sinirlari ve yay durumu.

    `pivot` ve `center` parcanin taban (kapali) konumuna gore yerel/world
    koordinatlardir; taban yonelimi identity kabul edilir.
    """

    def __init__(
        self,
        axis: str = "y",
        pivot: Sequence[float] = (0.0, 0.0, 0.0),
        min_angle: float = 0.0,
        max_angle: float = 80.0,
        angle: float = 0.0,
        stiffness: float = 70.0,
        damping: float = 1.0,
        sign: float = 1.0,
        part_id: str = "",
        center: Sequence[float] = (0.0, 0.0, 0.0),
        half_extents: Sequence[float] = (0.0, 0.0, 0.0),
        draggable: bool = True,
        soft_margin: float = _SOFT_MARGIN,
    ) -> None:
        key = str(axis).strip().lower()
        if key not in _AXES:
            raise ValueError("HingedPart: bilinmeyen eksen %r (x/y/z)" % (axis,))
        low = float(min_angle)
        high = float(max_angle)
        if high < low:
            low, high = high, low
        self.axis = key
        self.pivot = _vec3(pivot)
        self.min_angle = low
        self.max_angle = high
        self.stiffness = max(1e-3, float(stiffness))
        self.damping = max(1e-3, float(damping))
        self.sign = -1.0 if float(sign) < 0.0 else 1.0
        self.part_id = str(part_id)
        self.center = _vec3(center)
        self.half_extents = _vec3(half_extents)
        self.draggable = bool(draggable)
        self.soft_margin = max(0.0, float(soft_margin))
        self._angle = clamp(
            float(angle), low - self.soft_margin, high + self.soft_margin
        )
        self._velocity = 0.0
        self._target: Optional[float] = None

    # -- durum -------------------------------------------------------------

    @property
    def angle(self) -> float:
        return self._angle

    @angle.setter
    def angle(self, value: float) -> None:
        self._angle = clamp(
            float(value),
            self.min_angle - self.soft_margin,
            self.max_angle + self.soft_margin,
        )

    @property
    def target(self) -> Optional[float]:
        return self._target

    @target.setter
    def target(self, value) -> None:
        if value is None:
            self.release()
        else:
            self.set_target(value)

    @property
    def velocity(self) -> float:
        return self._velocity

    def axis_vector(self) -> Vec3:
        return _AXES[self.axis]

    def signed_axis(self) -> Vec3:
        return mul(self.axis_vector(), self.sign)

    def orientation(self):
        """Mevcut aciyi kuaterniyon olarak dondurur (gorsel/attach icin)."""
        return quat_from_axis_angle(self.axis_vector(), self._angle * self.sign)

    def world_pivot(self) -> Vec3:
        return add(self.center, self.pivot)

    # -- hedef / surukleme -------------------------------------------------

    def set_target(self, angle: float) -> float:
        self._target = clamp(
            float(angle),
            self.min_angle - self.soft_margin,
            self.max_angle + self.soft_margin,
        )
        return self._target

    def drag(self, delta_deg: float) -> float:
        """Fare deltasindan gelen aci artisini hedefe ekler (sinirda direnc)."""
        delta = float(delta_deg)
        base = self._target if self._target is not None else self._angle
        if base >= self.max_angle and delta > 0.0:
            self._target = min(
                base + delta * 0.25, self.max_angle + self.soft_margin
            )
        elif base <= self.min_angle and delta < 0.0:
            self._target = max(
                base + delta * 0.25, self.min_angle - self.soft_margin
            )
        else:
            value = base + delta
            if value > self.max_angle:
                value = self.max_angle + min(
                    (value - self.max_angle) * 0.35, self.soft_margin
                )
            elif value < self.min_angle:
                value = self.min_angle - min(
                    (self.min_angle - value) * 0.35, self.soft_margin
                )
            self._target = value
        return self._target

    def release(self) -> None:
        """Tutmayi birakir; parca mevcut acisinda kalir (TLD: kendi kendine kapanmaz)."""
        self._target = None

    def snap(self, angle: Optional[float] = None) -> None:
        """Yayi atlayarak aciyi aninda ayarlar (sokuk parca sifirlama)."""
        value = self.min_angle if angle is None else float(angle)
        self._angle = clamp(
            value,
            self.min_angle - self.soft_margin,
            self.max_angle + self.soft_margin,
        )
        self._velocity = 0.0
        self._target = None

    def apply_external(self, delta_deg: float) -> float:
        """Dis kuvvet: aciya dogrudan (anlik) etki eder; sinirlarda kelepcelenir."""
        self._angle = clamp(
            self._angle + float(delta_deg),
            self.min_angle - self.soft_margin,
            self.max_angle + self.soft_margin,
        )
        return self._angle

    def apply_external_impulse(self, delta_velocity: float) -> float:
        """Dis kuvvet: acisal hiza itme ekler (itme/çarpma kuvveti)."""
        self._velocity += float(delta_velocity)
        return self._velocity

    # -- yay ---------------------------------------------------------------

    def update(self, dt: float) -> None:
        step = clamp(float(dt), 0.0, 0.05)
        if step <= 0.0:
            return
        if self._target is None:
            # Serbest/surtunmeli: hedef yoksa kendi kendine kapanmaz. Sadece
            # dis kuvvetten kalan hiz surtunmeyle sonumlenir.
            self._velocity *= max(0.0, 1.0 - _FREE_FRICTION * step)
            if abs(self._velocity) < 0.05:
                self._velocity = 0.0
                return
            self._angle += self._velocity * step
            low = self.min_angle - self.soft_margin
            high = self.max_angle + self.soft_margin
            if self._angle < low:
                self._angle = low
                if self._velocity < 0.0:
                    self._velocity = 0.0
            elif self._angle > high:
                self._angle = high
                if self._velocity > 0.0:
                    self._velocity = 0.0
            return
        goal = clamp(
            self._target,
            self.min_angle - self.soft_margin,
            self.max_angle + self.soft_margin,
        )
        spring = self.stiffness * (goal - self._angle)
        damper = 2.0 * math.sqrt(self.stiffness) * self.damping * self._velocity
        self._velocity += (spring - damper) * step
        self._angle += self._velocity * step
        low = self.min_angle - self.soft_margin
        high = self.max_angle + self.soft_margin
        if self._angle < low:
            self._angle = low
            if self._velocity < 0.0:
                self._velocity = 0.0
        elif self._angle > high:
            self._angle = high
            if self._velocity > 0.0:
                self._velocity = 0.0
        if abs(goal - self._angle) < 0.01 and abs(self._velocity) < 0.1:
            self._angle = goal
            self._velocity = 0.0

    # -- isabet ------------------------------------------------------------

    def contains_point(self, point: Sequence[float], margin: float = 0.06) -> bool:
        """World noktasinin (acik haldeki) parca kutusuna dusup dusmedigini soyler."""
        half = self.half_extents
        if half[0] <= 0.0 and half[1] <= 0.0 and half[2] <= 0.0:
            return False
        target = _vec3(point)
        pivot_world = self.world_pivot()
        rotation = self.orientation()
        inverse = (-rotation[0], -rotation[1], -rotation[2], rotation[3])
        local = add(pivot_world, quat_rotate(inverse, sub(target, pivot_world)))
        offset = sub(local, self.center)
        return (
            abs(offset[0]) <= half[0] + margin
            and abs(offset[1]) <= half[1] + margin
            and abs(offset[2]) <= half[2] + margin
        )
