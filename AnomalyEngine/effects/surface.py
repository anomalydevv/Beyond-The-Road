"""Ucuz (tek geÃ§iÅŸ) gerÃ§ekÃ§i yÃ¼zey shader'Ä±: gÃ¼neÅŸ + hemispheric ambient + spec + rim + sis."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from ..logging_manager import LogManager
from ..wrappers import Shader
from ..wrappers._raylib import require

_LOG = LogManager.get()
_SHADER_DIR = Path(__file__).resolve().parents[1] / "shaders"


class SurfaceShader:
    def __init__(self) -> None:
        vertex = (_SHADER_DIR / "surface.vs").read_text(encoding="utf-8")
        fragment = (_SHADER_DIR / "surface.fs").read_text(encoding="utf-8")
        self._shader = Shader(vertex, fragment)
        self._loaded = False
        self.sun = (-0.45, -0.8, -0.35)
        self.sun_color = (1.0, 0.96, 0.88)
        self.sky_color = (0.42, 0.50, 0.62)
        self.ground_color = (0.18, 0.16, 0.14)
        self.fog_color = (0.55, 0.62, 0.72)
        self.fog_density = 0.012
        self._camera_key = None
        self._material_key = None
        _LOG.debug("SurfaceShader.__init__")

    def load(self) -> None:
        self._shader.load()
        rl = require()
        raw = self._shader.raw
        raw.locs[rl.SHADER_LOC_MAP_NORMAL] = rl.get_shader_location(raw, "texture1")
        self._camera_key = None
        self._material_key = None
        self._loaded = True
        _LOG.info("SurfaceShader yuklendi")

    def apply_material_to(self, model, material) -> None:
        self._require_loaded()
        _LOG.debug("SurfaceShader.apply_material_to (materialCount=%s)", model.materialCount)
        for index in range(model.materialCount):
            ray_material = model.materials[index]
            ray_material.shader = self._shader.raw
            material.bind_to(ray_material)

    def apply_to(self, model) -> None:
        from ..materials import Material

        self.apply_material_to(model, Material())

    def update_material(self, material) -> None:
        self._require_loaded()
        # Ayni uniform degerleri tekrar tekrar GPU'ya yazilmaz; sicak cizim
        # yolunda onemli CPU tasarrufu saglar.
        key = (
            float(material.metallic),
            float(material.roughness),
            float(material.normal_strength),
            getattr(material, "_normal", None) is not None,
        )
        if key == self._material_key:
            return
        self._material_key = key
        material.apply_uniforms(self._shader)

    def update(self, camera) -> None:
        self._require_loaded()
        raw_camera = getattr(camera, "raw", camera)
        position = raw_camera.position
        key = (float(position.x), float(position.y), float(position.z))
        if key == self._camera_key:
            return
        self._camera_key = key
        self._shader.set_vec3("u_camera", position.x, position.y, position.z)
        self._shader.set_vec3("u_sun", *self.sun)
        self._shader.set_vec3("u_sunColor", *self.sun_color)
        self._shader.set_vec3("u_skyColor", *self.sky_color)
        self._shader.set_vec3("u_groundColor", *self.ground_color)
        self._shader.set_vec3("u_fogColor", *self.fog_color)
        self._shader.set_float("u_fogDensity", self.fog_density)

    def set_light(self, sun: Sequence[float]) -> None:
        _LOG.debug("SurfaceShader.set_light(%s)", sun)
        self.sun = (float(sun[0]), float(sun[1]), float(sun[2]))
        self._camera_key = None

    def set_fog(self, color: Sequence[float], density: float) -> None:
        _LOG.debug("SurfaceShader.set_fog(%s, %s)", color, density)
        self.fog_color = (float(color[0]), float(color[1]), float(color[2]))
        self.fog_density = float(density)
        self._camera_key = None

    def unload(self) -> None:
        self._shader.unload()
        self._loaded = False
        _LOG.info("SurfaceShader kaldirildi")

    def _require_loaded(self) -> None:
        if not self._loaded:
            raise RuntimeError("SurfaceShader yuklenmedi; once load() cagirin")

