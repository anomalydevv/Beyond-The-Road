"""Ev kapilari: on kapi + depo kapi, menteseli ve Dragger'a hazir.

Sozlesme:
    doors = HouseDoors(surface, house_origin, house_yaw)
    doors.load()
    doors.update(dt)
    doors.draw(camera)
    doors.unload()

Konumlar `house.py` olculerinden turetilir: on kapi +Z cephesinde, depo
kapisi ic bolme duvarindaki CSG boslugunda. Iki kanat da Y ekseninde 0..95
derece acilir; menteşe pivotu kapi kenarindadir. Gorsel kanat ayri olculu
CSG kutusudur (sicak ahsap); `door_wood` dokusu C1'de baglanacak.

`hinges` sozlugu `front_door` ve `storage_door` anahtarlarini tasir.
Ray isabeti once isim, sonra kanat kutusu, en son menteşe yakinligi ile
eslesir. Sinif raylib cagirmaz; cizim `CsgModel` sarmalayicisindan gecer.
"""

from __future__ import annotations

from typing import Dict, Optional, Sequence, Tuple

from AnomalyEngine.csg import CsgBuilder, MeshData
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import (
    add,
    distance,
    quat_from_axis_angle,
    quat_from_euler,
    quat_mul,
    quat_rotate,
    sub,
)
from AnomalyEngine.wrappers.csg_model import CsgModel

from ..interact.hinge import (
    HingedPart,
    ray_hit_name,
    ray_hit_ok,
    ray_hit_point,
)
from .house import (
    DIVIDER_Z,
    DOOR_HEIGHT,
    DOOR_WIDTH,
    FOUNDATION_HEIGHT,
    FRONT_Z,
    STORAGE_DOOR_CX,
    STORAGE_DOOR_HEIGHT,
    STORAGE_DOOR_WIDTH,
)

_LOG = LogManager.get()

Vec3 = Tuple[float, float, float]

PALETTE = {
    "door": (124, 82, 52),
    "trim": (206, 196, 176),
}

#: Kapi kanatlari ahsap dokusuyla cizilir (renk yerine doku).
DOOR_ALBEDO = {
    "door": "assets/textures/door_wood.png",
}

FRONT_DOOR_ID = "front_door"
STORAGE_DOOR_ID = "storage_door"

FRONT_LEAF_WIDTH = DOOR_WIDTH - 0.05
FRONT_LEAF_HEIGHT = DOOR_HEIGHT - 0.06
FRONT_LEAF_THICKNESS = 0.055
FRONT_LEAF_CENTER = (
    0.0,
    FOUNDATION_HEIGHT + 0.03 + FRONT_LEAF_HEIGHT * 0.5,
    FRONT_Z,
)

STORAGE_LEAF_WIDTH = STORAGE_DOOR_WIDTH - 0.05
STORAGE_LEAF_HEIGHT = STORAGE_DOOR_HEIGHT - 0.06
STORAGE_LEAF_THICKNESS = 0.050
STORAGE_LEAF_CENTER = (
    STORAGE_DOOR_CX,
    FOUNDATION_HEIGHT + 0.03 + STORAGE_LEAF_HEIGHT * 0.5,
    DIVIDER_Z,
)

_MAX_ANGLE = 95.0
_HIT_MARGIN = 0.07
_HINGE_NEAR_RADIUS = 0.26

_ALIASES = {
    "front_door": FRONT_DOOR_ID,
    "ev_kapisi": FRONT_DOOR_ID,
    "storage_door": STORAGE_DOOR_ID,
    "depo_kapisi": STORAGE_DOOR_ID,
}


def _build_leaf(width: float, height: float, thickness: float) -> MeshData:
    """Kanat: ana panel + iki yuzde kabartma paneller + kapi kolu."""
    builder = CsgBuilder()
    builder.add_box((0.0, 0.0, 0.0), (width, height, thickness), group="door")
    for z_sign in (-1.0, 1.0):
        for panel_y in (-height * 0.22, height * 0.20):
            builder.add_box(
                (0.0, panel_y, z_sign * (thickness * 0.5 + 0.006)),
                (width * 0.62, height * 0.26, 0.012),
                group="door",
            )
    builder.add_box(
        (width * 0.5 - 0.10, 0.0, 0.0),
        (0.05, 0.15, thickness + 0.10),
        group="trim",
    )
    return builder.build()


def _id_from_name(name: str) -> Optional[str]:
    low = str(name).lower()
    for alias, part_id in _ALIASES.items():
        if alias in low:
            return part_id
    return None


class _HouseHinge(HingedPart):
    """Ev yaw'ini bilen mentese: isabet kutusu taban donusunu de uygular.

    `HingedPart.contains_point` taban yonelimi identity varsayar. Ev
    kapilari yaw ile yerlestirildigi icin kapali kanat eksenleri dunyada
    donmustur; bu alt sinif noktayi once taban donusunun tersiyle kanat
    yereline cevirir.
    """

    def __init__(self, *args, base_rotation=None, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.base_rotation = (
            tuple(float(value) for value in base_rotation)
            if base_rotation is not None
            else (0.0, 0.0, 0.0, 1.0)
        )

    def contains_point(self, point, margin: float = 0.06) -> bool:
        half = self.half_extents
        if half[0] <= 0.0 and half[1] <= 0.0 and half[2] <= 0.0:
            return False
        target = (float(point[0]), float(point[1]), float(point[2]))
        pivot_world = self.world_pivot()
        hinge_rotation = self.orientation()
        inverse_hinge = (
            -hinge_rotation[0],
            -hinge_rotation[1],
            -hinge_rotation[2],
            hinge_rotation[3],
        )
        inverse_base = (
            -self.base_rotation[0],
            -self.base_rotation[1],
            -self.base_rotation[2],
            self.base_rotation[3],
        )
        center_offset = sub(self.center, pivot_world)
        local = quat_rotate(
            inverse_base,
            sub(
                quat_rotate(inverse_hinge, sub(target, pivot_world)),
                center_offset,
            ),
        )
        return (
            abs(local[0]) <= half[0] + margin
            and abs(local[1]) <= half[1] + margin
            and abs(local[2]) <= half[2] + margin
        )


class HouseDoors:
    """On kapi ve depo kapisini tek mentese grubu olarak yonetir."""

    def __init__(self, surface, house_origin, house_yaw: float = 0.0) -> None:
        self._surface = surface
        self._origin = (
            float(house_origin[0]),
            float(house_origin[1]),
            float(house_origin[2]),
        )
        self._rotation = quat_from_euler(float(house_yaw), 0.0, 0.0)
        self._models: Dict[str, CsgModel] = {}
        self._base_centers: Dict[str, Vec3] = {}
        self.hinges: Dict[str, HingedPart] = {}
        self._build_hinges()

    # -- kurulum -----------------------------------------------------------

    def _build_hinges(self) -> None:
        self._register(
            FRONT_DOOR_ID,
            FRONT_LEAF_CENTER,
            FRONT_LEAF_WIDTH,
            FRONT_LEAF_HEIGHT,
            FRONT_LEAF_THICKNESS,
        )
        self._register(
            STORAGE_DOOR_ID,
            STORAGE_LEAF_CENTER,
            STORAGE_LEAF_WIDTH,
            STORAGE_LEAF_HEIGHT,
            STORAGE_LEAF_THICKNESS,
        )
        # Baslangicta ev kapisi aralik: oyuncu iceri rahat girebilsin.
        self.hinges[FRONT_DOOR_ID].angle = 62.0

    def _register(
        self,
        part_id: str,
        local_center: Sequence[float],
        width: float,
        height: float,
        thickness: float,
    ) -> None:
        center_world = add(self._origin, quat_rotate(self._rotation, local_center))
        pivot_world = quat_rotate(
            self._rotation, (-width * 0.5, 0.0, 0.0)
        )
        self._base_centers[part_id] = center_world
        self.hinges[part_id] = _HouseHinge(
            axis="y",
            pivot=pivot_world,
            min_angle=0.0,
            max_angle=_MAX_ANGLE,
            sign=1.0,
            stiffness=65.0,
            damping=0.9,
            part_id=part_id,
            center=center_world,
            half_extents=(width * 0.5, height * 0.5, thickness * 0.5 + 0.01),
            base_rotation=self._rotation,
        )

    # -- yasam dongusu -----------------------------------------------------

    def load(self) -> None:
        """Iki kanat mesh'ini uretir ve GPU modellerini cache'ler."""
        if self._models:
            return
        self._models[FRONT_DOOR_ID] = CsgModel(self._surface).build(
            _build_leaf(FRONT_LEAF_WIDTH, FRONT_LEAF_HEIGHT, FRONT_LEAF_THICKNESS),
            PALETTE,
            albedo=DOOR_ALBEDO,
        )
        self._models[STORAGE_DOOR_ID] = CsgModel(self._surface).build(
            _build_leaf(
                STORAGE_LEAF_WIDTH,
                STORAGE_LEAF_HEIGHT,
                STORAGE_LEAF_THICKNESS,
            ),
            PALETTE,
            albedo=DOOR_ALBEDO,
        )
        _LOG.info("HouseDoors yuklendi: %d kapi", len(self._models))

    def unload(self) -> None:
        """Kapi modellerini GPU'dan temizler."""
        for model in self._models.values():
            model.unload()
        self._models.clear()
        _LOG.info("HouseDoors kaldirildi")

    def update(self, dt: float) -> None:
        """Iki mentese yayini da ilerletir (sahne her karede cagirmali)."""
        for hinge in self.hinges.values():
            hinge.update(dt)

    def draw(self, camera) -> None:
        """Kanatlari guncel mentese acisiyla cizer."""
        if camera is None or not self._models:
            return
        for part_id, hinge in self.hinges.items():
            model = self._models.get(part_id)
            if model is None:
                continue
            base_center = self._base_centers[part_id]
            pivot_world = hinge.world_pivot()
            angle_rotation = quat_from_axis_angle(
                (0.0, 1.0, 0.0), hinge.angle * hinge.sign
            )
            center = add(
                pivot_world,
                quat_rotate(angle_rotation, sub(base_center, pivot_world)),
            )
            orientation = quat_mul(angle_rotation, self._rotation)
            model.draw(center, 1.0, camera, orientation=orientation)

    # -- isabet ------------------------------------------------------------

    def hinge_from_hit(self, hit):
        """Ray isabetini kapi kanadina/menteşesine eslestirir."""
        if not ray_hit_ok(hit):
            return None
        name = ray_hit_name(hit)
        if name:
            part_id = _id_from_name(name)
            if part_id is not None:
                return self.hinges.get(part_id)
        point = ray_hit_point(hit)
        if point is None:
            return None
        best = None
        best_distance = float("inf")
        for hinge in self.hinges.values():
            if hinge.contains_point(point, _HIT_MARGIN):
                current = distance(point, hinge.world_pivot())
                if current < best_distance:
                    best_distance = current
                    best = hinge
        if best is not None:
            return best
        for hinge in self.hinges.values():
            current = distance(point, hinge.world_pivot())
            if current <= _HINGE_NEAR_RADIUS and current < best_distance:
                best_distance = current
                best = hinge
        return best

    def hinge_id_from_hit(self, hit):
        hinge = self.hinge_from_hit(hit)
        return None if hinge is None else hinge.part_id
