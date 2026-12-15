"""TLD baslangic alani: ev + garaj + avlu ve araba parcasi yerlesimi.

Sozlesme:
    area = StartArea(surface, seed=1337)
    area.load()
    area.draw(camera)
    area.unload()

Yerlesim dunya kokeninin bati tarafindadir; yol evin onunden gecer.
`Road.center_x(0)` referans alinir; ev/garaj yolu gorecek sekilde +X yonune
bakar (yaw 90). Garaj icindeki araba govdesi ve parca noktalari
`garage.interior_bounds` ile hesaplanir. Zemin yuksekligi baslangic alani
icin 0 kabul edilir; ev/garaj tabanlari kendi temelleri uzerinde durur.
"""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp, quat_from_euler, quat_rotate

from ..car_parts import _build_part_specs, part_local_bounds
from ..colliders import StaticColliders
from ..world.road import Road
from .garage import DEPTH as GARAGE_DEPTH
from .garage import DOOR_WIDTH as GARAGE_DOOR_WIDTH
from .garage import FOUNDATION_HEIGHT as GARAGE_FLOOR_Y
from .garage import FRONT_Z as GARAGE_FRONT_Z
from .garage import GaragePrefab
from .garage import WALL_THICKNESS as GARAGE_WALL_THICKNESS
from .garage import WALL_TOP as GARAGE_WALL_TOP
from .garage import WIDTH as GARAGE_WIDTH
from .house import DEPTH as HOUSE_DEPTH
from .house import DOOR_WIDTH as HOUSE_DOOR_WIDTH
from .house import FOUNDATION_HEIGHT as HOUSE_FLOOR_Y
from .house import FRONT_Z as HOUSE_FRONT_Z
from .house import HousePrefab
from .house import WALL_THICKNESS as HOUSE_WALL_THICKNESS
from .house import WALL_TOP as HOUSE_WALL_TOP
from .house import WIDTH as HOUSE_WIDTH
from .yard import (
    BARREL_HEIGHT,
    BARREL_RADIUS,
    TANK_BOTTOM,
    TANK_CENTER,
    TANK_HEIGHT,
    TANK_RADIUS,
    YardProps,
)

_LOG = LogManager.get()

Vec3 = Tuple[float, float, float]
Quat = Tuple[float, float, float, float]
PartSpot = Tuple[Vec3, Quat]

HOUSE_BACK = 16.0  # ev merkezinin yol merkezinden batiya uzakligi (m)
HOUSE_Z = 0.0
GARAGE_Z = -10.8
AREA_YAW = 90.0  # kapi +Z yerel yonu dunyada +X (yol) olur
YARD_Z = 11.5
SPAWN_X = 8.6
SPAWN_Z = -2.0
CAN_X = 11.0
CAN_Z = -9.0

#: yard.py'deki uc buyuk varilin yerel XZ konumlari (orada sabit yazili).
_YARD_BARRELS = ((2.7, -2.6), (3.4, -1.9), (2.8, -1.2))

_PART_FLOOR_GAP = 0.01
#: Parcanin gorunur govdesi ile duvar ic yuzu arasinda birakilan pay.
_PART_EDGE_GAP = 0.03
#: Duvara yaslanan parcanin duvar ic yuzune olan kucuk bosluk (z-fighting yok).
_PART_WALL_GAP = 0.02


def _part_local_bounds(spec) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Parcanin attach merkezine gore yerel AABB'si (GLB bbox + fizik kutusu).

    GLB modelinin gercek boyutlari (model offset/olcek/donus dahil) ile fizik
    yari boyutlari birlestirilir; cam/cerceve gibi fizik kutusunu asan
    gorseller ve govde kutulari duvara tasmaz.
    """
    model_low, model_high = part_local_bounds(spec)
    low = [
        min(float(model_low[axis]), -float(spec.half[axis]))
        for axis in range(3)
    ]
    high = [
        max(float(model_high[axis]), float(spec.half[axis]))
        for axis in range(3)
    ]
    return (low[0], low[1], low[2]), (high[0], high[1], high[2])


def _rotated_bounds(spec, orientation):
    """Gorsel AABB'yi parca donusuyle dondurup attach'a gore sinirlar."""
    low, high = _part_local_bounds(spec)
    out_low = [math.inf, math.inf, math.inf]
    out_high = [-math.inf, -math.inf, -math.inf]
    for x in (low[0], high[0]):
        for y in (low[1], high[1]):
            for z in (low[2], high[2]):
                rotated = quat_rotate(orientation, (x, y, z))
                for axis in range(3):
                    out_low[axis] = min(out_low[axis], rotated[axis])
                    out_high[axis] = max(out_high[axis], rotated[axis])
    return tuple(out_low), tuple(out_high)


def _clamp_axis(value: float, low: float, high: float) -> float:
    if low > high:
        return (low + high) * 0.5
    return clamp(float(value), float(low), float(high))


class StartArea:
    """Baslangic ev/garaj/avlusunu yerlestiren ve cizen prefab grubu."""

    def __init__(self, surface, seed: int = 1337) -> None:
        self._surface = surface
        self._seed = int(seed)
        self.road = Road(self._seed)
        road_x = self.road.center_x(0.0)
        self.house_yaw = AREA_YAW
        self.garage_yaw = AREA_YAW
        self.house_origin: Vec3 = (road_x - HOUSE_BACK, 0.0, HOUSE_Z)
        self.garage_origin: Vec3 = (road_x - HOUSE_BACK, 0.0, GARAGE_Z)
        self.yard_origin: Vec3 = (road_x - 14.0, 0.0, YARD_Z)
        self.yard_yaw = 0.0
        self.player_spawn: Vec3 = (road_x - SPAWN_X, 0.0, SPAWN_Z)
        # Araba garaj ic merkezinde durur. Yerel uzunluk ~4.4 m; garaj ic
        # derinligi (yaw sonrasi dunya X) ~6.4 m oldugundan on/arka tampon
        # duvarlara 0.9 m'den fazla mesafede kalir; kaydirma gerekmez.
        self.car_origin: Vec3 = (
            self.garage_origin[0],
            GARAGE_FLOOR_Y,
            self.garage_origin[2],
        )
        # Araba yerel onu +Z'dir; garaj acikligi da yerel +Z cephesindedir.
        # car_yaw, +Z'yi garage_yaw donusunden sonraki aciklik yonune cevirir.
        self.car_yaw: float = self._opening_yaw()
        self.fuel_can_spot: Vec3 = (road_x - CAN_X, 0.0, CAN_Z)
        self.garage_interior: Optional[Tuple[Vec3, Vec3]] = None
        self.house_bounds: Tuple[Vec3, Vec3] = self._house_bounds()
        self.part_spots: Dict[str, PartSpot] = {}
        self._house: Optional[HousePrefab] = None
        self._garage: Optional[GaragePrefab] = None
        self._yard: Optional[YardProps] = None

    # -- yasam dongusu -------------------------------------------------

    def load(self) -> None:
        """Prefablari yukler; garaj ici parca noktalarini hesaplar."""
        if self._house is not None:
            return
        self._house = HousePrefab(self._surface)
        self._garage = GaragePrefab(self._surface)
        self._yard = YardProps(self._surface)
        self._house.load()
        self._garage.load()
        self._yard.load()
        self.garage_interior = self._garage.interior_bounds(
            self.garage_origin, self.garage_yaw
        )
        self.part_spots = self._build_part_spots(self.garage_interior)
        _LOG.info(
            "StartArea yuklendi (seed=%d, %d parca noktasi)",
            self._seed,
            len(self.part_spots),
        )

    def unload(self) -> None:
        """Tum baslangic alani modellerini GPU'dan temizler."""
        if self._yard is not None:
            self._yard.unload()
            self._yard = None
        if self._garage is not None:
            self._garage.unload()
            self._garage = None
        if self._house is not None:
            self._house.unload()
            self._house = None
        self.part_spots = {}
        _LOG.info("StartArea kaldirildi")

    # -- cizim ---------------------------------------------------------

    def draw(self, camera) -> None:
        """Ev, garaj ve avluyu sabit yaw'lariyla cizer."""
        if self._house is not None:
            self._house.draw(self.house_origin, self.house_yaw, camera)
        if self._garage is not None:
            self._garage.draw(self.garage_origin, self.garage_yaw, camera)
        if self._yard is not None:
            self._yard.draw(self.yard_origin, self.yard_yaw, camera)

    # -- zemin ---------------------------------------------------------

    def floor_height(self, x: float, z: float) -> float:
        """Baslangic alani ic taban yuksekligi (disarida 0)."""
        if self.garage_interior is not None:
            low, high = self.garage_interior
            if (
                low[0] - 0.35 <= x <= high[0] + 0.35
                and low[2] - 0.35 <= z <= high[2] + 0.35
            ):
                return low[1]
        low, high = self.house_bounds
        if low[0] <= x <= high[0] and low[2] <= z <= high[2]:
            return HOUSE_FLOOR_Y
        return 0.0

    # -- collider ------------------------------------------------------

    def colliders(self) -> StaticColliders:
        """Statik XZ collider listesi: ev/garaj duvarlari + avlu govdeleri.

        Her cagrida yeni bir liste uretir; DriveScene bir kez alip saklar.
        Ev/garaj tabanlari collider almaz (zemin fizik duzlemi +
        `floor_height` ile cozulur). Citler de bilerek collider almaz.
        Ev/garaj icin B2'nin `collision_boxes(origin, yaw_deg)` API'si varsa
        o kullanilir; yoksa dis duvarlar yaklasik AABB olarak eklenir.
        """
        colliders = StaticColliders()
        if not self._add_prefab_colliders(
            colliders, self._house, HousePrefab, self.house_origin, self.house_yaw
        ):
            self._add_house_walls(colliders)
        if not self._add_prefab_colliders(
            colliders, self._garage, GaragePrefab, self.garage_origin, self.garage_yaw
        ):
            self._add_garage_walls(colliders)
        self._add_yard_colliders(colliders)
        _LOG.info("StartArea colliderlari: %d kutu", colliders.count)
        return colliders

    # -- yardimcilar ---------------------------------------------------

    def _opening_yaw(self) -> float:
        """Garaj acikliginin dunya yaw'i (derece).

        Garaj yerel +Z cephesi (kapi) `garage_yaw` kadar dondugunde aciklik
        yonu `quat_rotate(quat_from_euler(garage_yaw), (0,0,1))` olur. Araba
        onu da +Z oldugundan `car_yaw` bu acidir; 90 -> yerel +Z dunyada +X.
        """
        opening = quat_rotate(
            quat_from_euler(float(self.garage_yaw), 0.0, 0.0),
            (0.0, 0.0, 1.0),
        )
        return math.degrees(math.atan2(opening[0], opening[2]))

    def _house_bounds(self) -> Tuple[Vec3, Vec3]:
        half_x = HOUSE_DEPTH * 0.5 + 0.2
        half_z = HOUSE_WIDTH * 0.5 + 0.2
        origin = self.house_origin
        return (
            (origin[0] - half_x, 0.0, origin[2] - half_z),
            (origin[0] + half_x, HOUSE_FLOOR_Y, origin[2] + half_z),
        )

    def _add_prefab_colliders(
        self,
        colliders: StaticColliders,
        prefab,
        prefab_class,
        origin: Vec3,
        yaw_deg: float,
    ) -> bool:
        """Prefab `collision_boxes(origin, yaw_deg)` sunuyorsa kutulari ekler.

        B2 (paralel dalga) bu API'yi ekleyince otomatik devreye girer. API
        yoksa, hata verirse ya da None donerse False doner ve cagiran taraf
        yaklasik duvar fallback'ini kullanir.
        """
        instance = prefab if prefab is not None else prefab_class(self._surface)
        provider = getattr(instance, "collision_boxes", None)
        if provider is None:
            return False
        try:
            boxes = provider(origin, yaw_deg)
        except Exception as exc:  # noqa: BLE001 - B2 API'si henuz hazir olmayabilir
            _LOG.warning(
                "collision_boxes basarisiz (%s): %s",
                type(instance).__name__,
                exc,
            )
            return False
        if boxes is None:
            return False
        if isinstance(boxes, StaticColliders):
            boxes = boxes.boxes
        added = 0
        for entry in boxes:
            minimum = getattr(entry, "minimum", None)
            maximum = getattr(entry, "maximum", None)
            if minimum is None or maximum is None:
                try:
                    minimum, maximum = entry
                except (TypeError, ValueError):
                    continue
            colliders.add_box(minimum, maximum)
            added += 1
        _LOG.debug("%s: %d collider kutusu", type(instance).__name__, added)
        return True

    def _add_local_box(
        self,
        colliders: StaticColliders,
        origin: Vec3,
        yaw_deg: float,
        center_local: Vec3,
        size_local: Vec3,
    ) -> None:
        """Yerel eksen hizali kutuyu dunyaya tasiyip yaw'li AABB ekler."""
        rotated = quat_rotate(quat_from_euler(float(yaw_deg), 0.0, 0.0), center_local)
        world_center = (
            origin[0] + rotated[0],
            origin[1] + rotated[1],
            origin[2] + rotated[2],
        )
        colliders.add_yawed_box(world_center, size_local, yaw_deg)

    def _add_house_walls(self, colliders: StaticColliders) -> None:
        """Yaklasik ev dis duvarlari; on cephede kapi araligi bos birakilir."""
        wall_height = HOUSE_WALL_TOP
        center_y = wall_height * 0.5
        thickness = HOUSE_WALL_THICKNESS
        half_width = HOUSE_WIDTH * 0.5
        half_gap = HOUSE_DOOR_WIDTH * 0.5
        segment_half = (half_width - half_gap) * 0.5
        segment_center = half_gap + segment_half

        # Arka duvar (tam genislik).
        self._add_local_box(
            colliders,
            self.house_origin,
            self.house_yaw,
            (0.0, center_y, -HOUSE_FRONT_Z),
            (HOUSE_WIDTH, wall_height, thickness),
        )
        # Yan duvarlar.
        side_x = half_width - thickness * 0.5
        side_depth = HOUSE_DEPTH - thickness
        for x in (-side_x, side_x):
            self._add_local_box(
                colliders,
                self.house_origin,
                self.house_yaw,
                (x, center_y, 0.0),
                (thickness, wall_height, side_depth),
            )
        # On duvar: kapi boslugu iki yanda kalir.
        for sign in (-1.0, 1.0):
            self._add_local_box(
                colliders,
                self.house_origin,
                self.house_yaw,
                (sign * segment_center, center_y, HOUSE_FRONT_Z),
                (segment_half * 2.0, wall_height, thickness),
            )

    def _add_garage_walls(self, colliders: StaticColliders) -> None:
        """Yaklasik garaj dis duvarlari; genis kapi araligi bos birakilir."""
        wall_height = GARAGE_WALL_TOP
        center_y = wall_height * 0.5
        thickness = GARAGE_WALL_THICKNESS
        half_width = GARAGE_WIDTH * 0.5
        half_gap = GARAGE_DOOR_WIDTH * 0.5
        segment_half = (half_width - half_gap) * 0.5
        segment_center = half_gap + segment_half

        self._add_local_box(
            colliders,
            self.garage_origin,
            self.garage_yaw,
            (0.0, center_y, -GARAGE_FRONT_Z),
            (GARAGE_WIDTH, wall_height, thickness),
        )
        side_x = half_width - thickness * 0.5
        side_depth = GARAGE_DEPTH - thickness
        for x in (-side_x, side_x):
            self._add_local_box(
                colliders,
                self.garage_origin,
                self.garage_yaw,
                (x, center_y, 0.0),
                (thickness, wall_height, side_depth),
            )
        for sign in (-1.0, 1.0):
            self._add_local_box(
                colliders,
                self.garage_origin,
                self.garage_yaw,
                (sign * segment_center, center_y, GARAGE_FRONT_Z),
                (segment_half * 2.0, wall_height, thickness),
            )

    def _add_yard_colliders(self, colliders: StaticColliders) -> None:
        """Su deposu govdesi ve uc buyuk varil; cit/lastik/tabela yok."""
        tank_center = (
            TANK_CENTER[0],
            TANK_BOTTOM + TANK_HEIGHT * 0.5,
            TANK_CENTER[1],
        )
        self._add_local_box(
            colliders,
            self.yard_origin,
            self.yard_yaw,
            tank_center,
            (TANK_RADIUS * 2.0, TANK_HEIGHT, TANK_RADIUS * 2.0),
        )
        for x, z in _YARD_BARRELS:
            self._add_local_box(
                colliders,
                self.yard_origin,
                self.yard_yaw,
                (x, BARREL_HEIGHT * 0.5, z),
                (BARREL_RADIUS * 2.0, BARREL_HEIGHT, BARREL_RADIUS * 2.0),
            )

    def _build_part_spots(self, interior: Tuple[Vec3, Vec3]) -> Dict[str, PartSpot]:
        """Garaj ici parca noktalari; hepsi ic hacmin icine kelepcelenir.

        - `interior_bounds` duvar kalinligi dusulmus ic yuzdur; duvara yasli
          parcalar bu yuzden yalnizca kucuk bir pay kadar ayrilir.
        - Her parca `spec.half[1]` ile zemine oturur; x/z, gorsel AABB'nin
          parca donusuyle dondurulmus haliyle ic hacmin icine kelepcelenir,
          boylece cam/cerceve gibi tasan gorseller duvara girmez.
        """
        low, high = interior
        min_x, floor_y, min_z = low
        max_x, _max_y, max_z = high
        mid_x = (min_x + max_x) * 0.5
        mid_z = (min_z + max_z) * 0.5
        specs = {spec.part_id: spec for spec in _build_part_specs()}
        spots: Dict[str, PartSpot] = {}

        def add(
            part_id: str,
            x: float,
            z: float,
            yaw: float = 0.0,
            pitch: float = 0.0,
            roll: float = 0.0,
            wall: Optional[str] = None,
        ) -> None:
            spec = specs[part_id]
            orientation = quat_from_euler(yaw, pitch, roll)
            low_v, high_v = _rotated_bounds(spec, orientation)
            cx = _clamp_axis(
                x,
                min_x - low_v[0] + _PART_EDGE_GAP,
                max_x - high_v[0] - _PART_EDGE_GAP,
            )
            cz = _clamp_axis(
                z,
                min_z - low_v[2] + _PART_EDGE_GAP,
                max_z - high_v[2] - _PART_EDGE_GAP,
            )
            if wall == "back":
                cx = min_x - low_v[0] + _PART_WALL_GAP
            elif wall == "side_min":
                cz = min_z - low_v[2] + _PART_WALL_GAP
            elif wall == "side_max":
                cz = max_z - high_v[2] - _PART_WALL_GAP
            position = (cx, floor_y + spec.half[1] + _PART_FLOOR_GAP, cz)
            spots[part_id] = (position, orientation)

        # Kapilar (cam dahil) karsilikli duvarlara yaslanir.
        add("door_left", min_x, mid_z - 1.9, 2.0, 0.0, 15.0, wall="back")
        add("door_right", mid_x + 1.6, max_z, 90.0, 0.0, 13.0, wall="side_max")
        # On/arka cam ayri duvarlara hafif egik yaslanir.
        add("windshield", mid_x - 0.7, max_z, 0.0, 12.0, 0.0, wall="side_max")
        add("rear_glass", mid_x - 1.2, min_z, 0.0, -12.0, 0.0, wall="side_min")
        # Kaput zeminde yatik; tampon guney duvarina yasli.
        add("hood", mid_x - 0.7, mid_z - 2.2, 18.0)
        add("bumper", mid_x + 0.35, min_z, 0.0, -12.0, 0.0, wall="side_min")
        # Sofor/yolcu koltugu ve direksiyon seti kuzey yarisinda.
        add("seat", mid_x - 1.7, mid_z + 1.4, 40.0)
        add("seat_passenger", mid_x - 0.5, mid_z + 1.35, -40.0)
        # Direksiyon dikey (jant zeminde durur), kolon ayakta.
        add("steering_wheel", mid_x + 0.9, mid_z + 2.6, 70.0)
        add("steering_column", mid_x + 2.0, mid_z + 3.3, 25.0)
        # Motor bolmesi parcalari: motor zeminde, radyator kuzey duvarinda,
        # aku motorun yaninda zeminde.
        add("engine", mid_x - 1.5, mid_z + 2.6)
        add("radiator", mid_x - 2.0, max_z, 0.0, 0.0, 0.0, wall="side_max")
        add("battery", mid_x - 0.7, mid_z + 3.2)
        return spots
