"""Ana menü karakter ön izlemesi: model + prosedürel rig, off-screen 3D."""

from __future__ import annotations

from pathlib import Path

from AnomalyEngine.effects.surface import SurfaceShader
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.wrappers import RenderTexture
from AnomalyEngine.wrappers._raylib import require

from GameCore.character import Character

_LOG = LogManager.get()


class CharacterPreview:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._surface = None
        self._character = None
        self._target = None
        self._camera = None
        self._last_time = 0.0

    def load(self) -> bool:
        path = self._root / "assets" / "models" / "character.glb"
        if not path.is_file():
            return False
        self._surface = SurfaceShader()
        self._surface.load()
        self._character = Character(self._root, self._surface)
        rl = require()
        self._target = RenderTexture(480, 640)
        self._target.load()
        self._camera = rl.Camera3D(
            rl.Vector3(0.0, 1.0, 3.0),
            rl.Vector3(0.0, 0.9, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            40.0,
            rl.CAMERA_PERSPECTIVE,
        )
        self._last_time = rl.get_time()
        _LOG.info("CharacterPreview yuklendi")
        return True

    def unload(self) -> None:
        if self._character is not None:
            self._character.unload()
            self._character = None
        if self._target is not None:
            self._target.unload()
            self._target = None
        if self._surface is not None:
            self._surface.unload()
            self._surface = None

    def draw(self, rect, time: float) -> None:
        if self._character is None or self._target is None:
            return
        rl = require()

        dt = max(0.0, min(0.1, rl.get_time() - self._last_time))
        self._last_time = rl.get_time()
        self._character.update(dt, 0.0, 0.0, False, False)
        self._character.yaw = 8.0 + time * 18.0

        self._target.begin()
        rl.clear_background(rl.Color(0, 0, 0, 0))
        rl.begin_mode_3d(self._camera)
        self._character.draw(self._camera)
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
