"""Menteseli parcalara dis kuvvet: karakter carpinca kapi/kaput itilir.

Kapi/kaput birakildiginda kendi kendine kapanmaz (surtunme ile acik kalir);
ancak baska bir cisim/karakter ona carparsa kuvvet uygulanir ve kapanabilir.
Bu modul saf Python'dur; raylib kullanmaz.
"""

from __future__ import annotations

from typing import Mapping, Optional, Sequence

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp, cross, dot, normalize, sub

_LOG = LogManager.get()

_GAIN = 150.0
_MAX_FRAME_IMPULSE = 8.0
_SKIP_PARTS = ("fuel_cap",)


def push_hinges(
    hinges: Mapping[str, object],
    position: Sequence[float],
    move_dir: Sequence[float],
    speed: float,
    dt: float,
    skip=None,
) -> int:
    """Yuruyen karakterin temas ettigi menteşelere acisal itme uygular.

    `position`: karakter ayak konumu; `move_dir`: yatay hareket yonu (x, z);
    `skip`: su an elle tutulan menteşe (ayni karede itme uygulanmaz).
    Donus: itme uygulanan menteşe sayısı.
    """
    if not hinges or speed <= 0.05:
        return 0
    direction = normalize((float(move_dir[0]), 0.0, float(move_dir[1])))
    if abs(direction[0]) < 1e-6 and abs(direction[2]) < 1e-6:
        return 0
    step = clamp(float(dt), 0.0, 0.05)
    feet_y = float(position[1])
    pushed = 0
    for part_id, hinge in hinges.items():
        if part_id in _SKIP_PARTS or hinge is skip:
            continue
        center = hinge.center
        if abs(center[1] - (feet_y + 0.9)) > 1.15:
            continue
        dx = center[0] - float(position[0])
        dz = center[2] - float(position[2])
        reach = max(hinge.half_extents[0], hinge.half_extents[2]) + 0.40
        if dx * dx + dz * dz > reach * reach:
            continue
        # Sadece menteşeye dogru hareket ediliyorsa itme uygulanir.
        if dx * direction[0] + dz * direction[2] <= 0.0:
            continue
        radius = sub(center, hinge.world_pivot())
        torque = dot(
            cross(radius, (direction[0], 0.0, direction[2])),
            hinge.signed_axis(),
        )
        impulse = torque * _GAIN * max(float(speed), 0.5) * step
        impulse = clamp(impulse, -_MAX_FRAME_IMPULSE, _MAX_FRAME_IMPULSE)
        if abs(impulse) < 1e-4:
            continue
        hinge.apply_external_impulse(impulse)
        pushed += 1
    if pushed:
        _LOG.debug("menteşe itmesi: %d parca", pushed)
    return pushed
