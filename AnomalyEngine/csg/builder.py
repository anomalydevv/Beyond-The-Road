"""Pratik CSG kurucusu: brush ekle/kes, sonunda grup bilgili MeshData uretir.

Ornek:
    builder = CsgBuilder()
    builder.add_box((0, 1.5, 0), (6, 3, 4), group="wall")
    builder.cut_box((0, 1.0, 2.0), (1.0, 2.0, 0.4))
    mesh = builder.build()
"""

from __future__ import annotations

from typing import List, Sequence, Tuple

from ..logging_manager import LogManager
from .brush import Brush, box, cone, cylinder, sphere, wedge
from .mesh import MeshData
from .operations import build

_LOG = LogManager.get()


class CsgBuilder:
    def __init__(self) -> None:
        self._brushes: List[Tuple[Brush, str]] = []
        self._cutters: List[Brush] = []

    # -- ekleme --------------------------------------------------------

    def add_box(
        self,
        center: Sequence[float],
        size: Sequence[float],
        group: str = "body",
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        self.add_brush(box(center, size, rotation_deg), group)

    def add_cylinder(
        self,
        center: Sequence[float],
        radius: float,
        height: float,
        group: str = "body",
        segments: int = 16,
        axis: str = "y",
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        self.add_brush(cylinder(center, radius, height, segments, axis, rotation_deg), group)

    def add_sphere(
        self,
        center: Sequence[float],
        radius: float,
        group: str = "body",
        segments: int = 16,
        rings: int = 8,
    ) -> None:
        self.add_brush(sphere(center, radius, segments, rings), group)

    def add_cone(
        self,
        center: Sequence[float],
        radius: float,
        height: float,
        group: str = "body",
        segments: int = 16,
        axis: str = "y",
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        self.add_brush(cone(center, radius, height, segments, axis, rotation_deg), group)

    def add_wedge(
        self,
        center: Sequence[float],
        size: Sequence[float],
        group: str = "body",
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        self.add_brush(wedge(center, size, rotation_deg), group)

    def add_brush(self, brush: Brush, group: str = "body") -> None:
        _LOG.debug("CsgBuilder.add_brush(group=%s, faces=%d)", group, len(brush.faces))
        self._brushes.append((brush, str(group)))

    # -- kesme ---------------------------------------------------------

    def cut_box(
        self,
        center: Sequence[float],
        size: Sequence[float],
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        self.cut_brush(box(center, size, rotation_deg))

    def cut_cylinder(
        self,
        center: Sequence[float],
        radius: float,
        height: float,
        segments: int = 16,
        axis: str = "y",
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    ) -> None:
        self.cut_brush(cylinder(center, radius, height, segments, axis, rotation_deg))

    def cut_sphere(
        self,
        center: Sequence[float],
        radius: float,
        segments: int = 16,
        rings: int = 8,
    ) -> None:
        self.cut_brush(sphere(center, radius, segments, rings))

    def cut_brush(self, brush: Brush) -> None:
        _LOG.debug("CsgBuilder.cut_brush(faces=%d)", len(brush.faces))
        self._cutters.append(brush)

    # -- uretim --------------------------------------------------------

    def build(self) -> MeshData:
        if not self._brushes:
            _LOG.warning("CsgBuilder.build: pozitif brush yok, bos mesh donuyor")
            return MeshData()
        return build(self._brushes, self._cutters)
