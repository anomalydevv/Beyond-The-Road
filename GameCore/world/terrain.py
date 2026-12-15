"""Sonsuz col zemini: 64x64 m chunk basina ~2 m grid, yol koridorunda duz.

Terrain yalnizca matematik ve MeshData uretir; GPU modeli (CsgModel) ve
chunk orkestrasyonu ChunkManager'in isidir. Yol koridorunda yukseklik
tam sifirdir; disari dogru 2D value noise ile +/-0.35 m yumusak kum
tepeleri olusur ve yol kenarina dogru sonumlenir.
"""

from __future__ import annotations

import math
from typing import List, Sequence

from AnomalyEngine.csg import MeshData
from AnomalyEngine.logging_manager import LogManager

from .rng import mix64, unit

_LOG = LogManager.get()

CHUNK_SIZE = 64.0
GRID_STEP = 2.0
GRID_COUNT = 33  # 32 hucre * 2 m = 64 m
MAX_HEIGHT = 0.35
_FLAT_RADIUS = 2.5  # yol kenarindan bu mesafeye kadar tamamen duz omuz
_BLEND_RADIUS = 11.0  # bu mesafede tepeler tam genliginde

SAND_COLOR = (194, 170, 124)
PALETTE = {"sand": SAND_COLOR}


def _smoothstep(edge0: float, edge1: float, value: float) -> float:
    if edge1 <= edge0:
        return 0.0
    t = (value - edge0) / (edge1 - edge0)
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return t * t * (3.0 - 2.0 * t)


class Terrain:
    """Chunk'li kum zemini: yukseklik sorgusu + chunk grid mesh'i."""

    def __init__(self, road, seed: int = 1337) -> None:
        self._road = road
        self._seed = mix64(int(seed), 0x7E44A1)
        _LOG.debug("Terrain seed=%d (chunk %.0f m, grid %.0f m)", seed, CHUNK_SIZE, GRID_STEP)

    # -- yukseklik -----------------------------------------------------

    def height_at(self, world_x: float, world_z: float) -> float:
        """Dunya noktasindaki zemin yuksekligi; yol koridorunda 0."""
        distance = self._road.distance_to_road(world_x, world_z)
        blend = _smoothstep(_FLAT_RADIUS, _BLEND_RADIUS, distance)
        if blend <= 0.0:
            return 0.0
        return self._raw_height(world_x, world_z) * blend

    def _raw_height(self, world_x: float, world_z: float) -> float:
        broad = self._noise(world_x / 34.0, world_z / 34.0, 0x01)
        fine = self._noise(world_x / 11.0 + 7.3, world_z / 11.0 + 3.1, 0x02)
        return (broad * 0.68 + fine * 0.32) * MAX_HEIGHT

    def _noise(self, x: float, z: float, salt: int) -> float:
        """[-1, 1] araliginda bilinear value noise (smoothstep interpolasyon)."""
        ix = math.floor(x)
        iz = math.floor(z)
        fx = x - ix
        fz = z - iz
        u = fx * fx * (3.0 - 2.0 * fx)
        v = fz * fz * (3.0 - 2.0 * fz)
        n00 = unit(self._seed, salt, ix, iz)
        n10 = unit(self._seed, salt, ix + 1, iz)
        n01 = unit(self._seed, salt, ix, iz + 1)
        n11 = unit(self._seed, salt, ix + 1, iz + 1)
        top = n00 + (n10 - n00) * u
        bottom = n01 + (n11 - n01) * u
        return (top + (bottom - top) * v) * 2.0 - 1.0

    # -- mesh ----------------------------------------------------------

    def mesh_for_chunk(self, cx: int, cz: int) -> MeshData:
        """Chunk icin 33x33 vertex'li grid MeshData'si (dunya uzayinda)."""
        origin_x = float(cx) * CHUNK_SIZE
        origin_z = float(cz) * CHUNK_SIZE
        heights: List[List[float]] = []
        for j in range(GRID_COUNT):
            world_z = origin_z + j * GRID_STEP
            row: List[float] = []
            for i in range(GRID_COUNT):
                row.append(self.height_at(origin_x + i * GRID_STEP, world_z))
            heights.append(row)

        mesh = MeshData()
        for j in range(GRID_COUNT):
            world_z = origin_z + j * GRID_STEP
            for i in range(GRID_COUNT):
                world_x = origin_x + i * GRID_STEP
                mesh.verts.append((world_x, heights[j][i], world_z))
                mesh.normals.append(self._normal_at(heights, i, j))

        triangle_count = 0
        for j in range(GRID_COUNT - 1):
            for i in range(GRID_COUNT - 1):
                corner = j * GRID_COUNT + i
                mesh.triangles.append((corner, corner + GRID_COUNT, corner + GRID_COUNT + 1))
                mesh.triangles.append((corner, corner + GRID_COUNT + 1, corner + 1))
                triangle_count += 2
        mesh.groups["sand"] = (0, triangle_count, "sand")
        return mesh

    def _normal_at(self, heights: Sequence[Sequence[float]], i: int, j: int):
        i0 = i - 1 if i > 0 else i
        i1 = i + 1 if i < GRID_COUNT - 1 else i
        j0 = j - 1 if j > 0 else j
        j1 = j + 1 if j < GRID_COUNT - 1 else j
        dhdx = (heights[j][i1] - heights[j][i0]) / ((i1 - i0) * GRID_STEP)
        dhdz = (heights[j1][i] - heights[j0][i]) / ((j1 - j0) * GRID_STEP)
        inverse = 1.0 / math.sqrt(dhdx * dhdx + 1.0 + dhdz * dhdz)
        return (-dhdx * inverse, inverse, -dhdz * inverse)
