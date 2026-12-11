"""Test sahnesi: FPS kontrolcÃ¼, V ile dÄ±ÅŸ (GTA benzeri) bakÄ±ÅŸ, animasyon inceleme."""

from __future__ import annotations

import math
from pathlib import Path

from AnomalyEngine.effects.surface import SurfaceShader
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.wrappers import Camera3D, Drawing, Input, PrimitiveFactory, Window

from GameCore import ui
from GameCore.character import Character, CharacterState

_LOG = LogManager.get()

_FPS = "FPS"
_THIRD = "3. SAHIS"


class TestScene:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._surface = None
        self._ground = None
        self._ground_material = None
        self._character = None
        self._camera = None
        self._world_name = "Test Alani"
        self._yaw = 0.0
        self._pitch = -6.0
        self._mode = _FPS
        self._mouse_skip = 5
        self._action = None

    def load(self) -> None:
        self._surface = SurfaceShader()
        self._surface.load()
        self._surface.set_fog((0.05, 0.055, 0.065), 0.0007)
        factory = PrimitiveFactory(self._surface)
        self._ground_material = Material(
            base_color=(26, 28, 34, 255), metallic=0.0, roughness=0.9
        )
        self._ground = factory.block(160.0, 0.2, 160.0, material=self._ground_material)
        self._character = Character(self._root, self._surface)
        self._camera = Camera3D((0.0, 2.2, 4.6), (0.0, 1.0, 0.0), fovy=50.0)
        _LOG.info("TestScene yuklendi")

    def unload(self) -> None:
        if self._character is not None:
            self._character.unload()
            self._character = None
        if self._ground is not None:
            self._ground.unload()
            self._ground = None
        if self._ground_material is not None:
            self._ground_material.unload()
            self._ground_material = None
        if self._surface is not None:
            self._surface.unload()
            self._surface = None

    def on_enter(self, world_name: str = "", reset: bool = True) -> None:
        self._world_name = world_name or "Test Alani"
        self._mode = _FPS
        self._yaw = 0.0
        self._pitch = -6.0
        self._mouse_skip = 5
        self._action = None
        if self._character is not None and reset:
            self._character.reset()
        Input.hide_cursor()

    def on_exit(self) -> None:
        Input.show_cursor()

    def update(self) -> None:
        if Input.escape_pressed():
            self._action = "back"
            return
        if Input.view_toggle_pressed():
            self._mode = _THIRD if self._mode == _FPS else _FPS

        delta_x, delta_y = Input.mouse_delta()
        delta_x = max(-60.0, min(60.0, delta_x))
        delta_y = max(-60.0, min(60.0, delta_y))
        if self._mouse_skip > 0:
            self._mouse_skip -= 1
        else:
            self._yaw = (self._yaw + delta_x * 0.12) % 360.0
            self._pitch = max(-60.0, min(60.0, self._pitch - delta_y * 0.12))

        axis_x, axis_z = Input.movement_axis()
        yaw_rad = math.radians(self._yaw)
        sin_y = math.sin(yaw_rad)
        cos_y = math.cos(yaw_rad)
        move_forward = -axis_z
        move_x = cos_y * axis_x + sin_y * move_forward
        move_z = sin_y * axis_x - cos_y * move_forward

        if self._character is not None:
            if Input.ragdoll_pressed():
                if self._character.state is CharacterState.RAGDOLL:
                    self._character.revive()
                else:
                    self._character.trigger_ragdoll()
            self._character.update(
                Window.frame_time(), move_x, move_z, Input.run_down(), Input.jump_pressed()
            )

        self._update_camera()

    def poll_action(self):
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        Drawing.clear(17, 20, 27)
        if self._character is None or self._camera is None:
            return

        self._camera.begin()
        self._ground.draw((0.0, -0.1, 0.0), 1.0, self._camera)
        for step in range(-60, 61, 4):
            Drawing.line_3d((float(step), 0.01, -60.0), (float(step), 0.01, 60.0), 66, 72, 84)
            Drawing.line_3d((-60.0, 0.01, float(step)), (60.0, 0.01, float(step)), 66, 72, 84)
        if self._mode == _THIRD:
            self._character.draw(self._camera)
        self._camera.end()

        width, height = Window.screen_size()
        ui.draw_heading(self._world_name.upper(), 24, 20, 24, ui.WHITE)
        ui.text(
            "MOD: {0}   FPS: {1}".format(self._mode, Window.fps()),
            width - 260,
            22,
            15,
            ui.ACCENT,
        )
        ui.text(
            "WASD hareket   SHIFT kos   SPACE zipla   R ragdoll   V dis bakis   ESC cikis",
            24,
            height - 34,
            15,
            ui.MUTED,
        )
        ui.text("DURUM: " + self._character.state.value.upper(), width - 200, height - 34, 15, ui.DIM)

    def _update_camera(self) -> None:
        px, py, pz = self._character.position
        yaw_rad = math.radians(self._yaw)
        pitch_rad = math.radians(self._pitch)
        dir_x = math.sin(yaw_rad) * math.cos(pitch_rad)
        dir_y = math.sin(pitch_rad)
        dir_z = -math.cos(yaw_rad) * math.cos(pitch_rad)

        if self._mode == _FPS:
            eye = (px, py + 1.62, pz)
            target = (eye[0] + dir_x * 10.0, eye[1] + dir_y * 10.0, eye[2] + dir_z * 10.0)
            self._camera.move_to(eye, target)
        else:
            target = (px, py + 1.2, pz)
            distance = 4.2
            position = (
                target[0] - dir_x * distance,
                target[1] - dir_y * distance + 0.35,
                target[2] - dir_z * distance,
            )
            self._camera.move_to(position, target)



