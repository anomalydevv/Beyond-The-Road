"""Ana menü ekranı: logo + 4 buton."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from AnomalyEngine.wrappers import Input
from AnomalyEngine.wrappers._raylib import require

from GameCore import ui

_BUTTONS = [
    ("TEK OYNA", "worlds"),
    ("BIRLIKTE OYNA", "together"),
    ("AYARLAR", "settings"),
    ("CIKIS", "quit"),
]


class MainScreen:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._logo = None
        self._hover = -1
        self._action: Optional[str] = None

    def load(self) -> None:
        rl = require()
        logo_path = self._root / "assets" / "BTR.png"
        if logo_path.is_file():
            self._logo = rl.load_texture(str(logo_path))

    def unload(self) -> None:
        if self._logo is not None:
            require().unload_texture(self._logo)
            self._logo = None

    def on_enter(self) -> None:
        self._action = None
        self._hover = -1

    def update(self) -> None:
        rl = require()
        mouse = Input.mouse_position()
        self._hover = self._hovered(mouse.x, mouse.y)
        if Input.mouse_button_pressed(rl.MOUSE_BUTTON_LEFT) and self._hover >= 0:
            self._action = _BUTTONS[self._hover][1]
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self._action = "quit"

    def poll_action(self) -> Optional[str]:
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()

        logo_width = min(360, int(width * 0.34))
        self._draw_logo(int(width * 0.075), int(height * 0.16), logo_width)
        self._draw_buttons(width, height, rl)
        ui.text("Made in iskender (AnomalyDev)", 24, height - 32, 13, ui.MUTED)
    def _draw_logo(self, left: int, top: int, target_width: int) -> None:
        rl = require()
        if self._logo is None:
            ui.draw_spaced("BEYOND THE ROAD", left, top, 38, 3, ui.WHITE)
            return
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

    def _draw_buttons(self, width: int, height: int, rl) -> None:
        for index, (label, _action) in enumerate(_BUTTONS):
            rect = self._button_rect(width, height, index)
            ui.draw_button(rect, label, index == self._hover)

    def _button_rect(self, width: int, height: int, index: int):
        rl = require()
        button_width, button_height, gap = 300, 50, 14
        start_y = int(height * 0.44)
        return rl.Rectangle(
            int(width * 0.075), start_y + index * (button_height + gap), button_width, button_height
        )

    def _rects(self, width: int, height: int) -> List:
        return [self._button_rect(width, height, i) for i in range(len(_BUTTONS))]

    def _hovered(self, x: float, y: float) -> int:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()
        for index, rect in enumerate(self._rects(width, height)):
            if ui.point_in(rect, x, y):
                return index
        return -1
