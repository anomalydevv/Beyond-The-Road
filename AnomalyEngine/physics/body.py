"""Rijit cisim: kutle, hiz, kuvvet ve entegrasyon.

Donme (angular velocity) yoktur; govdeler nokta kutlesi + sekil olarak
davranir. Bu, araba/karakter/kutu simulasyonlari icin hafif bir temeldir.
"""

from __future__ import annotations

import math
from typing import Tuple

from .math3d import (
    Vec3,
    add,
    length,
    mul,
    quat_from_axis_angle,
    quat_identity,
    quat_mul,
    quat_normalize,
    sub,
)
from .shapes import shape_bounds, shape_center, translate


class RigidBody:
    def __init__(
        self,
        shape,
        mass: float = 1.0,
        is_static: bool = False,
        restitution: float = 0.15,
        friction: float = 0.6,
        linear_damping: float = 0.05,
        angular_damping: float = 0.2,
        gravity_scale: float = 1.0,
        name: str = "",
    ) -> None:
        self.shape = shape
        self.name = str(name)
        self.mass = float(mass)
        self.is_static = bool(is_static) or self.mass <= 0.0
        self.inv_mass = 0.0 if self.is_static else 1.0 / self.mass
        self.restitution = max(0.0, float(restitution))
        self.friction = max(0.0, float(friction))
        self.linear_damping = max(0.0, float(linear_damping))
        self.angular_damping = max(0.0, float(angular_damping))
        self.gravity_scale = float(gravity_scale)
        self.velocity: Vec3 = (0.0, 0.0, 0.0)
        self.force: Vec3 = (0.0, 0.0, 0.0)
        self.orientation = quat_identity()
        self.angular_velocity: Vec3 = (0.0, 0.0, 0.0)
        self.active = True
        self.sleeping = False

    @property
    def position(self) -> Vec3:
        return shape_center(self.shape)

    def bounds(self) -> Tuple[Vec3, Vec3]:
        return shape_bounds(self.shape)

    def apply_force(self, force: Vec3) -> None:
        if self.is_static:
            return
        self.force = add(self.force, force)

    def apply_impulse(self, impulse: Vec3) -> None:
        if self.is_static:
            return
        self.velocity = add(self.velocity, mul(impulse, self.inv_mass))

    def clear_forces(self) -> None:
        self.force = (0.0, 0.0, 0.0)

    def teleport(self, position: Vec3) -> None:
        translate(self.shape, sub(position, self.position))

    def set_orientation(self, orientation) -> None:
        self.orientation = quat_normalize(orientation)

    def rotate_by(self, delta_orientation) -> None:
        self.orientation = quat_normalize(quat_mul(delta_orientation, self.orientation))

    def apply_angular_impulse(self, impulse: Vec3) -> None:
        if self.is_static:
            return
        self.angular_velocity = add(self.angular_velocity, mul(impulse, self.inv_mass))

    def integrate(self, dt: float, gravity: Vec3) -> None:
        if self.is_static or not self.active or dt <= 0.0:
            return
        acceleration = add(mul(gravity, self.gravity_scale), mul(self.force, self.inv_mass))
        velocity = add(self.velocity, mul(acceleration, dt))
        if self.linear_damping > 0.0:
            velocity = mul(velocity, max(0.0, 1.0 - self.linear_damping * dt))
        self.velocity = velocity
        translate(self.shape, mul(velocity, dt))
        self.force = (0.0, 0.0, 0.0)

        speed = length(self.angular_velocity)
        if speed > 1e-6:
            axis = mul(self.angular_velocity, 1.0 / speed)
            angle = math.degrees(speed * dt)
            delta = quat_from_axis_angle(axis, angle)
            self.orientation = quat_normalize(quat_mul(delta, self.orientation))
            self.angular_velocity = mul(
                self.angular_velocity, max(0.0, 1.0 - self.angular_damping * dt)
            )
