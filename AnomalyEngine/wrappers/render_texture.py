"""Render texture sarmalayıcısı (off-screen 3D çizim)."""

from __future__ import annotations

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class RenderTexture:
    def __init__(self, width: int, height: int) -> None:
        self.width = int(width)
        self.height = int(height)
        self._target = None

    def load(self) -> None:
        rl = require()
        self._target = rl.load_render_texture(self.width, self.height)
        rl.set_texture_filter(self._target.texture, rl.TEXTURE_FILTER_BILINEAR)
        _LOG.info("RenderTexture.load %dx%d", self.width, self.height)

    def begin(self) -> None:
        require().begin_texture_mode(self._target)

    def end(self) -> None:
        require().end_texture_mode()

    def draw(self, destination) -> None:
        rl = require()
        source = rl.Rectangle(0.0, 0.0, float(self.width), float(-self.height))
        rl.draw_texture_pro(
            self._target.texture, source, destination, rl.Vector2(0.0, 0.0), 0.0, rl.WHITE
        )

    def unload(self) -> None:
        if self._target is not None:
            require().unload_render_texture(self._target)
            self._target = None
            _LOG.info("RenderTexture.unload")
