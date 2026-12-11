"""Karakter laboratuvarÄ±: 3D zeminde yÃ¼rÃ¼me/koÅŸma/zÄ±plama/ragdoll testi."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from AnomalyEngine.effects.surface import SurfaceShader
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.wrappers import Input, PrimitiveFactory
from AnomalyEngine.wrappers._raylib import require

from GameCore import ui
from GameCore.character import Character, CharacterState

_LOG = LogManager.get()


class LabScreen:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._surface: Optional[SurfaceShader] = None
        self._ground = None
        self._ground_material: Optional[Material] = None
        self._character: Optional[Character] = None
        self._camera = None
        self._world_name = "Test Alani"
        self._action = None

    def load(self) -> None:
        rl = require()
        self._surface = SurfaceShader()
        self._surface.load()
        factory = PrimitiveFactory(self._surface)
        self._ground_material = Material(
            base_color=(26, 28, 34, 255), metallic=0.0, roughness=0.9
        )
        self._ground = factory.block(120.0, 0.2, 120.0, material=self._ground_material)
        self._character = Character(self._root, self._surface)
        self._camera = rl.Camera3D(
            rl.Vector3(0.0, 2.2, 4.6),
            rl.Vector3(0.0, 1.0, 0.0),
            rl.Vector3(0.0, 1.0, 0.0),
            50.0,
            rl.CAMERA_PERSPECTIVE,
        )
        _LOG.info("LabScreen yuklendi")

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

    def set_world(self, name: str) -> None:
        self._world_name = name or "Test Alani"

    def on_enter(self) -> None:
        self._action = None
        if self._character is not None:
            self._character.reset()

    def update(self) -> None:
        rl = require()
        if rl.is_key_pressed(rl.KEY_ESCAPE):
            self._action = "back"
            return

        move_x = 0.0
        move_z = 0.0
        if Input.key_down(rl.KEY_W):
            move_z -= 1.0
        if Input.key_down(rl.KEY_S):
            move_z += 1.0
        if Input.key_down(rl.KEY_A):
            move_x -= 1.0
        if Input.key_down(rl.KEY_D):
            move_x += 1.0
        run = Input.key_down(rl.KEY_LEFT_SHIFT) or Input.key_down(rl.KEY_RIGHT_SHIFT)
        jump = rl.is_key_pressed(rl.KEY_SPACE)

        if rl.is_key_pressed(rl.KEY_R) and self._character is not None:
            if self._character.state is CharacterState.RAGDOLL:
                self._character.revive()
            else:
                self._character.trigger_ragdoll()

        dt = min(rl.get_frame_time(), 0.1)
        if self._character is not None:
            self._character.update(dt, move_x, move_z, run, jump)

    def poll_action(self):
        action = self._action
        self._action = None
        return action

    def draw(self) -> None:
        rl = require()
        rl.clear_background(rl.Color(17, 20, 27, 255))
        if self._character is None or self._camera is None:
            return

        px, py, pz = self._character.position
        self._camera.position = rl.Vector3(px, py + 2.2, pz + 4.6)
        self._camera.target = rl.Vector3(px, py + 1.0, pz)

        rl.begin_mode_3d(self._camera)
        grid = rl.Color(66, 72, 84, 255)
        extent = 60
        for step in range(-extent, extent + 1, 4):
            rl.draw_line_3d(rl.Vector3(float(step), 0.01, -float(extent)), rl.Vector3(float(step), 0.01, float(extent)), grid)
            rl.draw_line_3d(rl.Vector3(-float(extent), 0.01, float(step)), rl.Vector3(float(extent), 0.01, float(step)), grid)
        if self._ground is not None:
            self._ground.draw((0.0, -0.1, 0.0), 1.0, self._camera)
        self._character.draw(self._camera)
        rl.end_mode_3d()

        width = rl.get_screen_width()
        height = rl.get_screen_height()
        ui.draw_heading(self._world_name.upper(), 24, 20, 24, ui.WHITE)
        ui.text(
            "WASD hareket   SHIFT kos   SPACE zipla   R ragdoll/revive   ESC cikis",
            24,
            height - 34,
            15,
            ui.MUTED,
        )
        state = self._character.state.value.upper()
        ui.text("DURUM: " + state, width - 200, 20, 15, ui.ACCENT)

