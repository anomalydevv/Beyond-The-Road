"""Girdi sarmalayÄ±cÄ±sÄ±."""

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
    def primary_click_pressed() -> bool:
        """Sol fare tek bas: menteseli kapi/kaput ve yakit kapagi etkilesimi."""
        return bool(require().is_mouse_button_pressed(require().MOUSE_BUTTON_LEFT))

    @staticmethod
    def primary_click_down() -> bool:
        """Sol fare basili: mentese surukleme / yakit aktarimi."""
        return bool(require().is_mouse_button_down(require().MOUSE_BUTTON_LEFT))

    @staticmethod
    def secondary_click_down() -> bool:
        """Sag fare: The Long Drive'da objeyi 4 yonde hareket ettirir / bos elde zoom."""
        return bool(require().is_mouse_button_down(require().MOUSE_BUTTON_RIGHT))

    @staticmethod
    def middle_click_down() -> bool:
        """Orta fare: tutulan objeyi dondurur."""
        return bool(require().is_mouse_button_down(require().MOUSE_BUTTON_MIDDLE))

    @staticmethod
    def scroll() -> float:
        return float(require().get_mouse_wheel_move())

    @staticmethod
    def char_pressed() -> int:
        return int(require().get_char_pressed())

    @staticmethod
    def movement_axis():
        rl = require()
        x = 0.0
        z = 0.0
        if rl.is_key_down(rl.KEY_W):
            z -= 1.0
        if rl.is_key_down(rl.KEY_S):
            z += 1.0
        if rl.is_key_down(rl.KEY_A):
            x -= 1.0
        if rl.is_key_down(rl.KEY_D):
            x += 1.0
        return x, z

    @staticmethod
    def run_down() -> bool:
        rl = require()
        return bool(rl.is_key_down(rl.KEY_LEFT_SHIFT) or rl.is_key_down(rl.KEY_RIGHT_SHIFT))

    @staticmethod
    def jump_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_SPACE))

    @staticmethod
    def ragdoll_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_R))

    @staticmethod
    def seat_pressed() -> bool:
        """E tek bas: koltuga otur / koltuktan in."""
        return bool(require().is_key_pressed(require().KEY_E))

    @staticmethod
    def grab_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_F))

    @staticmethod
    def grab_down() -> bool:
        return bool(require().is_key_down(require().KEY_F))

    @staticmethod
    def grab_released() -> bool:
        return bool(require().is_key_released(require().KEY_F))

    @staticmethod
    def equip_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_TAB))

    @staticmethod
    def zoom_down() -> bool:
        return bool(require().is_key_down(require().KEY_Z))

    @staticmethod
    def view_toggle_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_V))

    # -- arac surusu -----------------------------------------------------

    @staticmethod
    def throttle_down() -> bool:
        """W basili: gaz (geri viteste fren)."""
        return bool(require().is_key_down(require().KEY_W))

    @staticmethod
    def brake_down() -> bool:
        """S basili: fren (dururken geri vites gazi)."""
        return bool(require().is_key_down(require().KEY_S))

    @staticmethod
    def steer_axis() -> float:
        """A/D direksiyon: -1 sol, +1 sag."""
        rl = require()
        value = 0.0
        if rl.is_key_down(rl.KEY_D):
            value += 1.0
        if rl.is_key_down(rl.KEY_A):
            value -= 1.0
        return value

    @staticmethod
    def handbrake_down() -> bool:
        return bool(require().is_key_down(require().KEY_SPACE))

    @staticmethod
    def ignition_pressed() -> bool:
        """I tek bas: motoru calistir/durdur."""
        return bool(require().is_key_pressed(require().KEY_I))

    @staticmethod
    def shift_up_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_UP))

    @staticmethod
    def shift_down_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_DOWN))

    @staticmethod
    def escape_pressed() -> bool:
        return bool(require().is_key_pressed(require().KEY_ESCAPE))

    @staticmethod
    def mouse_delta():
        delta = require().get_mouse_delta()
        return float(delta.x), float(delta.y)

    @staticmethod
    def set_mouse_position(x: float, y: float) -> None:
        require().set_mouse_position(int(x), int(y))

    @staticmethod
    def hide_cursor() -> None:
        rl = require()
        rl.disable_cursor()
        rl.set_mouse_position(rl.get_screen_width() // 2, rl.get_screen_height() // 2)

    @staticmethod
    def show_cursor() -> None:
        require().enable_cursor()

