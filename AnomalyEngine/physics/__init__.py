"""AnomalyEngine fizik modulu: sekiller, carpisma, rijit cisim, eklem ve dunya.

raylib'e bagimli degildir (saf Python). GameCore bu modulu dogrudan kullanabilir.

Ornek:
    from AnomalyEngine.physics import PhysicsWorld, Sphere, AABB, RigidBody, Plane, HingeJoint

    world = PhysicsWorld()
    ground = world.add_body(RigidBody(Plane.through((0, 0, 0), (0, 1, 0)), is_static=True))
    ball = world.add_body(RigidBody(Sphere((0, 3, 0), 0.5), mass=2.0, restitution=0.4))
    world.step(dt)
"""

from .body import RigidBody
from .collision import Contact, RayHit, collide, ray_aabb, ray_sphere
from .joints import DistanceJoint, HingeJoint, Joint, SpringJoint
from .math3d import (
    Quat,
    Vec3,
    add,
    almost_zero,
    clamp,
    cross,
    distance,
    dot,
    length,
    length_sq,
    lerp,
    mul,
    neg,
    normalize,
    quat_from_axis_angle,
    quat_from_euler,
    quat_identity,
    quat_mul,
    quat_normalize,
    quat_rotate,
    quat_to_axis_angle,
    reflect,
    sub,
    vec,
)
from .shapes import AABB, Plane, Sphere, shape_bounds, shape_center, translate
from .world import PhysicsWorld

__all__ = [
    "Vec3",
    "Quat",
    "add",
    "sub",
    "mul",
    "neg",
    "dot",
    "cross",
    "length",
    "length_sq",
    "distance",
    "normalize",
    "lerp",
    "reflect",
    "clamp",
    "almost_zero",
    "vec",
    "quat_identity",
    "quat_mul",
    "quat_normalize",
    "quat_from_axis_angle",
    "quat_from_euler",
    "quat_rotate",
    "quat_to_axis_angle",
    "Sphere",
    "AABB",
    "Plane",
    "shape_center",
    "shape_bounds",
    "translate",
    "Contact",
    "RayHit",
    "collide",
    "ray_sphere",
    "ray_aabb",
    "RigidBody",
    "Joint",
    "DistanceJoint",
    "HingeJoint",
    "SpringJoint",
    "PhysicsWorld",
]
