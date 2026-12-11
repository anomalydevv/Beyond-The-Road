"""Oyun iskeleti: pyray/raylib doğrulama penceresi (oyun mantığı içermez)."""

from __future__ import annotations


def run() -> int:
    try:
        import pyray as rl
    except ImportError:
        print("raylib kurulu değil. Çalıştırmak için: pip install raylib")
        return 1

    rl.init_window(960, 540, "Beyond The Road")
    rl.set_target_fps(60)
    while not rl.window_should_close():
        rl.begin_drawing()
        rl.clear_background(rl.Color(24, 26, 32, 255))
        rl.draw_text("Beyond The Road", 24, 24, 40, rl.RAYWHITE)
        rl.draw_text("engine iskeleti calisiyor", 24, 74, 20, rl.Color(150, 200, 255, 255))
        rl.end_drawing()
    rl.close_window()
    return 0
