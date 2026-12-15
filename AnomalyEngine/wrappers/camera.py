"""Kamera sarmalayıcısı (3D mod)."""

from __future__ import annotations

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class Camera3D:
    def __init__(self, position, target, up=(0.0, 1.0, 0.0), fovy: float = 60.0) -> None:
        rl = require()
        self._camera = rl.Camera3D(
            rl.Vector3(float(position[0]), float(position[1]), float(position[2])),
            rl.Vector3(float(target[0]), float(target[1]), float(target[2])),
            rl.Vector3(float(up[0]), float(up[1]), float(up[2])),
            float(fovy),
            rl.CAMERA_PERSPECTIVE,
        )
        _LOG.debug("Camera3D olusturuldu")

    @property
    def raw(self):
        return self._camera

    def begin(self) -> None:
        require().begin_mode_3d(self._camera)

    def end(self) -> None:
        require().end_mode_3d()

    def set_position(self, position) -> None:
        rl = require()
        self._camera.position = rl.Vector3(float(position[0]), float(position[1]), float(position[2]))

    def set_target(self, target) -> None:
        rl = require()
        self._camera.target = rl.Vector3(float(target[0]), float(target[1]), float(target[2]))

    def move_to(self, position, target) -> None:
        self.set_position(position)
        self.set_target(target)

    def set_fov(self, fovy: float) -> None:
        self._camera.fovy = float(fovy)
