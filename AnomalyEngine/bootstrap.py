"""Oyun iskeleti: raylib sarmalayıcıları ile doğrulama penceresi (oyun mantığı içermez)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from .effects.surface import SurfaceShader
from .logging_manager import LogManager
from .materials import Material
from .wrappers import Drawing, ModelLoader, PrimitiveFactory, Window
from .wrappers._raylib import require

_PROBE_OBJ = """o probe
v -0.5 -0.5 0.5
v 0.5 -0.5 0.5
v 0.5 0.5 0.5
v -0.5 0.5 0.5
vn 0 0 1
f 1//1 2//1 3//1
f 1//1 3//1 4//1
"""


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
    material = Material(base_color=(150, 165, 185, 255), metallic=0.85, roughness=0.25)
    shapes = []
    try:
        surface.load()
        factory = PrimitiveFactory(surface)
        cube = factory.block(1.4, 1.4, 1.4, material=material)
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
        material.unload()
        surface.unload()
        window.close()
    return 0


def selftest() -> int:
    """Gizli pencerede shader + materyal + küre/blok + model yükleyiciyi doğrular."""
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
    material = None
    shapes = []
    instance = None
    temp_files = []
    try:
        normal_path = Path(tempfile.gettempdir()) / "btr_normal_probe.png"
        image = rl.gen_image_color(4, 4, rl.Color(128, 128, 255, 255))
        rl.export_image(image, str(normal_path))
        rl.unload_image(image)
        temp_files.append(normal_path)

        material = Material(
            base_color=(190, 160, 120, 255),
            metallic=0.85,
            roughness=0.28,
            normal_path=str(normal_path),
        )

        surface.load()
        factory = PrimitiveFactory(surface)
        shapes.append(factory.sphere(0.6, material=material))
        shapes.append(factory.block(1.0, 1.0, 1.0, material=material))

        obj_path = Path(tempfile.gettempdir()) / "btr_probe.obj"
        obj_path.write_text(_PROBE_OBJ, encoding="utf-8")
        temp_files.append(obj_path)
        instance = ModelLoader(surface).load(str(obj_path), material=material)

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
            instance.draw((0.0, 1.6, 0.0), 1.0, camera, axis=(0.0, 1.0, 0.0), angle=20.0)
            rl.end_mode_3d()
            Drawing.end()
    except Exception as exc:
        log.error("selftest hatasi: %s", exc)
        print("selftest-failed: {0}".format(exc))
        return 1
    finally:
        if instance is not None:
            instance.unload()
        for shape in shapes:
            shape.unload()
        if material is not None:
            material.unload()
        surface.unload()
        window.close()
        for path in temp_files:
            try:
                path.unlink()
            except OSError:
                pass

    log.info("selftest: materyal + shader + primitives + model ok")
    print("selftest-ok")
    return 0
