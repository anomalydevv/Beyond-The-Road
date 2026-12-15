"""Eklemler (joints): mesafe, yay ve mentese.

Govdeler donmez (angular DOF yok). Bu yuzden mentese, iki capa noktasini ayni
konumda tutan bir nokta kisiti olarak calisir; eksen etrafinda serbest donus
zaten saglanir. `angle()` donme takibi olmadigi icin 0 dondurur.
"""

from __future__ import annotations

from .math3d import Vec3, add, dot, length, mul, neg, normalize, sub, vec


class Joint:
    def __init__(
        self,
        body_a,
        body_b,
        anchor_a: Vec3 = (0.0, 0.0, 0.0),
        anchor_b: Vec3 = (0.0, 0.0, 0.0),
    ) -> None:
        self.body_a = body_a
        self.body_b = body_b
        self.anchor_a = (float(anchor_a[0]), float(anchor_a[1]), float(anchor_a[2]))
        self.anchor_b = (float(anchor_b[0]), float(anchor_b[1]), float(anchor_b[2]))

    def world_anchors(self):
        return add(self.body_a.position, self.anchor_a), add(self.body_b.position, self.anchor_b)

    def solve(self, dt: float) -> None:
        raise NotImplementedError


class DistanceJoint(Joint):
    """Iki capayi `rest_length` mesafede tutar (impuls tabanli)."""

    def __init__(
        self,
        body_a,
        body_b,
        anchor_a: Vec3 = (0.0, 0.0, 0.0),
        anchor_b: Vec3 = (0.0, 0.0, 0.0),
        rest_length: float = None,
        stiffness: float = 1.0,
        damping: float = 0.0,
    ) -> None:
        super().__init__(body_a, body_b, anchor_a, anchor_b)
        if rest_length is None:
            point_a, point_b = self.world_anchors()
            rest_length = length(sub(point_b, point_a))
        self.rest_length = max(0.0, float(rest_length))
        self.stiffness = max(0.0, float(stiffness))
        self.damping = max(0.0, float(damping))

    def solve(self, dt: float) -> None:
        if dt <= 0.0:
            return
        inverse = self.body_a.inv_mass + self.body_b.inv_mass
        if inverse <= 0.0:
            return
        point_a, point_b = self.world_anchors()
        delta = sub(point_b, point_a)
        distance = length(delta)
        if distance < 1e-6:
            normal = vec(0.0, 1.0, 0.0)
        else:
            normal = mul(delta, 1.0 / distance)
        relative_velocity = dot(sub(self.body_b.velocity, self.body_a.velocity), normal)
        error = distance - self.rest_length
        bias = (self.stiffness / dt) * error
        magnitude = -(relative_velocity * (1.0 + self.damping) + bias) / inverse
        impulse = mul(normal, magnitude)
        self.body_a.apply_impulse(neg(impulse))
        self.body_b.apply_impulse(impulse)


class HingeJoint(DistanceJoint):
    """Mentese: iki capa ayni noktada kalir, eksen etrafinda donus serbest."""

    def __init__(
        self,
        body_a,
        body_b,
        anchor_a: Vec3 = (0.0, 0.0, 0.0),
        anchor_b: Vec3 = (0.0, 0.0, 0.0),
        axis: Vec3 = (0.0, 1.0, 0.0),
    ) -> None:
        super().__init__(
            body_a,
            body_b,
            anchor_a,
            anchor_b,
            rest_length=0.0,
            stiffness=1.0,
            damping=0.0,
        )
        self.axis = normalize((float(axis[0]), float(axis[1]), float(axis[2])))

    def angle(self) -> float:
        return 0.0


class SpringJoint(DistanceJoint):
    """Yumusak yay: dusuk stiffness + sonum ile sallanir."""

    def __init__(
        self,
        body_a,
        body_b,
        anchor_a: Vec3 = (0.0, 0.0, 0.0),
        anchor_b: Vec3 = (0.0, 0.0, 0.0),
        rest_length: float = None,
        stiffness: float = 0.5,
        damping: float = 0.2,
    ) -> None:
        super().__init__(
            body_a,
            body_b,
            anchor_a,
            anchor_b,
            rest_length=rest_length,
            stiffness=stiffness,
            damping=damping,
        )
