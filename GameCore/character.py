"""Karakter: modele otomatik oturan prosedürel rig ile walk/run/jump/ragdoll."""

from __future__ import annotations

import math
import random
from enum import Enum
from pathlib import Path
from typing import Optional

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.rig import ProceduralRigModel

_LOG = LogManager.get()

_GRAVITY = 16.0
_JUMP_SPEED = 6.2
_WALK_SPEED = 2.1
_RUN_SPEED = 5.0
_BODY_RADIUS = 0.30

#: Oturma pozu: bacaklar one ~85 derece, kollar hafif one, govde dik.
_SEAT_LEG = -85.0
_SEAT_ARM = -22.0
_SEAT_ARM_LOWER = -96.0
#: `AnomalyEngine/rig.py` kalca pivotu: model boyunun %47'si.
_HIP_RATIO = 0.47


class CharacterState(Enum):
    IDLE = "idle"
    WALK = "walk"
    RUN = "run"
    JUMP = "jump"
    RAGDOLL = "ragdoll"
    SEATED = "seated"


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
        #: Kalca pivotunun model tabanindan yuksekligi (olceklenmis, ~0.846 m).
        self._hip_height = _HIP_RATIO * height * self.scale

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
        self._arm_lower = -100.0
        self._leg_left = 0.0
        self._leg_right = 0.0
        self._tilt = 0.0
        self._tilt_speed = 0.0
        _LOG.info("Character hazir (prosedurel rig, boy %.2f)", height)

    def reset(self, ground_y: float = 0.0) -> None:
        self.position = [0.0, float(ground_y), 0.0]
        self.velocity_y = 0.0
        self.yaw = 0.0
        self.grounded = True
        self.speed = 0.0
        self.state = CharacterState.IDLE
        self._phase = 0.0
        self._bob = 0.0
        self._arm_left = 0.0
        self._arm_right = 0.0
        self._arm_lower = -100.0
        self._leg_left = 0.0
        self._leg_right = 0.0
        self._tilt = 0.0
        self._tilt_speed = 0.0

    def sit(self, position, facing_yaw: Optional[float] = None) -> None:
        """Koltuga oturur: pozisyon kalca noktasidir, hareket/yercekimi yok.

        `position` dunya uzayinda oturma (kalca) noktasidir; cizimde model
        kalca pivotu bu noktaya gelecek sekilde asagi alinir.
        """
        self.position = [float(position[0]), float(position[1]), float(position[2])]
        if facing_yaw is not None:
            value = float(facing_yaw)
            if math.isfinite(value):
                self.yaw = value
        self.velocity_y = 0.0
        self.grounded = True
        self.speed = 0.0
        self.state = CharacterState.SEATED
        self._phase = 0.0
        self._bob = 0.0
        self._apply_seated_pose()
        _LOG.info(
            "Karakter oturdu (%.2f, %.2f, %.2f)",
            self.position[0],
            self.position[1],
            self.position[2],
        )

    def stand(self, position) -> None:
        """Koltuktan iner: ayakta IDLE pozuna ve verilen zemine gecer."""
        self.position = [float(position[0]), float(position[1]), float(position[2])]
        self.velocity_y = 0.0
        self.grounded = True
        self.speed = 0.0
        self.state = CharacterState.IDLE
        self._phase = 0.0
        self._bob = 0.0
        self._arm_left = 0.0
        self._arm_right = 0.0
        self._arm_lower = -100.0
        self._leg_left = 0.0
        self._leg_right = 0.0
        self._tilt = 0.0
        self._tilt_speed = 0.0
        _LOG.info(
            "Karakter kalkti (%.2f, %.2f, %.2f)",
            self.position[0],
            self.position[1],
            self.position[2],
        )

    def _apply_seated_pose(self) -> None:
        """Oturma pozu degerlerini uygular (govde dik, bacaklar one)."""
        self._arm_left = _SEAT_ARM
        self._arm_right = _SEAT_ARM
        self._arm_lower = _SEAT_ARM_LOWER
        self._leg_left = _SEAT_LEG
        self._leg_right = _SEAT_LEG
        self._tilt = 0.0
        self._tilt_speed = 0.0

    def update(
        self,
        dt: float,
        move_x: float,
        move_z: float,
        run: bool,
        jump: bool,
        ground_y: float = 0.0,
        colliders=None,
    ) -> None:
        dt = min(max(dt, 0.0), 0.1)
        ground = float(ground_y)
        if self.state is CharacterState.SEATED:
            # Otururken girdi/yercekimi yok; kamera serbest bakabilir.
            self.speed = 0.0
            self.velocity_y = 0.0
            self.grounded = True
            self._phase = 0.0
            self._bob = 0.0
            self._apply_seated_pose()
            return
        if self.state is CharacterState.RAGDOLL:
            self.position[1] = ground
            if colliders is not None:
                self.position[0], self.position[2] = colliders.resolve_circle(
                    self.position[0], self.position[2], _BODY_RADIUS, self.position[1]
                )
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
            self.position[1] = ground
            self.velocity_y = _JUMP_SPEED
            self.grounded = False

        if not self.grounded:
            self.velocity_y -= _GRAVITY * dt
            self.position[1] += self.velocity_y * dt
            if self.position[1] <= ground:
                self.position[1] = ground
                self.velocity_y = 0.0
                self.grounded = True
        else:
            self.position[1] = ground

        self.position[0] += direction_x * target_speed * dt
        self.position[2] += direction_z * target_speed * dt
        self.speed = target_speed

        if colliders is not None:
            self.position[0], self.position[2] = colliders.resolve_circle(
                self.position[0], self.position[2], _BODY_RADIUS, self.position[1]
            )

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
            self._arm_lower = -100.0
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
            self._arm_lower = -93.0 if run else -98.0
            self._bob = abs(math.sin(self._phase)) * (0.02 if run else 0.012) * self.scale * 1.8

    def trigger_ragdoll(self) -> None:
        if self.state in (CharacterState.RAGDOLL, CharacterState.SEATED):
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

    def draw(self, camera, reach_target=None, reach_side: float = 1.0,
             reach_amount: float = 0.0) -> None:
        if self.state is CharacterState.SEATED:
            # `position` kalca noktasidir: modeli kalca pivotu oraya gelecek
            # kadar asagi al; boylece govde minder uzerinde oturur.
            draw_y = self.position[1] + self._foot_offset - self._hip_height
        else:
            draw_y = self.position[1] + self._foot_offset + self._bob
        position = (
            self.position[0],
            draw_y,
            self.position[2],
        )
        angle = 0.0 if self.state is CharacterState.RAGDOLL else self.yaw
        local_target = None
        if reach_target is not None and reach_amount > 0.0:
            radians = math.radians(angle)
            cos_a = math.cos(radians)
            sin_a = math.sin(radians)
            dx = reach_target[0] - position[0]
            dy = reach_target[1] - position[1]
            dz = reach_target[2] - position[2]
            scale = max(1e-6, self.scale)
            local_target = (
                (cos_a * dx - sin_a * dz) / scale,
                dy / scale,
                (sin_a * dx + cos_a * dz) / scale,
            )
        self._rig.pose(
            self._arm_left,
            self._arm_right,
            self._arm_lower,
            self._leg_left,
            self._leg_right,
            tilt=self._tilt,
            reach_side=reach_side if local_target is not None else 0.0,
            reach_target=local_target,
            reach_amount=reach_amount,
        )
        self._rig.draw(position, self.scale, camera, axis=(0.0, 1.0, 0.0), angle=angle)

    def unload(self) -> None:
        self._rig.unload()

