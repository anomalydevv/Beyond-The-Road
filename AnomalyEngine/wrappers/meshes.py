"""KÃ¼re/blok Ã¼retici: mesh'i oluÅŸturur, modeli kurar ve yÃ¼zey shader'Ä±nÄ± otomatik uygular."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence, Tuple

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()

Color = Tuple[int, int, int, int]


@dataclass
class Shape:
    model: object
    surface: Any
    color: Color

    def draw(
        self,
        position: Sequence[float],
        scale: float = 1.0,
        camera=None,
        axis: Sequence[float] = None,
        angle: float = 0.0,
    ) -> None:
        rl = require()
        _LOG.debug("Shape.draw(%s, scale=%s, angle=%s)", position, scale, angle)
        if camera is not None:
            self.surface.update(camera)
        origin = rl.Vector3(float(position[0]), float(position[1]), float(position[2]))
        tint = rl.Color(*self.color)
        if axis is not None:
            rl.draw_model_ex(
                self.model,
                origin,
                rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
                float(angle),
                rl.Vector3(float(scale), float(scale), float(scale)),
                tint,
            )
        else:
            rl.draw_model(self.model, origin, float(scale), tint)

    def unload(self) -> None:
        _LOG.info("Shape.unload")
        require().unload_model(self.model)


class PrimitiveFactory:
    def __init__(self, surface: Any) -> None:
        self._surface = surface
        _LOG.debug("PrimitiveFactory.__init__")

    def sphere(self, radius: float, color: Sequence[int] = (200, 198, 190, 255), rings: int = 16, slices: int = 16) -> Shape:
        rl = require()
        _LOG.debug("PrimitiveFactory.sphere(radius=%s, rings=%s, slices=%s)", radius, rings, slices)
        mesh = rl.gen_mesh_sphere(float(radius), int(rings), int(slices))
        return self._build(mesh, color)

    def block(self, width: float, height: float, length: float, color: Sequence[int] = (150, 150, 150, 255)) -> Shape:
        rl = require()
        _LOG.debug("PrimitiveFactory.block(%s, %s, %s)", width, height, length)
        mesh = rl.gen_mesh_cube(float(width), float(height), float(length))
        return self._build(mesh, color)

    def _build(self, mesh, color: Sequence[int]) -> Shape:
        rl = require()
        model = rl.load_model_from_mesh(mesh)
        self._surface.apply_to(model)
        normalized = self._color(color)
        _LOG.debug("PrimitiveFactory._build -> shader uygulandi")
        return Shape(model=model, surface=self._surface, color=normalized)

    @staticmethod
    def _color(color: Sequence[int]) -> Color:
        values = list(color)
        if len(values) == 3:
            values.append(255)
        return (
            int(values[0]),
            int(values[1]),
            int(values[2]),
            int(values[3]),
        )

