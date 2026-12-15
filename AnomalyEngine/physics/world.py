"""Fizik dunyasi: entegrasyon + carpisma cozumleme + eklem dongusu.

Basit ve deterministik: her adimda govdeler entegre edilir, ardindan
`iterations` kez carpismalar ve eklemler impuls yontemiyle cozulur.
"""

from __future__ import annotations

import math
from typing import List

from .collision import Contact, collide
from .math3d import add, clamp, dot, length, mul, neg, sub
from .shapes import translate


def _bounds_overlap(a, b) -> bool:
    (amin, amax), (bmin, bmax) = a, b
    return not (
        amax[0] < bmin[0]
        or amin[0] > bmax[0]
        or amax[1] < bmin[1]
        or amin[1] > bmax[1]
        or amax[2] < bmin[2]
        or amin[2] > bmax[2]
    )


class PhysicsWorld:
    def __init__(self, gravity=(0.0, -9.81, 0.0), iterations: int = 6) -> None:
        self.gravity = (float(gravity[0]), float(gravity[1]), float(gravity[2]))
        self.iterations = max(1, int(iterations))
        self.slop = 0.002
        self.correction = 0.8
        self.bodies: List = []
        self.joints: List = []

    def add_body(self, body):
        self.bodies.append(body)
        return body

    def remove_body(self, body) -> None:
        if body in self.bodies:
            self.bodies.remove(body)

    def add_joint(self, joint):
        self.joints.append(joint)
        return joint

    def remove_joint(self, joint) -> None:
        if joint in self.joints:
            self.joints.remove(joint)

    def step(self, dt: float) -> None:
        dt = clamp(float(dt), 0.0, 0.05)
        if dt <= 0.0:
            return
        for body in self.bodies:
            body.integrate(dt, self.gravity)
        for _ in range(self.iterations):
            self._solve_collisions()
            for joint in self.joints:
                joint.solve(dt)

    def _solve_collisions(self) -> None:
        count = len(self.bodies)
        for index in range(count):
            body_a = self.bodies[index]
            for other in range(index + 1, count):
                body_b = self.bodies[other]
                if not body_a.active or not body_b.active:
                    continue
                if body_a.inv_mass == 0.0 and body_b.inv_mass == 0.0:
                    continue
                if not _bounds_overlap(body_a.bounds(), body_b.bounds()):
                    continue
                contact = collide(body_a.shape, body_b.shape)
                if contact is not None:
                    self._resolve(body_a, body_b, contact)

    def _resolve(self, body_a, body_b, contact: Contact) -> None:
        inverse = body_a.inv_mass + body_b.inv_mass
        if inverse <= 0.0:
            return
        normal = contact.normal

        depth = max(contact.penetration - self.slop, 0.0) * self.correction
        if depth > 0.0:
            move_a = mul(normal, -depth * (body_a.inv_mass / inverse))
            move_b = mul(normal, depth * (body_b.inv_mass / inverse))
            translate(body_a.shape, move_a)
            translate(body_b.shape, move_b)

        relative = sub(body_b.velocity, body_a.velocity)
        velocity_normal = dot(relative, normal)
        if velocity_normal > 0.0:
            return

        restitution = min(body_a.restitution, body_b.restitution)
        magnitude = -(1.0 + restitution) * velocity_normal / inverse
        impulse = mul(normal, magnitude)
        body_a.apply_impulse(neg(impulse))
        body_b.apply_impulse(impulse)

        tangent = sub(relative, mul(normal, velocity_normal))
        tangent_length = length(tangent)
        if tangent_length > 1e-6:
            tangent = mul(tangent, 1.0 / tangent_length)
            tangent_magnitude = -dot(relative, tangent) / inverse
            mu = math.sqrt(body_a.friction * body_b.friction)
            limit = magnitude * mu
            tangent_magnitude = clamp(tangent_magnitude, -limit, limit)
            tangent_impulse = mul(tangent, tangent_magnitude)
            body_a.apply_impulse(neg(tangent_impulse))
            body_b.apply_impulse(tangent_impulse)
