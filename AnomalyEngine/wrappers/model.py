"""OBJ / glTF / GLB model yükleyici (Blender dışa aktarımları için).

raylib FBX yüklemez. Blender'dan glTF 2.0 (.glb/.gltf) veya Wavefront (.obj)
olarak dışa aktar; bu yükleyici onları doğrudan kullanır.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Sequence

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()

_SUPPORTED = {".obj", ".gltf", ".glb", ".iqm", ".m3d", ".vox"}
_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class ModelInstance:
    model: object
    surface: Any
    material: Any
    path: str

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
