"""Unity benzeri yÃ¼zey materyali: base color + metallic + roughness + normal map."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence, Tuple

from ..logging_manager import LogManager
from ..wrappers._raylib import require
from ..wrappers.texture import texture_filter_point

_LOG = LogManager.get()

Color = Tuple[int, int, int, int]


class Material:
    def __init__(
        self,
        base_color: Optional[Sequence[int]] = (255, 255, 255, 255),
        metallic: float = 0.0,
        roughness: float = 0.5,
        normal_strength: float = 1.0,
        albedo_path: Optional[str] = None,
        normal_path: Optional[str] = None,
    ) -> None:
        self.base_color: Optional[Color] = self._normalize(base_color) if base_color is not None else None
        self.metallic = float(metallic)
        self.roughness = float(roughness)
        self.normal_strength = float(normal_strength)
        self.albedo_path = str(albedo_path) if albedo_path else None
        self.normal_path = str(normal_path) if normal_path else None
        self._albedo = None
        self._normal = None
        self._loaded = False

    def load(self) -> None:
        if self._loaded:
            return
        rl = require()
        if self.albedo_path:
            self._albedo = rl.load_texture(self.albedo_path)
            if int(self._albedo.id) != 0:
                # Pixel-art dokular keskin kalsin: nearest/point filtre.
                rl.set_texture_filter(self._albedo, texture_filter_point())
        if self.normal_path:
            self._normal = rl.load_texture(self.normal_path)
        self._loaded = True
        _LOG.info(
            "Material.load albedo=%s normal=%s metallic=%.2f roughness=%.2f",
            bool(self.albedo_path),
            bool(self.normal_path),
            self.metallic,
            self.roughness,
        )

    def bind_to(self, ray_material) -> None:
        self.load()
        rl = require()
        albedo_map = ray_material.maps[rl.MATERIAL_MAP_ALBEDO]
        if self.base_color is not None:
            albedo_map.color = rl.Color(*self.base_color)
        if self._albedo is not None:
            albedo_map.texture = self._albedo
        if self._normal is not None:
            ray_material.maps[rl.MATERIAL_MAP_NORMAL].texture = self._normal

    def apply_uniforms(self, shader) -> None:
        shader.set_float("u_metallic", self.metallic)
        shader.set_float("u_roughness", self.roughness)
        shader.set_float("u_normalStrength", self.normal_strength)
        shader.set_float("u_useNormal", 1.0 if self._normal is not None else 0.0)

    def unload(self) -> None:
        rl = require()
        if self._albedo is not None:
            rl.unload_texture(self._albedo)
            self._albedo = None
        if self._normal is not None:
            rl.unload_texture(self._normal)
            self._normal = None
        self._loaded = False
        _LOG.info("Material.unload")

    @staticmethod
    def _normalize(color: Sequence[int]) -> Color:
        values = list(color)
        if len(values) == 3:
            values.append(255)
        return (int(values[0]), int(values[1]), int(values[2]), int(values[3]))

