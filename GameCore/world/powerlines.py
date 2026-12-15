"""Yol kenari elektrik direkleri ve catenary teller.

Direkler yolun 6 m disinda, ~35 m araliklarla her iki z yonunde dizilir.
Her direkte %20 olasilikla X/Z ekseninde 3-5 derece yamukluk vardir.
Direk cizimi GameCore.structures (PowerPoleField) isidir; teller burada
`Drawing.line_3d` ile ince catenary egrisi olarak cizilir.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics.math3d import quat_from_euler, quat_rotate

from .rng import unit
from .road import WIDTH as ROAD_WIDTH
from .terrain import CHUNK_SIZE

_LOG = LogManager.get()

POLE_SPACING = 35.0
ROAD_OFFSET = 6.0
WIRE_HEIGHT = 6.2
WIRE_SPACING = 0.55
WIRE_SAG = 0.5
WIRE_SEGMENTS = 4
TILT_CHANCE = 0.20
TILT_MIN = 3.0
TILT_MAX = 5.0

#: Bu mesafeden uzak tel parcalari cizilmez (direkler kalir).
WIRE_DRAW_DISTANCE = 120.0

PoleItem = Tuple[float, float, float, float, float, float]
WireSegment = Tuple[Tuple[float, float, float], Tuple[float, float, float]]


class PowerLines:
    """Yol boyu direk yerlesimi ve telleri (seed'li, iki z yonunde sonsuz)."""

    def __init__(self, road, height_fn, seed: int = 1337) -> None:
        self._road = road
        self._height = height_fn
        self._seed = int(seed) ^ 0x9011E5
        _LOG.debug("PowerLines: aralik=%.0f m, yol kenari=%.0f m", POLE_SPACING, ROAD_OFFSET)

    # -- direkler ------------------------------------------------------

    def pole_item(self, index: int) -> PoleItem:
        """k. direk: (x, y, z, yaw, tilt_x, tilt_z); y zemin yuksekligi."""
        z = float(index) * POLE_SPACING
        center = self._road.center_x(z)
        slope = self._road.slope_at(z)
        nx, nz = self._road.lateral_at(z, slope)
        offset = ROAD_WIDTH * 0.5 + ROAD_OFFSET
        x = center + nx * offset
        world_z = z + nz * offset
        yaw = self._road.yaw_at(z)
        tilt_x = 0.0
        tilt_z = 0.0
        if unit(self._seed, index, 0x11) < TILT_CHANCE:
            sign_x = 1.0 if unit(self._seed, index, 0x12) >= 0.5 else -1.0
            sign_z = 1.0 if unit(self._seed, index, 0x13) >= 0.5 else -1.0
            tilt_x = sign_x * (TILT_MIN + (TILT_MAX - TILT_MIN) * unit(self._seed, index, 0x14))
            tilt_z = sign_z * (TILT_MIN + (TILT_MAX - TILT_MIN) * unit(self._seed, index, 0x15))
        return (x, self._height(x, world_z), world_z, yaw, tilt_x, tilt_z)

    def poles_in_chunk(self, cx: int, cz: int) -> List[PoleItem]:
        """Taban z'si chunk araligina giren direkler."""
        z_start = float(cz) * CHUNK_SIZE
        z_end = z_start + CHUNK_SIZE
        first = int(math.ceil(z_start / POLE_SPACING))
        last = int(math.floor((z_end - 1e-6) / POLE_SPACING))
        return [self.pole_item(index) for index in range(first, last + 1)]

    # -- teller --------------------------------------------------------

    def wire_segments(self, a: PoleItem, b: PoleItem) -> List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]]:
        """Iki direk arasinda 2 tel (sol/sag) icin catenary parcalari."""
        segments: List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]] = []
        for start, end in zip(self._attach_points(a), self._attach_points(b)):
            previous = start
            for step in range(1, WIRE_SEGMENTS + 1):
                t = step / WIRE_SEGMENTS
                point = (
                    start[0] + (end[0] - start[0]) * t,
                    start[1] + (end[1] - start[1]) * t - WIRE_SAG * 4.0 * t * (1.0 - t),
                    start[2] + (end[2] - start[2]) * t,
                )
                segments.append((previous, point))
                previous = point
        return segments

    def wire_segments_in_chunk(self, cx: int, cz: int) -> List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]]:
        """Chunk z araligini kesen tum tel parcalari."""
        z_start = float(cz) * CHUNK_SIZE
        z_end = z_start + CHUNK_SIZE
        first = int(math.ceil(z_start / POLE_SPACING)) - 1
        last = int(math.floor(z_end / POLE_SPACING))
        segments: List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]] = []
        for index in range(first, last + 1):
            segments.extend(self.wire_segments(self.pole_item(index), self.pole_item(index + 1)))
        return segments

    def _attach_points(self, pole: PoleItem):
        """Direk tepesindeki iki tel baglanti noktasi (sol, sag)."""
        x, y, z, yaw, tilt_x, tilt_z = pole
        rotation = quat_from_euler(yaw, tilt_x, tilt_z)
        left = quat_rotate(rotation, (-WIRE_SPACING, WIRE_HEIGHT, 0.0))
        right = quat_rotate(rotation, (WIRE_SPACING, WIRE_HEIGHT, 0.0))
        return (
            (x + left[0], y + left[1], z + left[2]),
            (x + right[0], y + right[1], z + right[2]),
        )


def wire_visible(segment: WireSegment, camera_pos, max_distance: float = WIRE_DRAW_DISTANCE) -> bool:
    """Tel parcasinin baslangici kameraya `max_distance` icinde mi."""
    if camera_pos is None:
        return True
    start = segment[0]
    dx = float(start[0]) - float(camera_pos[0])
    dy = float(start[1]) - float(camera_pos[1])
    dz = float(start[2]) - float(camera_pos[2])
    limit = float(max_distance)
    return dx * dx + dy * dy + dz * dz <= limit * limit
