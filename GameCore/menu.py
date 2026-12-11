"""Ana menü: video arka plan + logo + sade BAŞLA/ÇIKIŞ."""

from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import List, Optional

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.wrappers import Input, VideoPlayer
from AnomalyEngine.wrappers._raylib import require

_LOG = LogManager.get()

_ACCENT = (255, 150, 70, 255)
_WHITE = (240, 242, 245, 255)
_MUTED = (150, 156, 168, 255)


class MenuAction(Enum):
    NONE = "none"
    START = "start"
    QUIT = "quit"


class MainMenu:
    def __init__(self, root: Path, video_enabled: bool = True) -> None:
        self._root = Path(root)
        self._video_enabled = video_enabled
        self._logo = None
        self._video: Optional[VideoPlayer] = None
        self._action = MenuAction.NONE
        self._hover = -1
        self._notice_until = 0.0
        self._buttons = [("BASLA", MenuAction.START), ("CIKIS", MenuAction.QUIT)]

    def load(self) -> None:
        rl = require()
        logo_path = self._root / "assets" / "BTR.png"
        if logo_path.is_file():
            self._logo = rl.load_texture(str(logo_path))

        video_path = self._root / "assets" / "menu_bg.mp4"
        if self._video_enabled and video_path.is_file():
            try:
                self._video = VideoPlayer(str(video_path), target_height=720, loop=True)
                self._video.load()
            except Exception as exc:  # video opsiyonel; menuyu bloklamaz
                _LOG.warning("video arka plan yuklenemedi: %s", exc)
                self._video = None
        _LOG.info("MainMenu yuklendi (video=%s, logo=%s)", self._video is not None, self._logo is not None)

    def unload(self) -> None:
        rl = require()
        if self._video is not None:
            self._video.unload()
            self._video = None
        if self._logo is not None:
            rl.unload_texture(self._logo)
            self._logo = None
        _LOG.info("MainMenu kaldirildi")

    def update(self) -> None:
        rl = require()
        if self._video is not None:
            self._video.update()

        mouse = Input.mouse_position()
        self._hover = self._hovered_index(mouse.x, mouse.y)
        if Input.mouse_button_pressed(rl.MOUSE_BUTTON_LEFT) and self._hover >= 0:
            self._action = self._buttons[self._hover][1]
            if self._action is MenuAction.START:
                self._notice_until = rl.get_time() + 2.6
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self._action = MenuAction.QUIT

    def poll_action(self) -> MenuAction:
        action = self._action
        self._action = MenuAction.NONE
        return action

    def draw(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()

        if self._video is not None:
            self._video.draw_cover(width, height)
        else:
            rl.clear_background(rl.Color(10, 12, 16, 255))

        rl.draw_rectangle(0, 0, width, height, rl.Color(6, 8, 12, 140))
        self._draw_bottom_gradient(width, height)

        logo_width = min(360, int(width * 0.34))
        self._draw_logo(width, logo_width, int(height * 0.17))

        self._draw_buttons(width, height)

        rl.draw_text(
            "Made in iskender (AnomalyDev)", 24, height - 32, 13, rl.Color(*_MUTED)
        )

        if rl.get_time() < self._notice_until:
            self._draw_center_text(
                "OYUN GELISTIRME ASAMASINDA", int(height * 0.87), 16, rl.Color(*_ACCENT)
            )

    def _draw_logo(self, screen_width: int, target_width: int, top: int) -> None:
        rl = require()
        left = int(screen_width * 0.075)
        if self._logo is not None:
            aspect = self._logo.height / float(self._logo.width)
            target_height = int(target_width * aspect)
            rl.draw_texture_pro(
                self._logo,
                rl.Rectangle(0, 0, float(self._logo.width), float(self._logo.height)),
                rl.Rectangle(left, float(top), float(target_width), float(target_height)),
                rl.Vector2(0, 0),
                0.0,
                rl.WHITE,
            )
        else:
            self._draw_spaced_text("BEYOND THE ROAD", left, top, 38, 3, rl.Color(*_WHITE))

    def _draw_buttons(self, width: int, height: int) -> None:
        rl = require()
        rects = self._button_rects(width, height)
        skew = 16
        for index, ((label, _action), rect) in enumerate(zip(self._buttons, rects)):
            hovered = index == self._hover
            fill = rl.Color(255, 150, 70, 55) if hovered else rl.Color(0, 0, 0, 95)
            border = rl.Color(*_ACCENT) if hovered else rl.Color(255, 255, 255, 55)
            self._draw_parallelogram(rect, skew, fill, border)

            bar = rl.Color(*_ACCENT) if hovered else rl.Color(255, 255, 255, 80)
            bar_x = int(rect.x + skew + 14)
            rl.draw_line(bar_x, int(rect.y + 12), bar_x, int(rect.y + rect.height - 12), bar)

            text_color = rl.Color(*_ACCENT) if hovered else rl.Color(*_WHITE)
            self._draw_spaced_text(label, int(rect.x + skew + 30), int(rect.y + rect.height * 0.5 - 12), 22, 5, text_color)

            shift = 5 if hovered else 0
            arrow_x = int(rect.x + rect.width - 30 + shift)
            arrow_y = int(rect.y + rect.height * 0.5)
            arrow_color = rl.Color(*_ACCENT) if hovered else rl.Color(255, 255, 255, 120)
            rl.draw_line(arrow_x, arrow_y - 7, arrow_x + 8, arrow_y, arrow_color)
            rl.draw_line(arrow_x + 8, arrow_y, arrow_x, arrow_y + 7, arrow_color)

    def _button_rects(self, width: int, height: int) -> List:
        rl = require()
        button_width, button_height, gap = 300, 52, 16
        left = int(width * 0.075)
        start_y = int(height * 0.55)
        return [
            rl.Rectangle(left, start_y + i * (button_height + gap), button_width, button_height)
            for i in range(len(self._buttons))
        ]

    @staticmethod
    def _draw_parallelogram(rect, skew: int, fill, border) -> None:
        rl = require()
        x, y, w, h = rect.x, rect.y, rect.width, rect.height
        a = rl.Vector2(x + skew, y)
        b = rl.Vector2(x + w, y)
        c = rl.Vector2(x + w - skew, y + h)
        d = rl.Vector2(x, y + h)
        rl.draw_triangle(a, b, c, fill)
        rl.draw_triangle(a, c, d, fill)
        rl.draw_line(int(a.x), int(a.y), int(b.x), int(b.y), border)
        rl.draw_line(int(b.x), int(b.y), int(c.x), int(c.y), border)
        rl.draw_line(int(c.x), int(c.y), int(d.x), int(d.y), border)
        rl.draw_line(int(d.x), int(d.y), int(a.x), int(a.y), border)

    def _hovered_index(self, x: float, y: float) -> int:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()
        for index, rect in enumerate(self._button_rects(width, height)):
            if rl.check_collision_point_rec(rl.Vector2(x, y), rect):
                return index
        return -1

    def _draw_bottom_gradient(self, width: int, height: int) -> None:
        rl = require()
        bands = 8
        band_height = int(height * 0.35 / bands)
        for i in range(bands):
            alpha = int(18 + i * 14)
            y = height - (bands - i) * band_height
            rl.draw_rectangle(0, y, width, band_height, rl.Color(0, 0, 0, alpha))

    def _draw_center_text(self, text: str, y: int, size: int, color) -> None:
        rl = require()
        width = rl.measure_text(text, size)
        rl.draw_text(text, (rl.get_screen_width() - width) // 2, y, size, color)

    def _draw_spaced_text(
        self, text: str, x: int, y: int, size: int, spacing: int, color
    ) -> int:
        rl = require()
        cursor = float(x)
        for ch in text:
            rl.draw_text(ch, int(cursor), y, size, color)
            cursor += rl.measure_text(ch, size) + spacing
        return int(cursor - x)
