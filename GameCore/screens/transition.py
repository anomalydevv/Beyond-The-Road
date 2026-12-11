"""Dünya oluşturma geçişi: dönen tekerlek -> buton büyür -> alev süpürmesi -> siyah loading."""

from __future__ import annotations

import math
from typing import Optional

from AnomalyEngine.wrappers._raylib import require

from GameCore import ui

_EXPAND_END = 0.85
_FLAME_END = 1.75
_DONE_AT = 3.2


class LoadingTransition:
    def __init__(self, start_rect, world_name: str) -> None:
        self._start_rect = start_rect
        self._world_name = world_name
        self._start: Optional[float] = None
        self._done = False

    def begin(self) -> None:
        self._start = require().get_time()

    @property
    def done(self) -> bool:
        return self._done

    def update(self) -> None:
        rl = require()
        if self._start is None:
            return
        if rl.get_time() - self._start >= _DONE_AT:
            self._done = True

    def draw(self) -> None:
        rl = require()
        if self._start is None:
            return
        elapsed = rl.get_time() - self._start
        width = rl.get_screen_width()
        height = rl.get_screen_height()

        if elapsed < _EXPAND_END:
            self._draw_expand(rl, width, height, elapsed)
        elif elapsed < _FLAME_END:
            self._draw_flame(rl, width, height, elapsed)
        else:
            self._draw_black(rl, width, height, elapsed)

    def _draw_expand(self, rl, width: int, height: int, elapsed: float) -> None:
        progress = elapsed / _EXPAND_END
        eased = 1.0 - (1.0 - progress) ** 3
        start = self._start_rect
        x = start.x * (1.0 - eased)
        y = start.y * (1.0 - eased)
        w = start.width + (width - start.width) * eased
        h = start.height + (height - start.height) * eased
        alpha = int(120 + 135 * eased)
        rl.draw_rectangle(int(x), int(y), int(w), int(h), rl.Color(8, 9, 12, alpha))

        center_x = x + w * 0.5
        center_y = y + h * 0.5
        radius = 10 + 30 * eased
        self._draw_wheel(rl, center_x, center_y, radius, elapsed * 16.0)

        if eased > 0.35:
            ui.draw_centered_spaced(
                "DUNYA OLUSTURULUYOR",
                center_x,
                int(center_y + radius + 22),
                16,
                4,
                ui.ACCENT,
            )

    def _draw_flame(self, rl, width: int, height: int, elapsed: float) -> None:
        rl.draw_rectangle(0, 0, width, height, rl.Color(6, 7, 9, 255))
        cx, cy = width * 0.5, height * 0.5
        radius = math.hypot(width, height) * 0.62
        base = elapsed * 6.5
        rays = 72
        step = math.tau / rays
        palette = [(255, 120, 40), (255, 170, 60), (220, 60, 25), (255, 215, 120)]
        center = rl.Vector2(cx, cy)
        rl.begin_blend_mode(rl.BLEND_ADDITIVE)
        for index in range(rays):
            angle = base + index * step
            wave = 0.5 + 0.5 * math.sin(index * 0.7 + elapsed * 18.0)
            color = palette[(index // 6) % len(palette)]
            thickness = 6.0 + wave * 12.0
            alpha = int(90 + 100 * wave)
            edge = rl.Vector2(cx + math.cos(angle) * radius, cy + math.sin(angle) * radius)
            rl.draw_line_ex(center, edge, thickness, rl.Color(color[0], color[1], color[2], alpha))
        for index in range(36):
            angle = -base * 0.7 + index * (math.tau / 36)
            edge = rl.Vector2(cx + math.cos(angle) * radius, cy + math.sin(angle) * radius)
            rl.draw_line_ex(center, edge, 20.0, rl.Color(255, 140, 50, 40))
        for glow_radius, glow_alpha in ((190, 55), (110, 80), (52, 120)):
            rl.draw_circle(int(cx), int(cy), glow_radius, rl.Color(255, 155, 70, glow_alpha))
        rl.end_blend_mode()
        fade = min(1.0, max(0.0, (elapsed - _EXPAND_END) / (_FLAME_END - _EXPAND_END)))
        rl.draw_rectangle(0, 0, width, height, rl.Color(0, 0, 0, int(235 * fade)))

    def _draw_black(self, rl, width: int, height: int, elapsed: float) -> None:
        rl.draw_rectangle(0, 0, width, height, rl.Color(0, 0, 0, 255))
        cx, cy = width * 0.5, height * 0.5
        self._draw_wheel(rl, cx, cy - 20, 22, elapsed * 10.0)
        ui.draw_centered_spaced("YUKLENIYOR", cx, int(cy + 34), 18, 5, ui.WHITE)
        if self._world_name:
            ui.draw_centered_spaced(self._world_name.upper(), cx, int(cy + 68), 13, 4, ui.MUTED)

    @staticmethod
    def _draw_wheel(rl, cx: float, cy: float, radius: float, rotation: float) -> None:
        spokes = 8
        for index in range(spokes):
            angle = rotation + index * (math.tau / spokes)
            inner = radius * 0.35
            x1 = cx + math.cos(angle) * inner
            y1 = cy + math.sin(angle) * inner
            x2 = cx + math.cos(angle) * radius
            y2 = cy + math.sin(angle) * radius
            color = ui.ACCENT if index % 2 == 0 else ui.MUTED
            rl.draw_line_ex(
                rl.Vector2(x1, y1), rl.Vector2(x2, y2), 3.0, rl.Color(*color)
            )
        rl.draw_circle(int(cx), int(cy), max(2.0, radius * 0.14), rl.Color(*ui.ACCENT))
