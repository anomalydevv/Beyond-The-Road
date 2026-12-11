"""Girdi sarmalayıcısı."""

from __future__ import annotations

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class Input:
    @staticmethod
    def key_down(key: int) -> bool:
        _LOG.debug("Input.key_down(%s)", key)
        return bool(require().is_key_down(int(key)))

    @staticmethod
    def key_pressed(key: int) -> bool:
        _LOG.debug("Input.key_pressed(%s)", key)
        return bool(require().is_key_pressed(int(key)))

    @staticmethod
    def mouse_position():
        _LOG.debug("Input.mouse_position")
        return require().get_mouse_position()

    @staticmethod
    def mouse_button_pressed(button: int) -> bool:
        _LOG.debug("Input.mouse_button_pressed(%s)", button)
        return bool(require().is_mouse_button_pressed(int(button)))

    @staticmethod
    def mouse_button_down(button: int) -> bool:
        _LOG.debug("Input.mouse_button_down(%s)", button)
        return bool(require().is_mouse_button_down(int(button)))

    @staticmethod
    def char_pressed() -> int:
        return int(require().get_char_pressed())
