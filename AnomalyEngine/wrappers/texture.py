"""Raylib doku sarmalayicisi; pixel-art icin point (nearest) filtre varsayilan.

Kullanim:
    texture = Texture(path).load()            # yukle
    texture = Texture().load(path, point_filter=False)
    texture.raw                               # raylib Texture2D
    texture.unload()

Point filtre degeri surumden guvenle okunur: pyray bazi surumlerde
``TEXTURE_FILTER_POINT`` bazi surumlerde ``RL_TEXTURE_FILTER_POINT`` sunar.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


def texture_filter_point() -> int:
    """Raylib surumundeki point (nearest) filtre sabitini cozer."""
    rl = require()
    for name in ("TEXTURE_FILTER_POINT", "RL_TEXTURE_FILTER_POINT"):
        value = getattr(rl, name, None)
        if value is not None:
            return int(value)
    enum = getattr(rl, "TextureFilter", None)
    if enum is not None:
        value = getattr(enum, "TEXTURE_FILTER_POINT", None)
        if value is not None:
            return int(value)
    raise RuntimeError("raylib TEXTURE_FILTER_POINT sabiti bulunamadi")


class Texture:
    """Yuklenmis raylib Texture2D tutar; varsayilan olarak point filtre uygular."""

    def __init__(self, path: str = "", point_filter: bool = True) -> None:
        self._path = str(path)
        self._point_filter = bool(point_filter)
        self._texture = None

    def load(
        self,
        path: Optional[str] = None,
        point_filter: Optional[bool] = None,
    ) -> "Texture":
        """Dokuyu yukler; ``Texture(path).load()`` veya ``Texture().load(path)``."""
        if path is not None:
            self._path = str(path)
        if point_filter is not None:
            self._point_filter = bool(point_filter)
        if self._texture is not None:
            return self
        if not self._path:
            raise ValueError("Texture.load: dosya yolu bos")
        rl = require()
        texture = rl.load_texture(self._path)
        if int(texture.id) == 0:
            raise RuntimeError("doku yuklenemedi: {0}".format(self._path))
        if self._point_filter:
            rl.set_texture_filter(texture, texture_filter_point())
        self._texture = texture
        _LOG.info(
            "Texture.load %s (%dx%d, point=%s)",
            Path(self._path).name,
            int(texture.width),
            int(texture.height),
            self._point_filter,
        )
        return self

    @property
    def raw(self):
        return self._texture

    def unload(self) -> None:
        if self._texture is not None:
            require().unload_texture(self._texture)
            self._texture = None
            _LOG.info("Texture.unload")
