"""Ayarlar ekranÄ±: solda kategoriler, saÄŸda seÃ§enekler."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from AnomalyEngine.settings import Settings
from AnomalyEngine.wrappers import Input
from AnomalyEngine.wrappers._raylib import require

from GameCore import ui

_CATEGORIES = ["GUNCELLEME"]


class SettingsScreen:
    def __init__(self, root: Path, settings: Settings) -> None:
        self._root = Path(root)
        self._settings = settings
        self._selected = 0
        self._hover_category = -1
        self._hover_back = False
        self._hover_toggle = False
        self._action: Optional[str] = None

    def load(self) -> None:
        pass

    def unload(self) -> None:
        pass

    def on_enter(self) -> None:
        self._selected = 0
        self._action = None
        self._hover_category = -1

    def update(self) -> None:
        rl = require()
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self._action = "back"
            return

        width = rl.get_screen_width()
        height = rl.get_screen_height()
        mouse = Input.mouse_position()

        self._hover_category = -1
        for index in range(len(_CATEGORIES)):
            if ui.point_in(self._category_rect(width, height, index), mouse.x, mouse.y):
                self._hover_category = index
        self._hover_back = ui.point_in(self._back_rect(width, height), mouse.x, mouse.y)
        self._hover_toggle = ui.point_in(self._toggle_rect(width, height), mouse.x, mouse.y)

        if not Input.mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            return

        if self._hover_category >= 0:
            self._selected = self._hover_category
        elif self._hover_back:
            self._action = "back"
        elif self._hover_toggle:
            self._settings.auto_update = not self._settings.auto_update
            self._settings.save(self._root)

    def poll_action(self) -> Optional[str]:
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()

        ui.draw_heading("AYARLAR", int(width * 0.075), int(height * 0.11))

        for index, name in enumerate(_CATEGORIES):
            rect = self._category_rect(width, height, index)
            selected = index == self._selected
            hovered = index == self._hover_category
            ui.draw_row(rect, name, selected, hovered)

        panel = self._panel_rect(width, height)
        ui.draw_panel(panel)

        label, description, value = self._option()
        ui.draw_spaced(label, int(panel.x + 28), int(panel.y + 44), 20, 3, ui.WHITE)
        ui.draw_toggle(self._toggle_rect(width, height), value, self._hover_toggle)

        line_y = int(panel.y + 86)
        for line in description:
            ui.text(line, int(panel.x + 28), line_y, 15, ui.MUTED)
            line_y += 24

        status = "DURUM: ACIK" if value else "DURUM: KAPALI"
        ui.text(status, int(panel.x + 28), int(panel.y + panel.height - 44), 15,
                ui.ACCENT if value else ui.DIM)

        back = self._back_rect(width, height)
        ui.draw_button(back, "GERI", self._hover_back)

    def _option(self):
        return (
            "OTOMATIK GUNCELLEME",
            [
                "Oyun her acilista GitHub'i kontrol eder.",
                "Yeni surum varsa indirip yeniden baslatir.",
                "Gelistirme sirasinda kapali tutabilirsin.",
            ],
            self._settings.auto_update,
        )

    def _category_rect(self, width: int, height: int, index: int):
        rl = require()
        return rl.Rectangle(int(width * 0.075), int(height * 0.26) + index * 58, 240, 46)

    def _panel_rect(self, width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.38), int(height * 0.26), int(width * 0.545), 250)

    def _toggle_rect(self, width: int, height: int):
        rl = require()
        panel = self._panel_rect(width, height)
        return rl.Rectangle(panel.x + panel.width - 96, panel.y + 40, 64, 28)

    def _back_rect(self, width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.075), height - 96, 180, 48)


