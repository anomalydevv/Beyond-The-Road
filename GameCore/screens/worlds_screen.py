"""DÃ¼nyalar ekranÄ±: dÃ¼nya listesi + yeni dÃ¼nya oluÅŸturma (isim giriÅŸi)."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Optional, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.wrappers import Input
from AnomalyEngine.wrappers._raylib import require

from GameCore import ui
from GameCore.world_store import WorldStore

_LOG = LogManager.get()

_ROW_HEIGHT = 50
_ROW_GAP = 8


class WorldsScreen:
    def __init__(self, root: Path) -> None:
        self._store = WorldStore(root)
        self._worlds = []
        self._selected = 0
        self._hover_row = -1
        self._hover_back = False
        self._hover_create = False
        self._hover_play = False
        self._focus = False
        self._name = ""
        self._action = None

    def load(self) -> None:
        pass

    def unload(self) -> None:
        pass

    def on_enter(self) -> None:
        self._worlds = self._store.list_worlds()
        self._selected = 0
        self._hover_row = -1
        self._name = ""
        self._focus = False
        self._action = None

    def create_world(self, name: str) -> bool:
        try:
            self._store.create(name)
            return True
        except (ValueError, OSError) as exc:
            _LOG.warning("dunya olusturulamadi: %s", exc)
            return False

    def update(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()
        mouse = Input.mouse_position()

        if rl.is_key_pressed(rl.KEY_ESCAPE):
            if self._focus:
                self._focus = False
            else:
                self._action = "back"
            return

        self._handle_typing(rl)

        self._hover_row = self._hovered_row(width, height, mouse.x, mouse.y)
        self._hover_back = ui.point_in(self._back_rect(width, height), mouse.x, mouse.y)
        self._hover_create = ui.point_in(self.create_button_rect(width, height), mouse.x, mouse.y)
        self._hover_play = ui.point_in(self._play_rect(width, height), mouse.x, mouse.y)

        if not Input.mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            return

        if ui.point_in(self._field_rect(width, height), mouse.x, mouse.y):
            self._focus = True
        else:
            self._focus = False

        if self._hover_row >= 0:
            self._selected = self._hover_row
        elif self._hover_play and self._worlds:
            self._action = ("play", self._selected_world_name())
        elif self._hover_back:
            self._action = "back"
        elif self._hover_create and self._name.strip():
            self._action = ("create", self._name.strip())

    def poll_action(self):
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        rl = require()
        width = rl.get_screen_width()
        height = rl.get_screen_height()

        ui.draw_heading("DUNYALARIM", int(width * 0.075), int(height * 0.11))

        list_panel = self._list_rect(width, height)
        ui.draw_panel(list_panel)
        if not self._worlds:
            ui.text("Henuz dunya yok.", int(list_panel.x + 22), int(list_panel.y + 26), 16, ui.DIM)
        for index, world in enumerate(self._worlds[: self._visible_rows(height)]):
            rect = self._row_rect(width, height, index)
            ui.draw_row(rect, world.name.upper(), index == self._selected, index == self._hover_row)
            stamp = time.strftime("%Y-%m-%d %H:%M", time.localtime(world.created))
            ui.text(stamp, int(rect.x + rect.width - 130), int(rect.y + rect.height - 22), 12, ui.DIM)
            ui.text(
                "seed {0}".format(str(world.seed)[:8]),
                int(rect.x + 20),
                int(rect.y + rect.height - 22),
                12,
                ui.DIM,
            )

        create_panel = self._create_panel_rect(width, height)
        ui.draw_panel(create_panel)
        ui.draw_spaced("YENI DUNYA", int(create_panel.x + 24), int(create_panel.y + 22), 18, 3, ui.WHITE)

        field = self._field_rect(width, height)
        rl.draw_rectangle_rec(field, rl.Color(0, 0, 0, 130))
        rl.draw_rectangle_lines_ex(field, 1.0, rl.Color(*(ui.ACCENT if self._focus else ui.BORDER)))
        shown = self._name if self._name else "Dunya adi..."
        text_color = ui.WHITE if self._name else ui.DIM
        ui.draw_spaced(shown, int(field.x + 16), int(field.y + 14), 18, 3, text_color)
        if self._focus and int(rl.get_time() * 2) % 2 == 0:
            caret_x = field.x + 16 + ui.spaced_width(self._name, 18, 3)
            rl.draw_line(int(caret_x), int(field.y + 12), int(caret_x), int(field.y + field.height - 12),
                         rl.Color(*ui.ACCENT))

        ui.text(
            "Sadece harf, rakam, bosluk, - ve _ kullan.",
            int(create_panel.x + 24), int(field.y + field.height + 12), 13, ui.DIM,
        )

        ui.draw_button(
            self.create_button_rect(width, height),
            "OLUSTUR",
            self._hover_create,
            enabled=bool(self._name.strip()),
        )

        ui.draw_button(
            self._play_rect(width, height),
            "OYNA",
            self._hover_play,
            enabled=bool(self._worlds),
        )
        ui.draw_button(self._back_rect(width, height), "GERI", self._hover_back)

    def create_button_rect(self, width: int, height: int):
        rl = require()
        panel = self._create_panel_rect(width, height)
        return rl.Rectangle(panel.x + 24, panel.y + panel.height - 76, panel.width - 48, 50)

    def _handle_typing(self, rl) -> None:
        if not self._focus:
            while Input.char_pressed():
                pass
            return
        if rl.is_key_pressed(rl.KEY_BACKSPACE):
            self._name = self._name[:-1]
        if rl.is_key_pressed(rl.KEY_ENTER) and self._name.strip():
            self._action = ("create", self._name.strip())
        while True:
            code = Input.char_pressed()
            if code == 0:
                break
            if len(self._name) >= 24:
                continue
            char = chr(code)
            if char.isascii() and (char.isalnum() or char in " -_"):
                self._name += char

    def _hovered_row(self, width: int, height: int, x: float, y: float) -> int:
        for index in range(min(len(self._worlds), self._visible_rows(height))):
            if ui.point_in(self._row_rect(width, height, index), x, y):
                return index
        return -1

    def _list_rect(self, width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.075), int(height * 0.22), int(width * 0.42), int(height * 0.62))

    def _row_rect(self, width: int, height: int, index: int):
        rl = require()
        panel = self._list_rect(width, height)
        return rl.Rectangle(
            panel.x + 16,
            panel.y + 16 + index * (_ROW_HEIGHT + _ROW_GAP),
            panel.width - 32,
            _ROW_HEIGHT,
        )

    def _create_panel_rect(self, width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.525), int(height * 0.22), int(width * 0.40), int(height * 0.62))

    def _field_rect(self, width: int, height: int):
        rl = require()
        panel = self._create_panel_rect(width, height)
        return rl.Rectangle(panel.x + 24, panel.y + 66, panel.width - 48, 48)

    def _play_rect(self, width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.075), height - 96, 170, 48)

    def _selected_world_name(self) -> str:
        if 0 <= self._selected < len(self._worlds):
            return self._worlds[self._selected].name
        return ""

    def _back_rect(self, width: int, height: int):
        rl = require()
        return rl.Rectangle(int(width * 0.075) + 186, height - 96, 150, 48)

    @staticmethod
    def _visible_rows(height: int) -> int:
        return max(1, int((height * 0.62 - 32) / (_ROW_HEIGHT + _ROW_GAP)))

