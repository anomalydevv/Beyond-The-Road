"""Birlikte oyna (yer tutucu ekran)."""

from __future__ import annotations

from typing import Optional

from AnomalyEngine.wrappers import Input
from AnomalyEngine.wrappers._raylib import require

from GameCore import ui


class TogetherScreen:
    def __init__(self) -> None:
        self._hover_back = False
        self._action: Optional[str] = None

    def load(self) -> None:
        pass

    def unload(self) -> None:
        pass

    def on_enter(self) -> None:
        self._action = None
        self._hover_back = False

    def update(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()
        mouse = Input.mouse_position()
        self._hover_back = ui.point_in(self._back_rect(width, height), mouse.x, mouse.y)
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self._action = "back"
        elif Input.mouse_button_pressed(rl.MOUSE_BUTTON_LEFT) and self._hover_back:
            self._action = "back"

    def poll_action(self) -> Optional[str]:
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()
        ui.draw_heading("BIRLIKTE OYNA", int(width * 0.075), int(height * 0.11))
        panel = rl.Rectangle(int(width * 0.075), int(height * 0.26), int(width * 0.55), 150)
        ui.draw_panel(panel)
        ui.text("Sunucu destegi yakinda.", int(panel.x + 24), int(panel.y + 34), 18, ui.WHITE)
        ui.text(
            "Dunya sunucuda calisacak; istemci baglanacak.",
            int(panel.x + 24),
            int(panel.y + 70),
            15,
            ui.MUTED,
        )
        ui.draw_button(self._back_rect(width, height), "GERI", self._hover_back)

    @staticmethod
    def _back_rect(width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.075), height - 96, 180, 48)
