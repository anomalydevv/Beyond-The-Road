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

    @staticmethod
    def begin_blend_alpha() -> None:
        """Saydam (alfa) karisimli cizim modu: cam gibi yarim saydam parcalar."""
        _LOG.debug("Drawing.begin_blend_alpha")
        rl = require()
        rl.begin_blend_mode(rl.BLEND_ALPHA)

    @staticmethod
    def end_blend_alpha() -> None:
        _LOG.debug("Drawing.end_blend_alpha")
        require().end_blend_mode()

    @staticmethod
    def line_3d(start, end, red: int = 255, green: int = 255, blue: int = 255, alpha: int = 255) -> None:
        rl = require()
        rl.draw_line_3d(
            rl.Vector3(float(start[0]), float(start[1]), float(start[2])),
            rl.Vector3(float(end[0]), float(end[1]), float(end[2])),
            rl.Color(int(red), int(green), int(blue), int(alpha)),
        )

    @staticmethod
    def lines_3d(segments, red: int = 255, green: int = 255, blue: int = 255, alpha: int = 255) -> None:
        """Coklu 3D cizgi parcasini tek rlgl batch'inde cizer (hizli yol).

        `segments` her ogesi (baslangic, bitis) olan bir listedir; tum parcalar
        ayni rengi paylasir. Tek tek `line_3d` cagrilarinin yerine tel/ot gibi
        kalabalik cizgilerde kullanilir.
        """
        items = list(segments)
        if not items:
            return
        rl = require()
        rl.rl_begin(rl.RL_LINES)
        rl.rl_color4ub(int(red), int(green), int(blue), int(alpha))
        for start, end in items:
            rl.rl_vertex3f(float(start[0]), float(start[1]), float(start[2]))
            rl.rl_vertex3f(float(end[0]), float(end[1]), float(end[2]))
        rl.rl_end()

    @staticmethod
    def line(x1: float, y1: float, x2: float, y2: float, red: int = 255, green: int = 255, blue: int = 255, alpha: int = 255) -> None:
        require().draw_line(int(x1), int(y1), int(x2), int(y2), require().Color(int(red), int(green), int(blue), int(alpha)))

    @staticmethod
    def rect_outline(
        x: float, y: float, width: float, height: float, thickness: float = 1.0,
        red: int = 255, green: int = 255, blue: int = 255, alpha: int = 255,
    ) -> None:
        rl = require()
        rl.draw_rectangle_lines_ex(
            rl.Rectangle(float(x), float(y), float(width), float(height)),
            float(thickness),
            rl.Color(int(red), int(green), int(blue), int(alpha)),
        )

    @staticmethod
    def text_font(font, value: str, x: float, y: float, size: float, spacing: float,
                  red: int = 255, green: int = 255, blue: int = 255, alpha: int = 255) -> None:
        rl = require()
        color = rl.Color(int(red), int(green), int(blue), int(alpha))
        if font is None:
            rl.draw_text(str(value), int(x), int(y), int(size), color)
        else:
            rl.draw_text_ex(font, str(value), rl.Vector2(float(x), float(y)), float(size), float(spacing), color)

    @staticmethod
    def measure_font(font, value: str, size: float, spacing: float) -> int:
        rl = require()
        if font is None:
            return int(rl.measure_text(str(value), int(size)))
        return int(rl.measure_text_ex(font, str(value), float(size), float(spacing)).x)
