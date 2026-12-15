"""Küre/blok üretici: mesh'i oluşturur, modeli kurar, materyal+shader'ı otomatik uygular."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Sequence

from ..logging_manager import LogManager
from ..physics.math3d import quat_rotate, quat_to_axis_angle
from ._raylib import require

_LOG = LogManager.get()


@dataclass
class Shape:
    model: object
    surface: Any
    material: Any

    def draw(
        self,
        position: Sequence[float],
        scale=1.0,
        camera=None,
        axis: Optional[Sequence[float]] = None,
        angle: float = 0.0,
    ) -> None:
        rl = require()
        _LOG.debug("Shape.draw(%s, scale=%s, angle=%s)", position, scale, angle)
        if camera is not None:
            self.surface.update(camera)
        self.surface.update_material(self.material)
        origin = rl.Vector3(float(position[0]), float(position[1]), float(position[2]))
        if isinstance(scale, (int, float)):
            scale_vec = (float(scale), float(scale), float(scale))
            uniform = True
        else:
            scale_vec = (float(scale[0]), float(scale[1]), float(scale[2]))
            uniform = False
        if axis is None and uniform:
            rl.draw_model(self.model, origin, scale_vec[0], rl.WHITE)
        else:
            axis_vec = axis if axis is not None else (0.0, 1.0, 0.0)
            rl.draw_model_ex(
                self.model,
                origin,
                rl.Vector3(float(axis_vec[0]), float(axis_vec[1]), float(axis_vec[2])),
                float(angle),
                rl.Vector3(*scale_vec),
                rl.WHITE,
            )

    def unload(self) -> None:
        _LOG.info("Shape.unload")
        require().unload_model(self.model)

    def draw_rotated(
        self,
        position,
        scale,
        camera,
        orientation,
        pivot=(0.0, 0.0, 0.0),
        tint=None,
    ) -> None:
        """Modeli keyfi bir kuaterniyonla, verilen yerel pivot etrafinda cizer."""
        rl = require()
        if camera is not None:
            self.surface.update(camera)
        self.surface.update_material(self.material)
        axis, angle = quat_to_axis_angle(orientation)
        scaled_pivot = _scale_vec(pivot, scale)
        offset = quat_rotate(orientation, scaled_pivot)
        draw_position = (position[0] - offset[0], position[1] - offset[1], position[2] - offset[2])
        scale_vec = _scale_vec((1.0, 1.0, 1.0), scale)
        rl.draw_model_ex(
            self.model,
            rl.Vector3(float(draw_position[0]), float(draw_position[1]), float(draw_position[2])),
            rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
            float(angle),
            rl.Vector3(float(scale_vec[0]), float(scale_vec[1]), float(scale_vec[2])),
            tint or rl.WHITE,
        )

    def draw_wires_rotated(
        self,
        position,
        scale,
        camera,
        orientation,
        pivot=(0.0, 0.0, 0.0),
        tint=(0, 255, 0, 255),
    ) -> None:
        """Ayni donus/pivot ile tel kafes (outline) cizer."""
        rl = require()
        axis, angle = quat_to_axis_angle(orientation)
        scaled_pivot = _scale_vec(pivot, scale)
        offset = quat_rotate(orientation, scaled_pivot)
        draw_position = (position[0] - offset[0], position[1] - offset[1], position[2] - offset[2])
        scale_vec = _scale_vec((1.0, 1.0, 1.0), scale)
        color = rl.Color(int(tint[0]), int(tint[1]), int(tint[2]), int(tint[3]))
        if hasattr(rl, "draw_model_wires_ex"):
            rl.draw_model_wires_ex(
                self.model,
                rl.Vector3(float(draw_position[0]), float(draw_position[1]), float(draw_position[2])),
                rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
                float(angle),
                rl.Vector3(float(scale_vec[0]), float(scale_vec[1]), float(scale_vec[2])),
                color,
            )
        elif hasattr(rl, "draw_model_wires"):
            uniform = scale if isinstance(scale, (int, float)) else float(scale[0])
            rl.draw_model_wires(
                self.model,
                rl.Vector3(float(position[0]), float(position[1]), float(position[2])),
                float(uniform),
                color,
            )


def _scale_vec(value, scale):
    if isinstance(scale, (int, float)):
        return (value[0] * scale, value[1] * scale, value[2] * scale)
    return (value[0] * scale[0], value[1] * scale[1], value[2] * scale[2])


class PrimitiveFactory:
    def __init__(self, surface: Any) -> None:
        self._surface = surface
        _LOG.debug("PrimitiveFactory.__init__")

    def sphere(
        self,
        radius: float,
        material: Any = None,
        color: Sequence[int] = (200, 198, 190, 255),
        rings: int = 16,
        slices: int = 16,
    ) -> Shape:
        rl = require()
        _LOG.debug("PrimitiveFactory.sphere(radius=%s, rings=%s, slices=%s)", radius, rings, slices)
        mesh = rl.gen_mesh_sphere(float(radius), int(rings), int(slices))
        return self._build(mesh, material or self._default_material(color))

    def cylinder(
        self,
        radius: float,
        height: float,
        material: Any = None,
        color: Sequence[int] = (150, 150, 150, 255),
        slices: int = 24,
    ) -> Shape:
        rl = require()
        _LOG.debug("PrimitiveFactory.cylinder(%s, %s)", radius, height)
        mesh = rl.gen_mesh_cylinder(float(radius), float(height), int(slices))
        return self._build(mesh, material or self._default_material(color))

    def block(
        self,
        width: float,
        height: float,
        length: float,
        material: Any = None,
        color: Sequence[int] = (150, 150, 150, 255),
    ) -> Shape:
        rl = require()
        _LOG.debug("PrimitiveFactory.block(%s, %s, %s)", width, height, length)
        mesh = rl.gen_mesh_cube(float(width), float(height), float(length))
        return self._build(mesh, material or self._default_material(color))

    def _build(self, mesh, material) -> Shape:
        rl = require()
        model = rl.load_model_from_mesh(mesh)
        self._surface.apply_material_to(model, material)
        _LOG.debug("PrimitiveFactory._build -> material + shader uygulandi")
        return Shape(model=model, surface=self._surface, material=material)

    @staticmethod
    def _default_material(color: Sequence[int]):
        from ..materials import Material

        return Material(base_color=color)

