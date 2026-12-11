"""Oyun iskeleti: raylib sarmalayıcıları ile doğrulama penceresi (oyun mantığı içermez)."""

from __future__ import annotations

from .effects.surface import SurfaceShader
from .logging_manager import LogManager
from .wrappers import Drawing, PrimitiveFactory, Window
from .wrappers._raylib import require


def run() -> int:
    log = LogManager.get()
    rl = require()
    window = Window(960, 540, "Beyond The Road")
    try:
        window.open()
    except RuntimeError as exc:
        log.error("pencere acilamadi: %s", exc)
        print(exc)
        return 1

    window.set_target_fps(60)
    surface = SurfaceShader()
    shapes = []
    try:
        surface.load()
        factory = PrimitiveFactory(surface)
        cube = factory.block(1.4, 1.4, 1.4, color=(100, 150, 210))
        shapes.append(cube)

        camera = rl.Camera3D(
            rl.Vector3(3.2, 2.6, 3.6),
            rl.Vector3(0.0, 0.0, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            55.0,
            rl.CAMERA_PERSPECTIVE,
        )
        while window.is_open():
            angle = rl.get_time() * 45.0
            Drawing.begin()
            Drawing.clear(24, 26, 32)
            rl.begin_mode_3d(camera)
            cube.draw((0.0, 0.0, 0.0), 1.0, camera, axis=(0.0, 1.0, 0.0), angle=angle)
            rl.end_mode_3d()
            Drawing.end()
    finally:
        for shape in shapes:
            shape.unload()
        surface.unload()
        window.close()
    return 0


def selftest() -> int:
    """Gizli pencerede shader + küre/blok üreticisini doğrular (etkileşimsiz)."""
    log = LogManager.get()
    rl = require()
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)

    window = Window(320, 240, "Beyond The Road selftest")
    try:
        window.open()
    except RuntimeError as exc:
        log.error("selftest penceresi acilamadi: %s", exc)
        print(exc)
        return 1

    surface = SurfaceShader()
    shapes = []
    try:
        surface.load()
        factory = PrimitiveFactory(surface)
        shapes.append(factory.sphere(0.6, color=(200, 120, 80)))
        shapes.append(factory.block(1.0, 1.0, 1.0, color=(90, 140, 200)))

        camera = rl.Camera3D(
            rl.Vector3(2.6, 2.0, 3.2),
            rl.Vector3(0.0, 0.0, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            55.0,
            rl.CAMERA_PERSPECTIVE,
        )
        for _ in range(2):
            Drawing.begin()
            Drawing.clear(18, 20, 26)
            rl.begin_mode_3d(camera)
            shapes[0].draw((0.0, 0.6, 0.0), 1.0, camera)
            shapes[1].draw((1.4, 0.5, 0.0), 1.0, camera, axis=(0.0, 1.0, 0.0), angle=30.0)
            rl.end_mode_3d()
            Drawing.end()
    except Exception as exc:
        log.error("selftest hatasi: %s", exc)
        print("selftest-failed: {0}".format(exc))
        return 1
    finally:
        for shape in shapes:
            shape.unload()
        surface.unload()
        window.close()

    log.info("selftest: yuzey shader + primitives ok")
    print("selftest-ok")
    return 0
