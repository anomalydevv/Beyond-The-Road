"""The Long Drive tarzi obje tutma - birebir kontrol semasi.

- F (tek bas): bakilan objeyi alir; tutarken F (tek bas) birakir.
- F (basili tut): kirmizi guc cubugu dolar; birakinca gucu kadar firlatir.
- RMB (sag tik) basili + fare: tutulan objeyi 4 yonde (sag/sol/yukari/asagi) oynatir.
- MMB (orta tik) basili + fare: tutulan objeyi dondurur.
- Tekerlek (scroll): objeyi yaklastirir/uzaklastirir.
- TAB: objeyi one, dik ve varsayilan konuma getirir.
- Z veya RMB (bos elde): zoom.
- Mesafe siniri: alirken `reach`, tasirken `carry_max`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.physics import (
    add,
    clamp,
    cross,
    dot,
    length,
    lerp,
    mul,
    normalize,
    quat_from_axis_angle,
    quat_identity,
    quat_mul,
    quat_normalize,
    sub,
)
from AnomalyEngine.wrappers import PrimitiveFactory

_LOG = LogManager.get()

_ARM_RADIUS = 0.07

_MIN_HOLD_DISTANCE = 0.9
_MAX_HOLD_DISTANCE = 3.8
_SCROLL_STEP = 0.3
_MOVE_SENSITIVITY = 0.012
_MAX_OFFSET_X = 1.5
_MAX_OFFSET_Y = 1.3
_ROTATE_DEG_PER_PIXEL = 0.35

_CARRY_STIFFNESS = 9.0
_CARRY_MAX_SPEED = 20.0
_CARRY_RESPONSE = 14.0

_CHARGE_TIME = 1.1
_THROW_MIN_SPEED = 6.0
_THROW_MAX_SPEED = 26.0
_DROP_CHARGE_LIMIT = 0.22

# Yesil attach onizlemesi (v5): mesafe <= 4.5 m, bakis acisi ~10 derece
# (_ATTACH_MIN_DOT), isin sapmasi mesafeye bagli (en az 0.35 m, uzakta
# distance * tan(10 derece)), soket normali kameraya donuk. Boylece yakin
# ve uzak her mesafede tam bakista kesin cikar, yanlis tarafta cikmaz.
_ATTACH_REACH = 4.5
_ATTACH_MIN_DOT = 0.985
_ATTACH_MAX_DEVIATION = 0.35
_ATTACH_DEVIATION_TAN = math.tan(math.radians(10.0))
_ATTACH_NORMAL_DOT = 0.0


@dataclass
class GrabInput:
    grab_pressed: bool = False
    grab_down: bool = False
    grab_released: bool = False
    equip_pressed: bool = False
    move_down: bool = False
    rotate_down: bool = False
    scroll: float = 0.0
    mouse_delta: Tuple[float, float] = (0.0, 0.0)
    ray_origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    forward: Tuple[float, float, float] = (0.0, 0.0, -1.0)
    right: Tuple[float, float, float] = (1.0, 0.0, 0.0)
    up: Tuple[float, float, float] = (0.0, 1.0, 0.0)
    arm_origin: Tuple[float, float, float] = (0.0, 0.0, 0.0)


class Grabber:
    def __init__(self, surface, reach: float = 3.2, carry_max: float = 3.8) -> None:
        self._surface = surface
        self._factory = PrimitiveFactory(surface)
        self._reach = float(reach)
        self._carry_max = float(carry_max)
        self._arm = None
        self._hand = None
        self._material = None
        self._held: Optional[object] = None
        self._hold_distance = 1.4
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._orientation = quat_identity()
        self._charge = 0.0
        self._extend = 0.0
        self._time = 0.0
        self._ignore_release = False
        self._preview = None
        self._arm_origin = (0.0, 0.0, 0.0)
        self._ray_origin = (0.0, 0.0, 0.0)
        self._forward = (0.0, 0.0, -1.0)
        self._right = (1.0, 0.0, 0.0)
        self._up = (0.0, 1.0, 0.0)

    def load(self) -> None:
        self._material = Material(base_color=(205, 156, 124, 255), metallic=0.0, roughness=0.9)
        self._arm = self._factory.cylinder(_ARM_RADIUS, 1.0, material=self._material)
        self._hand = self._factory.sphere(0.11, material=self._material)
        _LOG.info("Grabber yuklendi")

    @property
    def held(self):
        return self._held

    @property
    def charge(self) -> float:
        return self._charge

    @property
    def preview_target(self):
        return self._preview

    @property
    def attach_ready(self) -> bool:
        return self._preview is not None

    def can_pick(self, props, ray_origin, forward) -> bool:
        return props.pick(ray_origin, forward, self._reach) is not None

    def update(self, dt: float, data: GrabInput, props, allow: bool, can_grab: bool = True) -> None:
        self._time += dt
        self._arm_origin = data.arm_origin
        self._ray_origin = data.ray_origin
        self._forward = data.forward
        self._right = data.right
        self._up = data.up

        if not allow:
            self._drop()
            self._charge = 0.0
            self._extend = max(0.0, self._extend - dt * 8.0)
            return

        if self._held is not None and data.equip_pressed:
            self._reset_pose(props)

        if data.grab_pressed:
            if self._held is None:
                if can_grab:
                    self._grab(props, data)
            else:
                self._charge = 0.0

        if self._held is not None and data.grab_down and not self._ignore_release:
            self._charge = min(1.0, self._charge + dt / _CHARGE_TIME)

        if data.grab_released:
            if self._ignore_release:
                self._ignore_release = False
                self._charge = 0.0
            elif self._held is not None:
                if self._preview is not None and self._charge <= _DROP_CHARGE_LIMIT:
                    if props.attach(self._held):
                        self._held = None
                        self._preview = None
                elif self._charge > _DROP_CHARGE_LIMIT:
                    self._throw(data)
                else:
                    self._drop()
                self._charge = 0.0

        if self._held is not None:
            if abs(data.scroll) > 1e-6:
                low = _MIN_HOLD_DISTANCE
                high = max(low, min(self._carry_max, _MAX_HOLD_DISTANCE))
                self._hold_distance = clamp(
                    self._hold_distance - data.scroll * _SCROLL_STEP, low, high
                )
            if data.move_down:
                delta_x, delta_y = data.mouse_delta
                self._offset_x = clamp(
                    self._offset_x + delta_x * _MOVE_SENSITIVITY, -_MAX_OFFSET_X, _MAX_OFFSET_X
                )
                self._offset_y = clamp(
                    self._offset_y - delta_y * _MOVE_SENSITIVITY, -_MAX_OFFSET_Y, _MAX_OFFSET_Y
                )
            if data.rotate_down:
                delta_x, delta_y = data.mouse_delta
                if abs(delta_x) > 1e-6 or abs(delta_y) > 1e-6:
                    delta = quat_mul(
                        quat_from_axis_angle((0.0, 1.0, 0.0), delta_x * _ROTATE_DEG_PER_PIXEL),
                        quat_from_axis_angle((1.0, 0.0, 0.0), delta_y * _ROTATE_DEG_PER_PIXEL),
                    )
                    current = props.orientation(self._held)
                    self._orientation = quat_normalize(quat_mul(delta, current))
                    props.set_orientation(self._held, self._orientation)
            self._drive(self._held, self._target(), dt)
            self._preview = self._find_preview(data, props)
            self._extend = min(1.0, self._extend + dt * 6.0)
        else:
            self._charge = 0.0
            self._preview = None
            self._extend = max(0.0, self._extend - dt * 8.0)

    def _find_preview(self, data, props):
        if self._held is None:
            return None
        target = props.preview_target(self._held)
        if target is None:
            return None
        position = target.get("position")
        if position is None:
            return None
        to_target = sub(position, data.ray_origin)
        distance = length(to_target)
        if distance < 1e-4 or distance > _ATTACH_REACH:
            return None
        forward = normalize(data.forward)
        direction = mul(to_target, 1.0 / distance)
        if dot(direction, forward) < _ATTACH_MIN_DOT:
            return None
        along = dot(to_target, forward)
        if along <= 0.0:
            return None
        deviation = sub(to_target, mul(forward, along))
        max_deviation = max(_ATTACH_MAX_DEVIATION, distance * _ATTACH_DEVIATION_TAN)
        if length(deviation) > max_deviation:
            return None
        normal = target.get("normal")
        if normal is not None and dot(normal, direction) >= _ATTACH_NORMAL_DOT:
            return None
        return target

    def draw(self, camera, reach_target=None) -> None:
        """Jelibon kolu cizer.

        Tutulan esya varsa kol ona uzanir (oncelikli); yoksa `reach_target`
        (ornegin Dragger'in tuttugu mentese noktasi) verilebilir.
        """
        if self._arm is None:
            return
        if self._held is not None:
            if self._extend <= 0.01:
                return
            self._draw_arm(self._held.position, self._extend, camera)
            return
        if reach_target is not None:
            self._draw_arm(reach_target, 1.0, camera)

    def _draw_arm(self, target, extend: float, camera) -> None:
        origin = self._arm_origin
        full = sub(target, origin)
        distance = length(full)
        if distance < 1e-4:
            return
        direction = normalize(full)
        up = (0.0, 1.0, 0.0)
        if abs(direction[1]) > 0.98:
            up = (1.0, 0.0, 0.0)
        side = normalize(cross(direction, up))
        wobble = math.sin(self._time * 13.0) * 0.05 * extend
        end = add(origin, mul(full, extend))
        middle = add(origin, mul(full, extend * 0.5))
        middle = add(middle, mul(side, wobble))
        self._draw_segment(origin, middle, camera)
        self._draw_segment(middle, end, camera)
        self._hand.draw(end, 1.0, camera)

    def unload(self) -> None:
        self._drop()
        if self._arm is not None:
            self._arm.unload()
            self._arm = None
        if self._hand is not None:
            self._hand.unload()
            self._hand = None
        if self._material is not None:
            self._material.unload()
            self._material = None
        _LOG.info("Grabber kaldirildi")

    def _grab(self, props, data: GrabInput) -> None:
        body = props.pick(data.ray_origin, data.forward, self._reach)
        if body is None:
            return
        self._held = body
        body.gravity_scale = 0.0
        body.sleeping = False
        self._hold_distance = clamp(
            length(sub(body.position, data.ray_origin)), _MIN_HOLD_DISTANCE, self._carry_max
        )
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._orientation = props.orientation(body)
        self._charge = 0.0
        self._ignore_release = True
        _LOG.info("F: alindi %s (mesafe %.2f)", body.name, self._hold_distance)

    def _reset_pose(self, props) -> None:
        self._hold_distance = 1.2
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._orientation = quat_identity()
        props.set_orientation(self._held, self._orientation)
        _LOG.info("TAB: obje dik konuma alindi")

    def _throw(self, data: GrabInput) -> None:
        body = self._held
        direction = normalize(self._forward)
        speed = _THROW_MIN_SPEED + (_THROW_MAX_SPEED - _THROW_MIN_SPEED) * self._charge
        body.velocity = add(mul(direction, speed), mul(self._up, 1.0 + 2.0 * self._charge))
        body.gravity_scale = 1.0
        _LOG.info("F birakildi: firlatma gucu %.2f", self._charge)
        self._held = None
        self._preview = None

    def _drop(self) -> None:
        if self._held is not None:
            self._held.gravity_scale = 1.0
            _LOG.info("birakildi %s", self._held.name)
            self._held = None
        self._preview = None

    def _target(self):
        base = add(self._ray_origin, mul(self._forward, self._hold_distance))
        return add(add(base, mul(self._right, self._offset_x)), mul(self._up, self._offset_y))

    @staticmethod
    def _drive(body, target, dt: float) -> None:
        delta = sub(target, body.position)
        desired = mul(delta, _CARRY_STIFFNESS)
        speed = length(desired)
        if speed > _CARRY_MAX_SPEED:
            desired = mul(desired, _CARRY_MAX_SPEED / speed)
        blend = clamp(dt * _CARRY_RESPONSE, 0.0, 1.0)
        body.velocity = lerp(body.velocity, desired, blend)
        body.force = (0.0, 0.0, 0.0)

    def _draw_segment(self, start, end, camera) -> None:
        delta = sub(end, start)
        distance = length(delta)
        if distance < 1e-4:
            return
        direction = normalize(delta)
        middle = mul(add(start, end), 0.5)
        up = (0.0, 1.0, 0.0)
        axis = cross(up, direction)
        axis_length = length(axis)
        if axis_length < 1e-6:
            axis = (1.0, 0.0, 0.0)
            angle = 0.0 if direction[1] >= 0.0 else 180.0
        else:
            axis = mul(axis, 1.0 / axis_length)
            angle = math.degrees(math.acos(clamp(dot(up, direction), -1.0, 1.0)))
        self._arm.draw(middle, (1.0, distance, 1.0), camera, axis=axis, angle=angle)
