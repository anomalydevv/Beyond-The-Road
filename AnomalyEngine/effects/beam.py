"""Işın/lazer shader efekti (Shader sarmalayıcısı üzerine kurulu)."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence, Tuple

from ..logging_manager import LogManager
from ..wrappers import Drawing, Shader
from ..wrappers._raylib import require

_LOG = LogManager.get()
_SHADER_DIR = Path(__file__).resolve().parents[1] / "shaders"


class BeamShader:
    """Kamera-uzayında iki nokta arasına çizilen enerji ışını.

    Kullanım:
        beam = BeamShader(); beam.load()
        beam.draw((100, 200), (800, 320), time=elapsed)
        beam.unload()
    """

    def __init__(self) -> None:
        vertex = (_SHADER_DIR / "beam.vs").read_text(encoding="utf-8")
        fragment = (_SHADER_DIR / "beam.fs").read_text(encoding="utf-8")
        self._shader = Shader(vertex, fragment)
        self._loaded = False
        _LOG.debug("BeamShader.__init__")

    def load(self) -> None:
        self._shader.load()
        self._loaded = True
        _LOG.info("BeamShader yuklendi")

    def unload(self) -> None:
        self._shader.unload()
        self._loaded = False
        _LOG.info("BeamShader kaldirildi")

    def draw(
        self,
        origin: Tuple[float, float],
        target: Tuple[float, float],
        width: float = 3.0,
        glow: float = 24.0,
        color: Sequence[int] = (255, 140, 80, 255),
        intensity: float = 1.0,
        time: float = 0.0,
    ) -> None:
        if not self._loaded:
            raise RuntimeError("BeamShader yuklenmedi; once load() cagirin")
        rl = require()
        screen_w, screen_h = rl.get_screen_width(), rl.get_screen_height()
        _LOG.debug("BeamShader.draw(%s -> %s)", origin, target)

        rgba = self._normalize_color(color)
        self._shader.begin()
        try:
            self._shader.set_vec2("u_resolution", screen_w, screen_h)
            self._shader.set_vec2("u_origin", origin[0], origin[1])
            self._shader.set_vec2("u_target", target[0], target[1])
            self._shader.set_float("u_width", width)
            self._shader.set_float("u_glow", glow)
            self._shader.set_float("u_time", time)
            self._shader.set_float("u_intensity", intensity)
            self._shader.set_vec4(
                "u_color", rgba[0], rgba[1], rgba[2], rgba[3]
            )
            Drawing.begin_blend_additive()
            Drawing.rectangle(0, 0, screen_w, screen_h, 0, 0, 0, 0)
            Drawing.end_blend_additive()
        finally:
            self._shader.end()

    @staticmethod
    def _normalize_color(color: Sequence[int]) -> Tuple[float, float, float, float]:
        values = list(color)
        if len(values) == 3:
            values.append(255)
        return tuple(max(0.0, min(1.0, float(v) / 255.0)) for v in values[:4])
