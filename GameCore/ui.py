"""Paylaşılan UI çizim yardımcıları (sade, köşeli, turuncu vurgulu)."""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from AnomalyEngine.wrappers._raylib import require

ACCENT: Tuple[int, int, int, int] = (255, 150, 70, 255)
WHITE: Tuple[int, int, int, int] = (240, 242, 245, 255)
MUTED: Tuple[int, int, int, int] = (150, 156, 168, 255)
DIM: Tuple[int, int, int, int] = (110, 116, 128, 255)
PANEL: Tuple[int, int, int, int] = (10, 12, 17, 205)
BORDER: Tuple[int, int, int, int] = (255, 255, 255, 48)

_font = None


def set_font(font) -> None:
    global _font
    _font = font


def text(value: str, x: int, y: int, size: int, color, spacing: float = 0.0) -> None:
    rl = require()
    if _font is not None and _font.raw is not None:
        rl.draw_text_ex(
            _font.raw,
            value,
            rl.Vector2(float(x), float(y)),
            float(size),
            float(spacing),
            rl.Color(*color),
        )
    else:
        rl.draw_text(value, int(x), int(y), int(size), rl.Color(*color))


def measure(value: str, size: int, spacing: float = 0.0) -> int:
    rl = require()
    if _font is not None and _font.raw is not None:
        return int(rl.measure_text_ex(_font.raw, value, float(size), float(spacing)).x)
    return rl.measure_text(value, int(size))


def draw_spaced(value: str, x: int, y: int, size: int, spacing: int, color) -> int:
    text(value, x, y, size, color, spacing)
    return measure(value, size, spacing)


def spaced_width(value: str, size: int, spacing: int) -> int:
    return measure(value, size, spacing)


def draw_centered_spaced(value: str, center_x: float, y: int, size: int, spacing: int, color) -> None:
    width = spaced_width(value, size, spacing)
    draw_spaced(value, int(center_x - width * 0.5), y, size, spacing, color)


def draw_heading(value: str, x: int, y: int, size: int = 34, color=WHITE) -> None:
    draw_spaced(value, x, y, size, 5, color)


def draw_panel(rect, fill=PANEL, border=BORDER) -> None:
    rl = require()
    rl.draw_rectangle_rec(rect, rl.Color(*fill))
    rl.draw_rectangle_lines_ex(rect, 1.0, rl.Color(*border))


def _parallelogram(rect, skew: int, fill, border) -> None:
    rl = require()
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
    fill_color = rl.Color(*fill)
    step = 2
    for offset in range(0, int(w), step):
        px = x + offset
        if px < x + skew:
            ratio = (px - x) / float(skew)
            top = y + h * (1.0 - ratio)
            bottom = y + h
        elif px > x + w - skew:
            ratio = (px - (x + w - skew)) / float(skew)
            top = y
            bottom = y + h * (1.0 - ratio)
        else:
            top = y
            bottom = y + h
        rl.draw_rectangle(int(px), int(top), step, max(1, int(bottom - top)), fill_color)

    a = rl.Vector2(x + skew, y)
    b = rl.Vector2(x + w, y)
    c = rl.Vector2(x + w - skew, y + h)
    d = rl.Vector2(x, y + h)
    line = rl.Color(*border)
    rl.draw_line(int(a.x), int(a.y), int(b.x), int(b.y), line)
    rl.draw_line(int(b.x), int(b.y), int(c.x), int(c.y), line)
    rl.draw_line(int(c.x), int(c.y), int(d.x), int(d.y), line)
    rl.draw_line(int(d.x), int(d.y), int(a.x), int(a.y), line)


def draw_button(rect, label: str, hovered: bool, skew: int = 16, enabled: bool = True) -> None:
    rl = require()
    if not enabled:
        fill, border, text = (0, 0, 0, 55), (255, 255, 255, 22), DIM
    elif hovered:
        fill, border, text = (255, 150, 70, 60), ACCENT, ACCENT
    else:
        fill, border, text = (0, 0, 0, 95), (255, 255, 255, 55), WHITE

    _parallelogram(rect, skew, fill, border)

    bar = rl.Color(*ACCENT) if hovered and enabled else rl.Color(255, 255, 255, 80)
    bar_x = int(rect.x + skew + 14)
    rl.draw_line(bar_x, int(rect.y + 12), bar_x, int(rect.y + rect.height - 12), bar)

    draw_spaced(
        label,
        int(rect.x + skew + 30),
        int(rect.y + rect.height * 0.5 - 11),
        22,
        5,
        text,
    )

    shift = 5 if hovered and enabled else 0
    arrow_x = int(rect.x + rect.width - 30 + shift)
    arrow_y = int(rect.y + rect.height * 0.5)
    arrow_color = rl.Color(*ACCENT) if hovered and enabled else rl.Color(255, 255, 255, 120)
    rl.draw_line(arrow_x, arrow_y - 7, arrow_x + 8, arrow_y, arrow_color)
    rl.draw_line(arrow_x + 8, arrow_y, arrow_x, arrow_y + 7, arrow_color)


def draw_row(rect, label: str, selected: bool, hovered: bool) -> None:
    rl = require()
    if selected:
        rl.draw_rectangle_rec(rect, rl.Color(255, 150, 70, 45))
        rl.draw_rectangle_lines_ex(rect, 1.0, rl.Color(*ACCENT))
        rl.draw_rectangle(int(rect.x), int(rect.y), 3, int(rect.height), rl.Color(*ACCENT))
        color = ACCENT
    elif hovered:
        rl.draw_rectangle_rec(rect, rl.Color(255, 255, 255, 16))
        rl.draw_rectangle_lines_ex(rect, 1.0, rl.Color(255, 255, 255, 60))
        color = WHITE
    else:
        rl.draw_rectangle_rec(rect, rl.Color(0, 0, 0, 75))
        rl.draw_rectangle_lines_ex(rect, 1.0, rl.Color(255, 255, 255, 32))
        color = WHITE
    draw_spaced(label, int(rect.x + 20), int(rect.y + rect.height * 0.5 - 9), 18, 3, color)


def draw_toggle(rect, value: bool, hovered: bool) -> None:
    rl = require()
    track = rl.Color(255, 150, 70, 190) if value else rl.Color(0, 0, 0, 140)
    border = rl.Color(*ACCENT) if value or hovered else rl.Color(255, 255, 255, 70)
    rl.draw_rectangle_rec(rect, track)
    rl.draw_rectangle_lines_ex(rect, 1.0, border)
    knob_h = rect.height - 8
    knob_w = knob_h
    knob_x = rect.x + rect.width - knob_w - 4 if value else rect.x + 4
    rl.draw_rectangle(int(knob_x), int(rect.y + 4), int(knob_w), int(knob_h), rl.Color(240, 242, 245, 255))


def point_in(rect, x: float, y: float) -> bool:
    return rect.x <= x <= rect.x + rect.width and rect.y <= y <= rect.y + rect.height
