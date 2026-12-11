"""Ana menü karakter ön izlemesi: rig animasyonlu model, off-screen 3D."""

from __future__ import annotations

from pathlib import Path

from AnomalyEngine.effects.surface import SurfaceShader
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.wrappers import AnimatedModel, RenderTexture
from AnomalyEngine.wrappers._raylib import require

_LOG = LogManager.get()


class CharacterPreview:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._surface = None
        self._material = None
        self._model = None
        self._target = None
        self._camera = None
        self._scale = 1.0
        self._offset_y = 0.0
        self._last_time = 0.0

    def load(self) -> bool:
        path = self._root / "assets" / "models" / "character.glb"
        if not path.is_file():
            path = self._root / "assets" / "models" / "character.obj"
        if not path.is_file():
            return False
        rl = require()
        self._surface = SurfaceShader()
        self._surface.load()
        self._material = Material(base_color=None, metallic=0.0, roughness=0.65)
        self._model = AnimatedModel(str(path), self._surface, self._material)
        self._model.load()
        if not self._model.play("Idle", loop=True):
            names = self._model.animation_names
            if names:
                self._model.play(names[0], loop=True)

        height = max(0.001, self._model.max_y - self._model.min_y)
        self._scale = 1.7 / height
        self._offset_y = -self._model.min_y * self._scale

        self._target = RenderTexture(480, 640)
        self._target.load()
        self._camera = rl.Camera3D(
            rl.Vector3(0.0, 1.15, 3.0),
            rl.Vector3(0.0, 0.95, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            40.0,
            rl.CAMERA_PERSPECTIVE,
        )
        self._last_time = rl.get_time()
        _LOG.info("CharacterPreview yuklendi")
        return True

    def unload(self) -> None:
        if self._model is not None:
            self._model.unload()
            self._model = None
        if self._material is not None:
            self._material.unload()
            self._material = None
        if self._target is not None:
            self._target.unload()
            self._target = None
        if self._surface is not None:
            self._surface.unload()
            self._surface = None

    def draw(self, rect, time: float) -> None:
        if self._model is None or self._target is None:
            return
        rl = require()

        dt = max(0.0, min(0.1, rl.get_time() - self._last_time))
        self._last_time = rl.get_time()
        self._model.update(dt)

        self._target.begin()
        rl.clear_background(rl.Color(0, 0, 0, 0))
        rl.begin_mode_3d(self._camera)
        self._model.draw(
            (0.0, self._offset_y, 0.0),
            self._scale,
            self._camera,
            axis=(0.0, 1.0, 0.0),
            angle=8.0 + time * 14.0,
        )
        rl.end_mode_3d()
        self._target.end()

        scale = min(rect.width / float(self._target.width), rect.height / float(self._target.height))
        draw_w = self._target.width * scale
        draw_h = self._target.height * scale
        x = rect.x + (rect.width - draw_w) * 0.5
        y = rect.y + (rect.height - draw_h) * 0.5

        shadow_x = int(x + draw_w * 0.5)
        shadow_y = int(y + draw_h - 42)
        rl.draw_ellipse(shadow_x, shadow_y, int(draw_w * 0.26), 14, rl.Color(0, 0, 0, 110))
        rl.draw_ellipse(shadow_x, shadow_y, int(draw_w * 0.40), 22, rl.Color(0, 0, 0, 45))

        destination = rl.Rectangle(x, y, draw_w, draw_h)
        self._target.draw(destination)
