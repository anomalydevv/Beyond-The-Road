"""Karakter: modele otomatik oturan prosedürel rig ile walk/run/jump/ragdoll."""

from __future__ import annotations

import math
import random
from enum import Enum
from pathlib import Path

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.rig import ProceduralRigModel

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
        self._rig = ProceduralRigModel(
            str(path), surface, Material(base_color=None, metallic=0.0, roughness=0.72)
        )
        self._rig.load()
        height = max(0.001, self._rig.max_y - self._rig.min_y)
        self.scale = 1.8 / height
        self._foot_offset = -self._rig.min_y * self.scale

        self.position = [0.0, 0.0, 0.0]
        self.velocity_y = 0.0
        self.yaw = 0.0
        self.grounded = True
        self.state = CharacterState.IDLE
        self.speed = 0.0

        self._phase = 0.0
        self._bob = 0.0
        self._arm_left = 0.0
        self._arm_right = 0.0
        self._arm_lower = -110.0
        self._leg_left = 0.0
        self._leg_right = 0.0
        self._tilt = 0.0
        self._tilt_speed = 0.0
        _LOG.info("Character hazir (prosedurel rig, boy %.2f)", height)

    def reset(self) -> None:
        self.position = [0.0, 0.0, 0.0]
        self.velocity_y = 0.0
        self.yaw = 0.0
        self.grounded = True
        self.speed = 0.0
        self.state = CharacterState.IDLE
        self._phase = 0.0
        self._bob = 0.0
        self._arm_left = 0.0
        self._arm_right = 0.0
        self._arm_lower = -110.0
        self._leg_left = 0.0
        self._leg_right = 0.0
        self._tilt = 0.0
        self._tilt_speed = 0.0

    def update(self, dt: float, move_x: float, move_z: float, run: bool, jump: bool) -> None:
        dt = min(max(dt, 0.0), 0.1)
        if self.state is CharacterState.RAGDOLL:
            if self._tilt < 82.0:
                self._tilt = min(82.0, self._tilt + self._tilt_speed * dt)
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
            self._arm_left = 0.0
            self._arm_right = 0.0
            self._arm_lower = 70.0
            self._leg_left = 8.0
            self._leg_right = -8.0
            self._bob = 0.0
        elif target_speed <= 0.0:
            self.state = CharacterState.IDLE
            self._arm_left = 0.0
            self._arm_right = 0.0
            self._arm_lower = -110.0
            self._leg_left = 0.0
            self._leg_right = 0.0
            self._bob = math.sin(self._phase) * 0.004 * self.scale * 1.8
        else:
            self.state = CharacterState.RUN if run else CharacterState.WALK
            amp = 46.0 if run else 26.0
            self._phase += dt * (12.0 if run else 7.0)
            swing = math.sin(self._phase) * amp
            self._arm_left = swing * (1.0 if run else 0.8)
            self._arm_right = -self._arm_left
            self._leg_left = -swing
            self._leg_right = swing
            self._arm_lower = -103.0 if run else -108.0
            self._bob = abs(math.sin(self._phase)) * (0.02 if run else 0.012) * self.scale * 1.8

    def trigger_ragdoll(self) -> None:
        if self.state is CharacterState.RAGDOLL:
            return
        self.state = CharacterState.RAGDOLL
        self.grounded = True
        self.position[1] = 0.0
        self.velocity_y = 0.0
        self._tilt = 0.0
        self._tilt_speed = random.uniform(75.0, 120.0)
        self._arm_left = random.uniform(20.0, 80.0)
        self._arm_right = -random.uniform(20.0, 80.0)
        self._arm_lower = random.uniform(-80.0, -30.0)
        self._leg_left = random.uniform(-30.0, 30.0)
        self._leg_right = random.uniform(-30.0, 30.0)
        _LOG.info("ragdoll tetiklendi")

    def revive(self) -> None:
        self.reset()

    def draw(self, camera) -> None:
        self._rig.pose(
            self._arm_left,
            self._arm_right,
            self._arm_lower,
            self._leg_left,
            self._leg_right,
            tilt=self._tilt,
        )
        position = (
            self.position[0],
            self.position[1] + self._foot_offset + self._bob,
            self.position[2],
        )
        angle = 0.0 if self.state is CharacterState.RAGDOLL else self.yaw
        self._rig.draw(position, self.scale, camera, axis=(0.0, 1.0, 0.0), angle=angle)

    def unload(self) -> None:
        self._rig.unload()

