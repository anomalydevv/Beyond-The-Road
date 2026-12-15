"""Sonsuz matematik yol: iki sinus toplaminin actigi yumusak serit.

Merkez cizgisi `x(z) = A1*sin(z*f1) + A2*sin(z*f2 + phi)`; katsayilar seed'den
uretilir. Yol her iki z yonunde de sonsuzdur (negatif chunk'lar dahil). Serit
mesh'i chunk basina ~12 kesitle dogrudan dunya uzayinda uretilir; boylece
cizimde donus gerekmez. Zeminin 2 cm uzerinde durur.
"""

from __future__ import annotations

import math
from typing import Tuple

from AnomalyEngine.csg import MeshData
from AnomalyEngine.logging_manager import LogManager

from .rng import unit

_LOG = LogManager.get()

CHUNK_SIZE = 64.0
WIDTH = 7.0
EDGE_WIDTH = 0.2
SURFACE_Y = 0.02
SECTION_COUNT = 12  # chunk basina ~5.3 m aralikli 13 kesit satiri

ASPHALT_COLOR = (44, 42, 40)
EDGE_COLOR = (198, 178, 112)
PALETTE = {"asphalt": ASPHALT_COLOR, "edge": EDGE_COLOR}


class Road:
    """Seed'li sinus yolu: merkez, teget, yaw, mesafe ve serit mesh'i."""

    def __init__(self, seed: int = 1337) -> None:
        self.a1 = 14.0 + 8.0 * unit(seed, 0x101)
        self.f1 = 1.0 / (140.0 + 60.0 * unit(seed, 0x102))
        self.a2 = 4.0 + 4.0 * unit(seed, 0x103)
        self.f2 = 1.0 / (40.0 + 20.0 * unit(seed, 0x104))
        self.phi = 2.0 * math.pi * unit(seed, 0x105)
        _LOG.info(
            "Road seed=%d: A1=%.2f f1=%.5f A2=%.2f f2=%.5f phi=%.3f",
            seed,
            self.a1,
            self.f1,
            self.a2,
            self.f2,
            self.phi,
        )

    # -- matematik -----------------------------------------------------

    def center_x(self, z: float) -> float:
        """Yol merkez cizgisinin verilen z'de x konumu."""
        return self.a1 * math.sin(z * self.f1) + self.a2 * math.sin(z * self.f2 + self.phi)

    def slope_at(self, z: float) -> float:
        """Merkez cizgisinin dx/dz turevi."""
        return (
            self.a1 * self.f1 * math.cos(z * self.f1)
            + self.a2 * self.f2 * math.cos(z * self.f2 + self.phi)
        )

    def tangent(self, z: float) -> Tuple[float, float]:
        """XZ duzleminde ileri (+z) yonunde birim teget (dx, dz)."""
        slope = self.slope_at(z)
        inverse = 1.0 / math.sqrt(1.0 + slope * slope)
        return (slope * inverse, inverse)

    def yaw_at(self, z: float) -> float:
        """Yolu +z yonunde izleyen bir nesnenin yaw acisi (derece)."""
        return math.degrees(math.atan2(self.slope_at(z), 1.0))

    @staticmethod
    def lateral_at(z: float, slope: float) -> Tuple[float, float]:
        """Yolun sagina bakan birim dik vektor (dx, dz)."""
        inverse = 1.0 / math.sqrt(1.0 + slope * slope)
        return (inverse, -slope * inverse)

    def distance_to_road(self, x: float, z: float) -> float:
        """Noktadan asfalt kenarina yaklasik dik mesafe (yol uzerinde 0)."""
        slope = self.slope_at(z)
        dx = x - self.center_x(z)
        perpendicular = abs(dx) / math.sqrt(1.0 + slope * slope)
        return max(0.0, perpendicular - WIDTH * 0.5)

    # -- mesh ----------------------------------------------------------

    def strip_mesh(self, cx: int, cz: int) -> MeshData:
        """Chunk icin asfalt + kenar cizgisi serit mesh'i (dunya uzayinda)."""
        z_start = float(cz) * CHUNK_SIZE
        rows = []
        for section in range(SECTION_COUNT + 1):
            t = section / SECTION_COUNT
            z = z_start + t * CHUNK_SIZE
            center = self.center_x(z)
            slope = self.slope_at(z)
            nx, nz = self.lateral_at(z, slope)
            half = WIDTH * 0.5
            rows.append(
                (
                    (center - nx * half, z - nz * half),
                    (center + nx * half, z + nz * half),
                    (center - nx * (half - EDGE_WIDTH), z - nz * (half - EDGE_WIDTH)),
                    (center + nx * (half - EDGE_WIDTH), z + nz * (half - EDGE_WIDTH)),
                )
            )

        mesh = MeshData()
        asphalt_triangles = 0
        for index in range(SECTION_COUNT):
            left0, right0, _il0, _ir0 = rows[index]
            left1, right1, _il1, _ir1 = rows[index + 1]
            base = len(mesh.verts)
            for point in (left0, right0, left1, right1):
                mesh.verts.append((point[0], SURFACE_Y, point[1]))
                mesh.normals.append((0.0, 1.0, 0.0))
            mesh.triangles.append((base, base + 2, base + 3))
            mesh.triangles.append((base, base + 3, base + 1))
            asphalt_triangles += 2
        mesh.groups["asphalt"] = (0, asphalt_triangles, "asphalt")

        edge_start = len(mesh.triangles)
        edge_y = SURFACE_Y + 0.005
        for index in range(SECTION_COUNT):
            for left_index, right_index in ((0, 2), (3, 1)):
                left0 = rows[index][left_index]
                left1 = rows[index + 1][left_index]
                right0 = rows[index][right_index]
                right1 = rows[index + 1][right_index]
                base = len(mesh.verts)
                for point in (left0, right0, left1, right1):
                    mesh.verts.append((point[0], edge_y, point[1]))
                    mesh.normals.append((0.0, 1.0, 0.0))
                mesh.triangles.append((base, base + 2, base + 3))
                mesh.triangles.append((base, base + 3, base + 1))
        edge_count = len(mesh.triangles) - edge_start
        mesh.groups["edge"] = (edge_start, edge_count, "edge")
        return mesh
