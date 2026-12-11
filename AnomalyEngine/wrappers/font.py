"""Yüksek çözünürlüklü TTF font sarmalayıcısı."""

from __future__ import annotations

from pathlib import Path

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class Font:
    def __init__(self, path: str, base_size: int = 64) -> None:
        self._path = str(path)
        self._base_size = int(base_size)
        self._font = None

    def load(self) -> None:
        rl = require()
        self._font = rl.load_font_ex(self._path, self._base_size, None, 0)
        if self._font.texture.id == 0:
            self._font = None
            raise RuntimeError("font yuklenemedi: {0}".format(self._path))
        rl.set_texture_filter(self._font.texture, rl.TEXTURE_FILTER_BILINEAR)
        _LOG.info("Font.load %s (%dpx)", Path(self._path).name, self._base_size)

    @property
    def raw(self):
        return self._font

    def unload(self) -> None:
        if self._font is not None:
            require().unload_font(self._font)
            self._font = None
            _LOG.info("Font.unload")
