"""TLD tarzi menteseli parca surukleme.

Sol tik basili tutulurken ekran merkezi ray'i bir mentese parcasina denk
geliyorsa kavranir; fare deltasi mentese tegetine projekte edilerek aci
degistirilir. Kapida fareyi kendine cekmek, kaputta yukari/geri cekmek aciyi
artirir. Birakinca hedef temizlenir ve yay parcayi kapatir.

Not: yayin ilerlemesi ve gorsel aktarim `CarParts.update_hinges(dt)` icinde
yapilir; sahne bunu kare basina bir kez cagirmalidir. Bu sinif raylib
kullanmaz.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import (
    add,
    clamp,
    cross,
    distance,
    dot,
    length,
    mul,
    normalize,
    sub,
)

from .hinge import (
    HingedPart,
    ray_hit_distance,
    ray_hit_ok,
    ray_hit_point,
)

_LOG = LogManager.get()

Vec3 = Sequence[float]

_SCREEN_PIXEL_TO_METERS = 0.008
_MAX_STEP_DEGREES = 18.0
_MIN_RADIUS = 0.22


def project_drag(
    mouse_delta: Sequence[float],
    camera_forward: Vec3,
    camera_right: Optional[Vec3],
    hinge: HingedPart,
    grab_point: Vec3,
    sensitivity: float = 1.0,
) -> float:
    """Fare deltasini mentese tegetine projekte eder; derece dondurur.

    Ekran deltasi (dx, dy; dy asagi pozitif) kamera sag/yukari vektorleriyle
    world yerdegistirmeye cevrilir, sonra kavrama noktasindaki donus tegetine
    izdusurulur. Boylece kapi/kaput yonu fiziksel olarak dogru acilir.
    """
    dx = float(mouse_delta[0])
    dy = float(mouse_delta[1])
    if abs(dx) < 1e-6 and abs(dy) < 1e-6:
        return 0.0

    forward = normalize(camera_forward)
    if length(forward) < 1e-6:
        return 0.0
    right = camera_right
    if right is None:
        right = cross(forward, (0.0, 1.0, 0.0))
    right = normalize(right)
    if length(right) < 1e-6:
        right = (1.0, 0.0, 0.0)
    up = normalize(cross(right, forward))

    drag = add(
        mul(right, dx * _SCREEN_PIXEL_TO_METERS),
        mul(up, -dy * _SCREEN_PIXEL_TO_METERS),
    )

    axis = mul(hinge.axis_vector(), hinge.sign)
    radius = sub(grab_point, hinge.world_pivot())
    tangent = cross(axis, radius)
    tangent_length = length(tangent)
    if tangent_length < 1e-6:
        return 0.0
    tangent = mul(tangent, 1.0 / tangent_length)
    radius_length = max(length(radius), _MIN_RADIUS)
    degrees = dot(drag, tangent) / radius_length * (180.0 / math.pi)
    degrees *= float(sensitivity)
    return clamp(degrees, -_MAX_STEP_DEGREES, _MAX_STEP_DEGREES)


class Dragger:
    """Menteseli parca kavrama/surukleme durumu.

    `surface` ileride kol/ipucu cizimi icin tutulur; davranisa etkisi yoktur.
    `car_parts` eski API'si korunur; `hinge_provider` verilirse isabet
    cozumunde o kullanilir (ornegin `CompositeHingeProvider`).
    """

    def __init__(
        self,
        surface=None,
        car_parts=None,
        reach: float = 3.2,
        sensitivity: float = 1.0,
        hinge_provider=None,
    ) -> None:
        if (
            car_parts is None
            and hinge_provider is None
            and hasattr(surface, "hinge_from_hit")
        ):
            # Dragger(car_parts) seklinde tek arguman verilirse de calissin.
            surface, car_parts = None, surface
        self._surface = surface
        self._car_parts = car_parts
        self._hinge_provider = hinge_provider
        self._reach = float(reach)
        self._sensitivity = float(sensitivity)
        self._hinge: Optional[HingedPart] = None
        self._aim: Optional[HingedPart] = None
        self._grab_point = (0.0, 0.0, 0.0)
        self._aim_point: Optional[Tuple[float, float, float]] = None

    # -- durum -------------------------------------------------------------

    @property
    def is_dragging(self) -> bool:
        return self._hinge is not None

    @property
    def active_hinge(self):
        """Su an elle tutulan menteşe (yoksa None); itme hesabinda atlanir."""
        return self._hinge

    @property
    def car_parts(self):
        return self._car_parts

    @car_parts.setter
    def car_parts(self, value) -> None:
        self._car_parts = value

    @property
    def hinge_provider(self):
        return self._hinge_provider

    @hinge_provider.setter
    def hinge_provider(self, value) -> None:
        self._hinge_provider = value

    @property
    def sensitivity(self) -> float:
        return self._sensitivity

    @sensitivity.setter
    def sensitivity(self, value: float) -> None:
        self._sensitivity = max(0.05, float(value))

    def target_info(self) -> Optional[str]:
        hinge = self._hinge if self._hinge is not None else self._aim
        if hinge is None:
            return None
        return "TUT & CEK"

    def arm_target(self) -> Tuple[Optional[Tuple[float, float, float]], bool]:
        """Jelibon kol hedefi: LMB ile mentese tutuluyorsa (nokta, True)."""
        if self._hinge is None:
            return None, False
        return self._grab_point, True

    def aim_point(self) -> Optional[Tuple[float, float, float]]:
        """Bakilan (ya da tutulan) mentesenin kavrama noktasi."""
        if self._hinge is not None:
            return self._grab_point
        return self._aim_point

    # -- kare guncellemesi -------------------------------------------------

    def update(
        self,
        dt: float,
        camera_pos,
        camera_forward,
        mouse_delta,
        lmb_down: bool,
        lmb_pressed: bool,
        ray_hit,
        camera_right=None,
    ) -> None:
        """Kavrama, surukleme ve birakma. Yay icin saglayicinin update'i kullanilir."""
        del dt, camera_pos
        provider = self._hinge_provider or self._car_parts
        if provider is None:
            self.release()
            return

        if self._hinge is not None:
            if not lmb_down:
                _LOG.info("mentese birakildi: %s", self._hinge.part_id)
                self._hinge.release()
                self._hinge = None
                self._aim_point = None
                return
            step = project_drag(
                mouse_delta,
                camera_forward,
                camera_right,
                self._hinge,
                self._grab_point,
                self._sensitivity,
            )
            if abs(step) > 1e-6:
                self._hinge.drag(step)
            return

        self._aim = None
        self._aim_point = None
        hinge = self._find_hinge(provider, ray_hit)
        if hinge is None or not hinge.draggable:
            return
        hit_distance = ray_hit_distance(ray_hit)
        if hit_distance is not None and hit_distance > self._reach:
            return
        point = ray_hit_point(ray_hit)
        self._aim = hinge
        self._aim_point = point if point is not None else hinge.world_pivot()
        if not lmb_pressed:
            return

        self._hinge = hinge
        self._grab_point = self._aim_point
        _LOG.info("mentese tutuldu: %s", hinge.part_id)

    def _find_hinge(self, provider, ray_hit) -> Optional[HingedPart]:
        """Saglayicinin metodu varsa onu, yoksa `.hinges` taramasini kullanir."""
        method = getattr(provider, "hinge_from_hit", None)
        if callable(method):
            return method(ray_hit)
        if not ray_hit_ok(ray_hit):
            return None
        point = ray_hit_point(ray_hit)
        if point is None:
            return None
        best = None
        best_distance = float("inf")
        hinges = getattr(provider, "hinges", None) or {}
        for hinge in hinges.values():
            if not hinge.contains_point(point):
                continue
            current = distance(point, hinge.world_pivot())
            if current < best_distance:
                best_distance = current
                best = hinge
        return best

    def release(self) -> None:
        if self._hinge is not None:
            self._hinge.release()
        self._hinge = None
        self._aim = None
        self._aim_point = None
