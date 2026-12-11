"""Paylaşılan UI çizim yardımcıları (AnomalyEngine sarmalayıcıları üzerinden)."""

from __future__ import annotations

from typing import Tuple

from AnomalyEngine.wrappers import Drawing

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


def _font_raw():
    if _font is not None and _font.raw is not None:
        return _font.raw
    return None


def text(value: str, x: int, y: int, size: int, color, spacing: float = 0.0) -> None:
    Drawing.text_font(_font_raw(), value, x, y, size, spacing, *color)


def measure(value: str, size: int, spacing: float = 0.0) -> int:
    return Drawing.measure_font(_font_raw(), value, size, spacing)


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
    Drawing.rectangle(rect.x, rect.y, rect.width, rect.height, *fill)
    Drawing.rect_outline(rect.x, rect.y, rect.width, rect.height, 1.0, *border)


def _parallelogram(rect, skew: int, fill, border) -> None:
    x, y, w, h = rect.x, rect.y, rect.width, rect.height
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
        Drawing.rectangle(px, top, step, max(1, int(bottom - top)), *fill)

    Drawing.line(x + skew, y, x + w, y, *border)
    Drawing.line(x + w, y, x + w - skew, y + h, *border)
    Drawing.line(x + w - skew, y + h, x, y + h, *border)
    Drawing.line(x, y + h, x + skew, y, *border)


def draw_button(rect, label: str, hovered: bool, skew: int = 16, enabled: bool = True) -> None:
    if not enabled:
        fill, border, text_color = (0, 0, 0, 55), (255, 255, 255, 22), DIM
    elif hovered:
        fill, border, text_color = (255, 150, 70, 60), ACCENT, ACCENT
    else:
        fill, border, text_color = (0, 0, 0, 95), (255, 255, 255, 55), WHITE

    _parallelogram(rect, skew, fill, border)

    bar = ACCENT if hovered and enabled else (255, 255, 255, 80)
    bar_x = rect.x + skew + 14
    Drawing.line(bar_x, rect.y + 12, bar_x, rect.y + rect.height - 12, *bar)

    draw_spaced(label, int(rect.x + skew + 30), int(rect.y + rect.height * 0.5 - 11), 22, 5, text_color)

    shift = 5 if hovered and enabled else 0
    arrow_x = int(rect.x + rect.width - 30 + shift)
    arrow_y = int(rect.y + rect.height * 0.5)
    arrow_color = ACCENT if hovered and enabled else (255, 255, 255, 120)
    Drawing.line(arrow_x, arrow_y - 7, arrow_x + 8, arrow_y, *arrow_color)
    Drawing.line(arrow_x + 8, arrow_y, arrow_x, arrow_y + 7, *arrow_color)


def draw_row(rect, label: str, selected: bool, hovered: bool) -> None:
    if selected:
        Drawing.rectangle(rect.x, rect.y, rect.width, rect.height, 255, 150, 70, 45)
        Drawing.rect_outline(rect.x, rect.y, rect.width, rect.height, 1.0, *ACCENT)
        Drawing.rectangle(rect.x, rect.y, 3, rect.height, *ACCENT)
        color = ACCENT
    elif hovered:
        Drawing.rectangle(rect.x, rect.y, rect.width, rect.height, 255, 255, 255, 16)
        Drawing.rect_outline(rect.x, rect.y, rect.width, rect.height, 1.0, 255, 255, 255, 60)
        color = WHITE
    else:
        Drawing.rectangle(rect.x, rect.y, rect.width, rect.height, 0, 0, 0, 75)
        Drawing.rect_outline(rect.x, rect.y, rect.width, rect.height, 1.0, 255, 255, 255, 32)
        color = WHITE
    draw_spaced(label, int(rect.x + 20), int(rect.y + rect.height * 0.5 - 9), 18, 3, color)


def draw_toggle(rect, value: bool, hovered: bool) -> None:
    track = (255, 150, 70, 190) if value else (0, 0, 0, 140)
    border = ACCENT if value or hovered else (255, 255, 255, 70)
    Drawing.rectangle(rect.x, rect.y, rect.width, rect.height, *track)
    Drawing.rect_outline(rect.x, rect.y, rect.width, rect.height, 1.0, *border)
    knob_h = rect.height - 8
    knob_w = knob_h
    knob_x = rect.x + rect.width - knob_w - 4 if value else rect.x + 4
    Drawing.rectangle(knob_x, rect.y + 4, knob_w, knob_h, 240, 242, 245, 255)


def point_in(rect, x: float, y: float) -> bool:
    return rect.x <= x <= rect.x + rect.width and rect.y <= y <= rect.y + rect.height
