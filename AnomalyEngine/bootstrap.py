"""Oyun iskeleti: raylib sarmalayıcıları ile doğrulama penceresi (oyun mantığı içermez)."""

from __future__ import annotations

from .logging_manager import LogManager
from .wrappers import Drawing, Window


def run() -> int:
    log = LogManager.get()
    window = Window(960, 540, "Beyond The Road")
    try:
        window.open()
    except RuntimeError as exc:
        log.error("pencere acilamadi: %s", exc)
        print(exc)
        return 1

    window.set_target_fps(60)
    try:
        while window.is_open():
            Drawing.begin()
            Drawing.clear(24, 26, 32)
            Drawing.text("Beyond The Road", 24, 24, 40, 245, 245, 245)
            Drawing.text("engine iskeleti calisiyor", 24, 74, 20, 150, 200, 255)
            Drawing.end()
    finally:
        window.close()
    return 0
