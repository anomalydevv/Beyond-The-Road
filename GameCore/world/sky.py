"""Col atmosferi: sicak kum sisi, gunes yonu/rengi, soluk mavi gokyuzu.

Yeni shader yok; yalnizca SurfaceShader ayarlari (set_fog, set_light ve
renk alanlari) degistirilir. `clear_color()` sahnenin arka plan rengidir.
"""

from __future__ import annotations

import math

from AnomalyEngine.logging_manager import LogManager

_LOG = LogManager.get()

FOG_COLOR = (0.78, 0.67, 0.50)
FOG_DENSITY = 0.00009  # dist^2 sis: 30 m'de ~%8, 150 m'de ~%87 (col pusu)
SUN_DIRECTION = (-0.42, -0.74, -0.30)
SUN_COLOR = (1.0, 0.93, 0.82)
SKY_COLOR = (0.58, 0.64, 0.74)
GROUND_COLOR = (0.44, 0.36, 0.24)
CLEAR_COLOR = (150, 170, 196)


class Sky:
    """Col sahnesi atmosferini yuzey shader'ina uygular."""

    def apply(self, surface) -> None:
        """Sis, gunes ve ortam renklerini verilen SurfaceShader'a yazar."""
        surface.set_fog(FOG_COLOR, FOG_DENSITY)
        surface.set_light(_normalized(SUN_DIRECTION))
        surface.sun_color = SUN_COLOR
        surface.sky_color = SKY_COLOR
        surface.ground_color = GROUND_COLOR
        _LOG.info("Sky uygulandi: sis=%s yogunluk=%.4f", FOG_COLOR, FOG_DENSITY)

    @staticmethod
    def clear_color():
        """Arka plan temizleme rengi (sicak soluk mavi)."""
        return CLEAR_COLOR


def _normalized(vector):
    length = math.sqrt(vector[0] ** 2 + vector[1] ** 2 + vector[2] ** 2)
    if length <= 1e-9:
        return (0.0, -1.0, 0.0)
    return (vector[0] / length, vector[1] / length, vector[2] / length)
