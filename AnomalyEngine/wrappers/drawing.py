"""Çizim sarmalayıcısı."""

from __future__ import annotations

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class Drawing:
    @staticmethod
    def begin() -> None:
        _LOG.debug("Drawing.begin")
        require().begin_drawing()

    @staticmethod
    def end() -> None:
        _LOG.debug("Drawing.end")
        require().end_drawing()

    @staticmethod
    def clear(red: int, green: int, blue: int, alpha: int = 255) -> None:
        _LOG.debug("Drawing.clear(%d,%d,%d,%d)", red, green, blue, alpha)
        rl = require()
        rl.clear_background(rl.Color(int(red), int(green), int(blue), int(alpha)))

    @staticmethod
    def text(
        text: str,
        x: int,
        y: int,
        size: int,
        red: int = 245,
        green: int = 245,
        blue: int = 245,
        alpha: int = 255,
    ) -> None:
        _LOG.debug("Drawing.text(%r,%d,%d,%d)", text, x, y, size)
        rl = require()
        rl.draw_text(
            str(text), int(x), int(y), int(size), rl.Color(int(red), int(green), int(blue), int(alpha))
        )

    @staticmethod
    def rectangle(
        x: int,
        y: int,
        width: int,
        height: int,
        red: int = 255,
        green: int = 255,
        blue: int = 255,
        alpha: int = 255,
    ) -> None:
        _LOG.debug("Drawing.rectangle(%d,%d,%d,%d)", x, y, width, height)
        rl = require()
        rl.draw_rectangle(
            int(x), int(y), int(width), int(height),
            rl.Color(int(red), int(green), int(blue), int(alpha)),
        )

    @staticmethod
    def begin_blend_additive() -> None:
        _LOG.debug("Drawing.begin_blend_additive")
        rl = require()
        rl.begin_blend_mode(rl.BLEND_ADDITIVE)

    @staticmethod
    def end_blend_additive() -> None:
        _LOG.debug("Drawing.end_blend_additive")
        require().end_blend_mode()
