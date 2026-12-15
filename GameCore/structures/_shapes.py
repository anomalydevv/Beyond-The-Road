"""Prefab dosyalarinin paylastigi kucuk CSG brush yardimcilari."""

from __future__ import annotations

import math
from typing import List, Sequence

from AnomalyEngine.csg import Brush
from AnomalyEngine.csg.clip import rotate_vector


def tapered_cylinder(
    center: Sequence[float],
    radius_bottom: float,
    radius_top: float,
    height: float,
    segments: int = 8,
    group: str = "body",
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
) -> Brush:
    """Y ekseni boyunca daralan kesik koni (konveks brush).

    Kaktus govdesi ve elektrik diregi gibi hafif konik parcalar icin kullanilir.
    `rotation_deg` X, Y, Z sirasiyla uygulanir (brush.rotate_vector ile ayni).
    """
    segments = max(3, int(segments))
    half = float(height) * 0.5
    vertices: List[Sequence[float]] = []
    for radius, y in ((float(radius_bottom), -half), (float(radius_top), half)):
        for index in range(segments):
            angle = 2.0 * math.pi * index / segments
            local = (math.cos(angle) * radius, y, math.sin(angle) * radius)
            rotated = rotate_vector(local, rotation_deg)
            vertices.append(
                (
                    rotated[0] + float(center[0]),
                    rotated[1] + float(center[1]),
                    rotated[2] + float(center[2]),
                )
            )
    faces = [tuple(range(segments)), tuple(range(segments, segments * 2))]
    for index in range(segments):
        following = (index + 1) % segments
        faces.append((index, following, segments + following, segments + index))
    return Brush(vertices, faces, group)
