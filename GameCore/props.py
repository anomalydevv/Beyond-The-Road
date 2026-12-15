"""Fizikli prop dunyasi: kupler + araba parcalari (tek PhysicsWorld).

Her prop bir `RigidBody` + bir veya daha fazla `Piece` (mesh + yerel offset/
rotasyon/pivot) icerir. Parcalar icin `attach` tanimi vardir; tutulup takilinca
govde pasiflesir ve parca hedef transformunda cizilir. Tutulan parcanin takilma
onizlemesi yesil tel kafes (outline) ile cizilir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.physics import (
    AABB,
    PhysicsWorld,
    Plane,
    RigidBody,
    add,
    normalize,
    quat_identity,
    quat_mul,
    quat_normalize,
    quat_rotate,
    ray_aabb,
)
from AnomalyEngine.wrappers import Drawing, PrimitiveFactory

_LOG = LogManager.get()

_CUBE_SIZE = 0.7
_CUBE_HALF = _CUBE_SIZE * 0.5

_PREVIEW_GHOST = (85, 225, 130, 105)
_PREVIEW_WIRE = (70, 255, 120, 255)
_PREVIEW_BOX = (60, 255, 110, 175)


def _attach_normal(attach: dict):
    """Soket normali: `attach["normal"]` varsa o, yoksa yonelime gore +Z.

    CarParts su an yonelimi identity verdigi icin varsayilan normal +Z'dir;
    yeni parca tanimlari `normal` anahtariyla gercek soket yonunu verebilir.
    """
    if not isinstance(attach, dict):
        return None
    raw = attach.get("normal")
    if raw is None:
        orientation = attach.get("orientation")
        if orientation is None:
            return None
        return quat_rotate(orientation, (0.0, 0.0, 1.0))
    try:
        value = (float(raw[0]), float(raw[1]), float(raw[2]))
    except (TypeError, ValueError, IndexError):
        return None
    normal = normalize(value)
    if normal == (0.0, 0.0, 0.0):
        return None
    return normal

_SPAWNS = (
    (5.2, 2.8, -3.5, (205, 92, 72)),
    (6.4, 4.1, -4.8, (86, 128, 196)),
    (7.6, 2.5, -6.0, (229, 182, 74)),
    (5.6, 5.0, -6.6, (108, 178, 116)),
    (6.8, 6.2, -8.2, (186, 128, 204)),
    (8.0, 3.3, -7.6, (214, 122, 74)),
)


@dataclass
class Piece:
    mesh: object
    material: object
    offset: tuple = (0.0, 0.0, 0.0)
    orientation: tuple = (0.0, 0.0, 0.0, 1.0)
    pivot: tuple = (0.0, 0.0, 0.0)
    scale: float = 1.0
    transparent: bool = False


@dataclass
class Item:
    body: RigidBody
    pieces: List[Piece]
    attach: Optional[dict] = None
    attached: bool = False


class PropField:
    def __init__(self, surface, spawn_cubes: bool = True) -> None:
        self._surface = surface
        self._factory = PrimitiveFactory(surface)
        self._world = PhysicsWorld(gravity=(0.0, -9.81, 0.0), iterations=8)
        self._items: List[Item] = []
        self._cubes_enabled = bool(spawn_cubes)

    def load(self, spawn_cubes: Optional[bool] = None) -> None:
        if spawn_cubes is not None:
            self._cubes_enabled = bool(spawn_cubes)
        self._world.add_body(
            RigidBody(
                Plane.through((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
                is_static=True,
                friction=0.85,
                name="ground",
            )
        )
        if self._cubes_enabled:
            self._spawn_cubes()
        _LOG.info("PropField yuklendi (%d obje)", len(self._items))

    def add_item(self, body: RigidBody, pieces: List[Piece], attach: Optional[dict] = None):
        self._world.add_body(body)
        item = Item(body=body, pieces=pieces, attach=attach)
        self._items.append(item)
        return item

    def step(self, dt: float) -> None:
        self._world.step(dt)

    def draw(self, camera) -> None:
        # Once tum opak parcalar, sonra saydam parcalar (camlar) alfa
        # karisimiyla cizilir; boylece cam arkasindaki ic mekan dogru gorunur.
        transparent = []
        for item in self._items:
            position, orientation = self._item_transform(item)
            if any(piece.transparent for piece in item.pieces):
                transparent.append((item, position, orientation))
                opaque = [piece for piece in item.pieces if not piece.transparent]
            else:
                opaque = item.pieces
            if opaque:
                self._draw_pieces(opaque, position, orientation, camera)
        if transparent:
            Drawing.begin_blend_alpha()
            for item, position, orientation in transparent:
                glass = [piece for piece in item.pieces if piece.transparent]
                self._draw_pieces(glass, position, orientation, camera)
            Drawing.end_blend_alpha()

    @staticmethod
    def _item_transform(item):
        """Cizim transformu: takiliysa attach, degilse fizik govdesi."""
        if item.attached and item.attach is not None:
            return PropField._attach_transform(item)
        return item.body.position, item.body.orientation

    @staticmethod
    def _attach_transform(item):
        """Soket transformu; takili cizim ile onizleme ayni kaynagi kullanir."""
        if item.attach is None:
            return None
        return item.attach["position"], item.attach["orientation"]

    def draw_preview(self, body, camera) -> None:
        item = self._find(body)
        if item is None or item.attach is None or item.attached:
            return
        position, orientation = self._attach_transform(item)
        Drawing.begin_blend_alpha()
        self._draw_pieces(item.pieces, position, orientation, camera, tint=_PREVIEW_GHOST)
        Drawing.end_blend_alpha()
        self._draw_pieces(
            item.pieces, position, orientation, camera, tint=_PREVIEW_WIRE, wires=True
        )
        self._draw_target_box(body, position, orientation)

    def _draw_target_box(self, body, attach_position, attach_orientation) -> None:
        """Soket cevresindeki hedef kutusunu attach donusuyle cizer.

        Kutu eskiden dunya eksenlerine hizaliydi; yaw'li araba veya acik
        parcalarda hayaletin ters donmus gibi gorunmesine neden oluyordu.
        Simdi ayni attach kuaterniyonu ile doner.
        """
        try:
            minimum, maximum = body.bounds()
        except (TypeError, ValueError):
            return
        half = (
            (float(maximum[0]) - float(minimum[0])) * 0.5,
            (float(maximum[1]) - float(minimum[1])) * 0.5,
            (float(maximum[2]) - float(minimum[2])) * 0.5,
        )
        signs = (
            (-1.0, -1.0, -1.0),
            (1.0, -1.0, -1.0),
            (1.0, 1.0, -1.0),
            (-1.0, 1.0, -1.0),
            (-1.0, -1.0, 1.0),
            (1.0, -1.0, 1.0),
            (1.0, 1.0, 1.0),
            (-1.0, 1.0, 1.0),
        )
        corners = [
            add(
                attach_position,
                quat_rotate(
                    attach_orientation,
                    (half[0] * sign[0], half[1] * sign[1], half[2] * sign[2]),
                ),
            )
            for sign in signs
        ]
        edges = (
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        )
        Drawing.lines_3d(
            [(corners[start], corners[end]) for start, end in edges], *_PREVIEW_BOX
        )

    def bodies(self) -> List[RigidBody]:
        return [item.body for item in self._items]

    def pick(self, origin, direction, max_distance: float) -> Optional[RigidBody]:
        best = None
        best_distance = float(max_distance)
        for item in self._items:
            if item.attached or item.body.is_static:
                continue
            hit = ray_aabb(origin, direction, item.body.shape)
            if hit is not None and hit.distance < best_distance:
                best_distance = hit.distance
                best = item.body
        return best

    def orientation(self, body):
        return body.orientation

    def set_orientation(self, body, orientation) -> None:
        body.set_orientation(orientation)

    def preview_target(self, body) -> Optional[dict]:
        item = self._find(body)
        if item is None or item.attach is None or item.attached:
            return None
        target = dict(item.attach)
        normal = _attach_normal(target)
        if normal is not None:
            target["normal"] = normal
        return target

    def attach(self, body) -> bool:
        item = self._find(body)
        if item is None or item.attach is None or item.attached:
            return False
        body.active = False
        body.velocity = (0.0, 0.0, 0.0)
        body.angular_velocity = (0.0, 0.0, 0.0)
        body.teleport(item.attach["position"])
        body.set_orientation(item.attach["orientation"])
        item.attached = True
        _LOG.info("parca takildi: %s", body.name)
        return True

    def detach(self, body) -> bool:
        """Takili parcanin bagini koparir; govde yeniden serbest fizige doner."""
        item = self._find(body)
        if item is None or not item.attached:
            return False
        item.attached = False
        body.active = True
        return True

    def unload(self) -> None:
        for item in self._items:
            for piece in item.pieces:
                piece.mesh.unload()
                if piece.material is not None:
                    piece.material.unload()
        self._items.clear()
        _LOG.info("PropField kaldirildi")

    def _draw_pieces(self, pieces, position, orientation, camera, tint=None, wires=False) -> None:
        for piece in pieces:
            offset_world = quat_rotate(orientation, piece.offset)
            world_position = add(position, offset_world)
            world_orientation = quat_normalize(quat_mul(orientation, piece.orientation))
            if wires:
                piece.mesh.draw_wires_rotated(
                    world_position,
                    piece.scale,
                    camera,
                    world_orientation,
                    piece.pivot,
                    tint or (60, 255, 90, 255),
                )
            else:
                piece.mesh.draw_rotated(
                    world_position,
                    piece.scale,
                    camera,
                    world_orientation,
                    piece.pivot,
                    tint,
                )

    def _find(self, body) -> Optional[Item]:
        for item in self._items:
            if item.body is body:
                return item
        return None

    def _spawn_cubes(self) -> None:
        for index, (x, y, z, color) in enumerate(_SPAWNS):
            shape = AABB.from_center((x, y, z), (_CUBE_HALF, _CUBE_HALF, _CUBE_HALF))
            body = RigidBody(
                shape, mass=1.0, restitution=0.18, friction=0.7, name="cube%d" % index
            )
            base_material = Material(base_color=color + (255,), metallic=0.05, roughness=0.55)
            cube_mesh = self._factory.block(
                _CUBE_SIZE, _CUBE_SIZE, _CUBE_SIZE, material=base_material
            )
            mark_material = Material(base_color=(245, 240, 220, 255), metallic=0.0, roughness=0.5)
            mark_mesh = self._factory.block(0.26, 0.1, 0.26, material=mark_material)
            pieces = [
                Piece(mesh=cube_mesh, material=base_material),
                Piece(
                    mesh=mark_mesh,
                    material=mark_material,
                    offset=(0.16, _CUBE_HALF, 0.16),
                ),
            ]
            self.add_item(body, pieces)
