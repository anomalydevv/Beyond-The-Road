"""Dunyalar ekrani: dunya listesi, yeni dunya olusturma ve silme onayi."""

from __future__ import annotations

import time
from pathlib import Path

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
        self._hover_delete = False
        self._hover_confirm_yes = False
        self._hover_confirm_no = False
        self._focus = False
        self._name = ""
        self._action = None
        self._confirm_index = -1
        self._confirm_name = ""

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
        self._close_confirm()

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

        if self._confirm_open():
            self._update_confirm(rl, width, height, mouse)
            return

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
        delete_enabled = 0 <= self._delete_target_index() < len(self._worlds)
        self._hover_delete = delete_enabled and ui.point_in(
            self._delete_rect(width, height), mouse.x, mouse.y
        )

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
        elif self._hover_delete:
            self._open_confirm()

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
        ui.draw_button(
            self._delete_rect(width, height),
            "SIL",
            self._hover_delete,
            enabled=bool(self._worlds),
        )

        if self._confirm_open():
            self._draw_confirm(width, height)

    def create_button_rect(self, width: int, height: int):
        rl = require()
        panel = self._create_panel_rect(width, height)
        return rl.Rectangle(panel.x + 24, panel.y + panel.height - 76, panel.width - 48, 50)

    def _update_confirm(self, rl, width: int, height: int, mouse) -> None:
        self._hover_row = -1
        self._hover_back = False
        self._hover_create = False
        self._hover_play = False
        self._hover_delete = False
        self._hover_confirm_yes = ui.point_in(self._confirm_yes_rect(width, height), mouse.x, mouse.y)
        self._hover_confirm_no = ui.point_in(self._confirm_no_rect(width, height), mouse.x, mouse.y)

        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self._close_confirm()
            return

        # Popup acikken yazilan karakterler isim alanina sizmasin.
        while Input.char_pressed():
            pass

        if not Input.mouse_button_pressed(rl.MOUSE_BUTTON_LEFT):
            return
        if self._hover_confirm_yes:
            self._confirm_delete()
        elif self._hover_confirm_no:
            self._close_confirm()

    def _draw_confirm(self, width: int, height: int) -> None:
        rl = require()
        panel = self._confirm_rect(width, height)
        rl.draw_rectangle(0, 0, width, height, rl.Color(0, 0, 0, 175))
        ui.draw_panel(panel)

        label = "'{0}' silinsin mi?".format(self._confirm_name)
        size = 20
        label_width = ui.measure(label, size, 1)
        while size > 13 and label_width > panel.width - 48:
            size -= 2
            label_width = ui.measure(label, size, 1)
        ui.text(
            label,
            int(panel.x + (panel.width - label_width) * 0.5),
            int(panel.y + 46),
            size,
            ui.WHITE,
            1,
        )

        ui.draw_button(self._confirm_yes_rect(width, height), "EVET", self._hover_confirm_yes)
        ui.draw_button(self._confirm_no_rect(width, height), "HAYIR", self._hover_confirm_no)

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

    def _delete_rect(self, width: int, height: int):
        rl = require()
        back = self._back_rect(width, height)
        return rl.Rectangle(back.x + back.width + 16, back.y, 150, 48)

    def _confirm_rect(self, width: int, height: int):
        rl = require()
        panel_width = max(360, min(560, int(width * 0.46)))
        panel_height = 200
        return rl.Rectangle(
            int((width - panel_width) * 0.5),
            int((height - panel_height) * 0.5),
            panel_width,
            panel_height,
        )

    def _confirm_yes_rect(self, width: int, height: int):
        rl = require()
        panel = self._confirm_rect(width, height)
        button_width = int((panel.width - 64) * 0.5)
        return rl.Rectangle(panel.x + 24, panel.y + panel.height - 74, button_width, 50)

    def _confirm_no_rect(self, width: int, height: int):
        rl = require()
        panel = self._confirm_rect(width, height)
        button_width = int((panel.width - 64) * 0.5)
        return rl.Rectangle(
            panel.x + panel.width - 24 - button_width,
            panel.y + panel.height - 74,
            button_width,
            50,
        )

    def _delete_target_index(self) -> int:
        if self._hover_row >= 0:
            return self._hover_row
        return self._selected

    def _open_confirm(self) -> None:
        index = self._delete_target_index()
        if not (0 <= index < len(self._worlds)):
            return
        self._confirm_index = index
        self._confirm_name = self._worlds[index].name
        self._focus = False
        _LOG.info("dunya silme onayi acildi: %s", self._confirm_name)

    def _close_confirm(self) -> None:
        self._confirm_index = -1
        self._confirm_name = ""
        self._hover_confirm_yes = False
        self._hover_confirm_no = False

    def _confirm_open(self) -> bool:
        return self._confirm_index >= 0

    def _confirm_delete(self) -> None:
        name = self._confirm_name
        self._close_confirm()
        self._store.delete(name)
        self._refresh_worlds()

    def _refresh_worlds(self) -> None:
        self._worlds = self._store.list_worlds()
        if self._worlds:
            self._selected = max(0, min(self._selected, len(self._worlds) - 1))
        else:
            self._selected = 0
        self._hover_row = -1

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
