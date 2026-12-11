"""Karakter: iskelet animasyon + yürüme/koşma/zıplama/ragdoll durum makinesi."""

from __future__ import annotations

import math
import random
from enum import Enum
from pathlib import Path

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.wrappers import AnimatedModel

_LOG = LogManager.get()

_GRAVITY = 16.0
_JUMP_SPEED = 6.2
_WALK_SPEED = 2.1
_RUN_SPEED = 5.0


class CharacterState(Enum):
    IDLE = "idle"
    WALK = "walk"
    RUN = "run"
    JUMP = "jump"
    RAGDOLL = "ragdoll"


class Character:
    def __init__(self, root: Path, surface) -> None:
        path = Path(root) / "assets" / "models" / "character.glb"
        self._anim = AnimatedModel(
            str(path), surface, Material(base_color=None, metallic=0.0, roughness=0.7)
        )
        self._anim.load()

        height = max(0.001, self._anim.max_y - self._anim.min_y)
        self.scale = 1.8 / height
        self._foot_offset = -self._anim.min_y * self.scale

        self.position = [0.0, 0.0, 0.0]
        self.velocity_y = 0.0
        self.yaw = 0.0
        self.grounded = True
        self.state = CharacterState.IDLE
        self.speed = 0.0

        self._tilt = 0.0
        self._tilt_speed = 0.0

        if not self._anim.play("Idle", loop=True):
            if self._anim.animation_names:
                self._anim.play(self._anim.animation_names[0], loop=True)
        _LOG.info("Character hazir (klipler: %s)", ", ".join(self._anim.animation_names))

    def reset(self) -> None:
        self.position = [0.0, 0.0, 0.0]
        self.velocity_y = 0.0
        self.yaw = 0.0
        self.grounded = True
        self.speed = 0.0
        self._tilt = 0.0
        self._tilt_speed = 0.0
        self.state = CharacterState.IDLE
        self._play("Idle", loop=True, restart=True)

    def update(self, dt: float, move_x: float, move_z: float, run: bool, jump: bool) -> None:
        dt = min(max(dt, 0.0), 0.1)

        if self.state is CharacterState.RAGDOLL:
            self._update_ragdoll(dt)
            self._anim.update(dt)
            return

        length = math.hypot(move_x, move_z)
        direction_x = direction_z = 0.0
        target_speed = 0.0
        if length > 0.001:
            direction_x = move_x / length
            direction_z = move_z / length
            target_speed = _RUN_SPEED if run else _WALK_SPEED
            self.yaw = math.degrees(math.atan2(direction_x, direction_z))

        if jump and self.grounded:
            self.velocity_y = _JUMP_SPEED
            self.grounded = False
            self._play("Jump", loop=False, restart=True)

        if not self.grounded:
            self.velocity_y -= _GRAVITY * dt
            self.position[1] += self.velocity_y * dt
            if self.position[1] <= 0.0:
                self.position[1] = 0.0
                self.velocity_y = 0.0
                self.grounded = True

        self.position[0] += direction_x * target_speed * dt
        self.position[2] += direction_z * target_speed * dt
        self.speed = target_speed

        if not self.grounded:
            self.state = CharacterState.JUMP
        elif target_speed <= 0.0:
            self.state = CharacterState.IDLE
            self._play("Idle", loop=True)
        elif run:
            self.state = CharacterState.RUN
            self._play("Run", loop=True)
        else:
            self.state = CharacterState.WALK
            self._play("Walk", loop=True)

        self._anim.update(dt)

    def trigger_ragdoll(self) -> None:
        if self.state is CharacterState.RAGDOLL:
            return
        self.state = CharacterState.RAGDOLL
        self.velocity_y = 3.0
        self.grounded = False
        self._tilt = 0.0
        self._tilt_speed = random.uniform(70.0, 130.0)
        self._play("Death", loop=False, restart=True)
        _LOG.info("ragdoll tetiklendi")

    def revive(self) -> None:
        self.state = CharacterState.IDLE
        self.position[1] = 0.0
        self.velocity_y = 0.0
        self.grounded = True
        self._tilt = 0.0
        self._tilt_speed = 0.0
        self._play("Idle", loop=True, restart=True)

    def draw(self, camera) -> None:
        base = (self.position[0], self.position[1] + self._foot_offset, self.position[2])
        if self.state is CharacterState.RAGDOLL:
            self._anim.draw(base, self.scale, camera, axis=(1.0, 0.0, 0.0), angle=self._tilt)
        else:
            self._anim.draw(base, self.scale, camera, axis=(0.0, 1.0, 0.0), angle=self.yaw)

    def unload(self) -> None:
        self._anim.unload()

    def _update_ragdoll(self, dt: float) -> None:
        self.velocity_y -= _GRAVITY * dt
        self.position[1] += self.velocity_y * dt
        if self.position[1] <= 0.0:
            self.position[1] = 0.0
            self.velocity_y = 0.0
            self.grounded = True
        if self._tilt < 88.0:
            self._tilt = min(88.0, self._tilt + self._tilt_speed * dt)

    def _play(self, name: str, loop: bool, restart: bool = False) -> None:
        if not self._anim.has_clip(name):
            return
        self._anim.play(name, loop=loop, restart=restart)
