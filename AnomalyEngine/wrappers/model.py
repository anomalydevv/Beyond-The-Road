"""OBJ / glTF / GLB model yükleyici (Blender dışa aktarımları için).

raylib FBX yüklemez. Blender'dan glTF 2.0 (.glb/.gltf) veya Wavefront (.obj)
olarak dışa aktar; bu yükleyici onları doğrudan kullanır.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Sequence

from ..logging_manager import LogManager
from ..physics.math3d import quat_rotate, quat_to_axis_angle
from ._raylib import require

_LOG = LogManager.get()

_SUPPORTED = {".obj", ".gltf", ".glb", ".iqm", ".m3d", ".vox"}
_ROOT = Path(__file__).resolve().parents[2]


def _scale_vec(value, scale):
    if isinstance(scale, (int, float)):
        return (value[0] * scale, value[1] * scale, value[2] * scale)
    return (value[0] * scale[0], value[1] * scale[1], value[2] * scale[2])


@dataclass
class ModelInstance:
    model: object
    surface: Any
    material: Any
    path: str
    _bounds: Optional[tuple] = field(default=None, init=False, repr=False)
    _warned_wires: bool = field(default=False, init=False, repr=False)

    def draw(
        self,
        position: Sequence[float],
        scale: float = 1.0,
        camera=None,
        axis: Optional[Sequence[float]] = None,
        angle: float = 0.0,
    ) -> None:
        rl = require()
        _LOG.debug("ModelInstance.draw(%s, scale=%s, angle=%s)", position, scale, angle)
        if camera is not None:
            self.surface.update(camera)
        self.surface.update_material(self.material)
        origin = rl.Vector3(float(position[0]), float(position[1]), float(position[2]))
        if axis is not None:
            rl.draw_model_ex(
                self.model,
                origin,
                rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
                float(angle),
                rl.Vector3(float(scale), float(scale), float(scale)),
                rl.WHITE,
            )
        else:
            rl.draw_model(self.model, origin, float(scale), rl.WHITE)

    def draw_rotated(
        self,
        position: Sequence[float],
        scale=1.0,
        camera=None,
        orientation: Sequence[float] = (0.0, 0.0, 0.0, 1.0),
        pivot: Sequence[float] = (0.0, 0.0, 0.0),
        tint=None,
    ) -> None:
        """Modeli keyfi kuaterniyonla, verilen yerel pivot etrafinda cizer."""
        rl = require()
        if camera is not None:
            self.surface.update(camera)
        self.surface.update_material(self.material)
        axis, angle = quat_to_axis_angle(orientation)
        scaled_pivot = _scale_vec(pivot, scale)
        offset = quat_rotate(orientation, scaled_pivot)
        draw_position = (
            float(position[0]) - offset[0],
            float(position[1]) - offset[1],
            float(position[2]) - offset[2],
        )
        scale_vec = _scale_vec((1.0, 1.0, 1.0), scale)
        rl.draw_model_ex(
            self.model,
            rl.Vector3(*draw_position),
            rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
            float(angle),
            rl.Vector3(float(scale_vec[0]), float(scale_vec[1]), float(scale_vec[2])),
            tint if tint is not None else rl.WHITE,
        )

    def draw_wires_rotated(
        self,
        position: Sequence[float],
        scale=1.0,
        camera=None,
        orientation: Sequence[float] = (0.0, 0.0, 0.0, 1.0),
        pivot: Sequence[float] = (0.0, 0.0, 0.0),
        tint=(0, 255, 0, 255),
    ) -> None:
        """Ayni donus/pivot ile tel kafes cizer; yoksa tintli duz cizime duser."""
        rl = require()
        axis, angle = quat_to_axis_angle(orientation)
        scaled_pivot = _scale_vec(pivot, scale)
        offset = quat_rotate(orientation, scaled_pivot)
        draw_position = (
            float(position[0]) - offset[0],
            float(position[1]) - offset[1],
            float(position[2]) - offset[2],
        )
        scale_vec = _scale_vec((1.0, 1.0, 1.0), scale)
        color = rl.Color(int(tint[0]), int(tint[1]), int(tint[2]), int(tint[3]))
        if hasattr(rl, "draw_model_wires_ex"):
            rl.draw_model_wires_ex(
                self.model,
                rl.Vector3(*draw_position),
                rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
                float(angle),
                rl.Vector3(float(scale_vec[0]), float(scale_vec[1]), float(scale_vec[2])),
                color,
            )
            return
        if not self._warned_wires:
            self._warned_wires = True
            _LOG.warning(
                "draw_model_wires_ex yok; tel kafes tintli cizimle yaklasiyor: %s",
                self.path,
            )
        self.draw_rotated(position, scale, camera, orientation, pivot, tint=color)

    def bounds(self):
        """Modelin yerel (dunya degil) eksen hizali kutusu (min, max)."""
        if self._bounds is None:
            rl = require()
            box = rl.get_model_bounding_box(self.model)
            self._bounds = (
                (float(box.min.x), float(box.min.y), float(box.min.z)),
                (float(box.max.x), float(box.max.y), float(box.max.z)),
            )
        return self._bounds

    @property
    def triangle_count(self) -> int:
        try:
            total = 0
            for index in range(int(getattr(self.model, "meshCount", 0))):
                total += int(self.model.meshes[index].triangleCount)
            return total
        except (AttributeError, TypeError, IndexError, ValueError):
            return 0

    def unload(self) -> None:
        _LOG.info("ModelInstance.unload %s", self.path)
        require().unload_model(self.model)


class ModelLoader:
    def __init__(self, surface: Any) -> None:
        self._surface = surface
        _LOG.debug("ModelLoader.__init__")

    def load(self, path: str, material: Any = None) -> ModelInstance:
        resolved = self._resolve(path)
        suffix = resolved.suffix.lower()
        if suffix == ".fbx":
            raise RuntimeError(
                "FBX raylib tarafindan desteklenmiyor. Blender'da File > Export > "
                "glTF 2.0 (.glb) veya Wavefront (.obj) secin."
            )
        if suffix not in _SUPPORTED:
            raise RuntimeError(
                "Desteklenmeyen model formati: {0}. Desteklenen: {1}".format(
                    suffix or "(yok)", ", ".join(sorted(_SUPPORTED))
                )
            )

        rl = require()
        _LOG.info("ModelLoader.load %s", resolved)
        model = rl.load_model(str(resolved))
        if not rl.is_model_valid(model) or getattr(model, "meshCount", 0) <= 0:
            raise RuntimeError("model yuklenemedi veya bos: {0}".format(resolved))

        if material is None:
            from ..materials import Material

            material = Material()
        self._surface.apply_material_to(model, material)
        return ModelInstance(
            model=model, surface=self._surface, material=material, path=str(resolved)
        )

    @staticmethod
    def _resolve(path: str) -> Path:
        candidate = Path(path)
        if candidate.is_absolute():
            resolved = candidate
        else:
            resolved = _ROOT / candidate
            if not resolved.exists():
                resolved = _ROOT / "assets" / candidate
        if not resolved.exists():
            raise FileNotFoundError("model bulunamadi: {0}".format(resolved))
        return resolved
