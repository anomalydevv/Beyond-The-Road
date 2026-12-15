"""Buyuk CSG garaj prefabi: ~9 x 7 m, genis kapi boslugu ve ic duzen.

Sozlesme:
    prefab = GaragePrefab(surface)
    prefab.load()
    prefab.draw((x, y, z), yaw_deg, camera)
    bounds = prefab.interior_bounds((x, y, z), yaw_deg)
    prefab.unload()

Yerel koken tabandadir (y=0); genis kapi +Z cephesindedir. Ic tavan 3.7 m.
`interior_bounds` duvar kalinligi dusulmus bos hacmi, yaw donusunden sonra
dunya uzayinda AABB olarak dondurur (araba + cevre parcalari icin yer).
"""

from __future__ import annotations

import math
from typing import List, Optional, Sequence, Tuple

from AnomalyEngine.csg import CsgBuilder, MeshData
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics.math3d import quat_from_euler, quat_rotate
from AnomalyEngine.wrappers.csg_model import CsgModel

_LOG = LogManager.get()

PALETTE = {
    "wall": (146, 130, 106),
    "roof": (72, 66, 60),
    "floor": (108, 100, 88),
    "trim": (198, 188, 166),
    "wood": (128, 96, 64),
    "metal": (92, 92, 88),
    "rubber": (44, 44, 46),
    "barrel": (128, 74, 52),
}

#: Grup -> pixel-art doku yolu (proje kokune goreli). Rubber/barrel duz kalir.
GARAGE_ALBEDO = {
    "wall": "assets/textures/metal_panel.png",
    "roof": "assets/textures/metal_panel.png",
    "floor": "assets/textures/stone_base.png",
    "trim": "assets/textures/metal_panel.png",
    "wood": "assets/textures/wood_wall.png",
    "metal": "assets/textures/metal_panel.png",
}

WIDTH = 9.0
DEPTH = 7.0
WALL_THICKNESS = 0.30
FOUNDATION_HEIGHT = 0.30
WALL_HEIGHT = 3.70
WALL_TOP = FOUNDATION_HEIGHT + WALL_HEIGHT
RIDGE_HEIGHT = 4.75
ROOF_THICKNESS = 0.18
FRONT_Z = DEPTH * 0.5 - WALL_THICKNESS * 0.5
DOOR_WIDTH = 5.40
DOOR_HEIGHT = 3.20

INTERIOR_HALF_X = WIDTH * 0.5 - WALL_THICKNESS
INTERIOR_HALF_Z = DEPTH * 0.5 - WALL_THICKNESS
INTERIOR_MIN_Y = FOUNDATION_HEIGHT
INTERIOR_MAX_Y = WALL_TOP

Vec3 = Tuple[float, float, float]
Box = Tuple[Vec3, Vec3]


def _build_shell() -> MeshData:
    """Taban, duvarlar, alcak cati, kapi cercevesi ve kose soveleri."""
    builder = CsgBuilder()
    builder.add_box(
        (0.0, FOUNDATION_HEIGHT * 0.5, 0.0),
        (WIDTH + 0.4, FOUNDATION_HEIGHT, DEPTH + 0.4),
        group="floor",
    )

    wall_center_y = FOUNDATION_HEIGHT + WALL_HEIGHT * 0.5
    side_x = WIDTH * 0.5 - WALL_THICKNESS * 0.5
    builder.add_box(
        (0.0, wall_center_y, FRONT_Z),
        (WIDTH, WALL_HEIGHT, WALL_THICKNESS),
        group="wall",
    )
    builder.add_box(
        (0.0, wall_center_y, -FRONT_Z),
        (WIDTH, WALL_HEIGHT, WALL_THICKNESS),
        group="wall",
    )
    builder.add_box(
        (side_x, wall_center_y, 0.0),
        (WALL_THICKNESS, WALL_HEIGHT, DEPTH - WALL_THICKNESS),
        group="wall",
    )
    builder.add_box(
        (-side_x, wall_center_y, 0.0),
        (WALL_THICKNESS, WALL_HEIGHT, DEPTH - WALL_THICKNESS),
        group="wall",
    )

    # Alinlik ucgenleri.
    gable_height = RIDGE_HEIGHT - WALL_TOP
    gable_center_y = WALL_TOP + gable_height * 0.5
    half_depth = DEPTH * 0.5
    for x in (-side_x, side_x):
        for z_sign, rotation in ((-1.0, 90.0), (1.0, -90.0)):
            builder.add_wedge(
                (x, gable_center_y, z_sign * half_depth * 0.5),
                (half_depth, gable_height, WALL_THICKNESS),
                group="wall",
                rotation_deg=(0.0, rotation, 0.0),
            )

    # Iki egik cati paneli + mahya kapagi.
    eave_z = DEPTH * 0.5 + 0.4
    rise = RIDGE_HEIGHT - WALL_TOP
    roof_angle = math.degrees(math.atan2(rise, eave_z))
    slope = math.hypot(rise, eave_z)
    panel_center_y = (RIDGE_HEIGHT + WALL_TOP) * 0.5
    panel_center_z = eave_z * 0.5
    builder.add_box(
        (0.0, panel_center_y, panel_center_z),
        (WIDTH + 0.8, ROOF_THICKNESS, slope + 0.15),
        group="roof",
        rotation_deg=(roof_angle, 0.0, 0.0),
    )
    builder.add_box(
        (0.0, panel_center_y, -panel_center_z),
        (WIDTH + 0.8, ROOF_THICKNESS, slope + 0.15),
        group="roof",
        rotation_deg=(-roof_angle, 0.0, 0.0),
    )
    builder.add_box((0.0, RIDGE_HEIGHT + 0.07, 0.0), (WIDTH + 0.9, 0.12, 0.34), group="roof")

    # Genis kapi boslugu.
    builder.cut_box(
        (0.0, FOUNDATION_HEIGHT + DOOR_HEIGHT * 0.5, FRONT_Z),
        (DOOR_WIDTH, DOOR_HEIGHT, 0.7),
    )

    # Kapi cercevesi ve kose soveleri.
    trim_z = FRONT_Z + 0.13
    builder.add_box((-2.72, 1.95, trim_z), (0.18, 3.30, 0.12), group="trim")
    builder.add_box((2.72, 1.95, trim_z), (0.18, 3.30, 0.12), group="trim")
    builder.add_box((0.0, 3.60, trim_z), (5.62, 0.18, 0.12), group="trim")
    for x in (-4.44, 4.44):
        for z in (-3.44, 3.44):
            builder.add_box((x, 2.20, z), (0.16, 3.80, 0.16), group="trim")

    return builder.build()


def _build_interior() -> MeshData:
    """Tezgah, iki raf, varil ve lastik yigini (CSG cut ile lastik delikleri)."""
    builder = CsgBuilder()

    # Arka duvarda tezgah + alt raf.
    builder.add_box((-1.2, 1.16, -2.85), (3.2, 0.12, 0.7), group="wood")
    builder.add_box((-1.2, 0.55, -2.85), (2.9, 0.08, 0.6), group="wood")
    for x in (-2.7, -0.3):
        for z in (-3.1, -2.6):
            builder.add_box((x, 0.73, z), (0.10, 0.86, 0.10), group="metal")

    # Sag duvarda iki raf ve metal ayaklar.
    for shelf_y in (1.90, 2.50):
        builder.add_box((3.9, shelf_y, -0.2), (0.55, 0.08, 2.4), group="wood")
        for z in (-1.0, 0.6):
            builder.add_box((3.95, shelf_y - 0.15, z), (0.50, 0.08, 0.08), group="metal")

    # Arka sag kosede varil + iki metal cember.
    builder.add_cylinder((3.5, 0.75, -2.5), 0.32, 0.90, group="barrel", segments=12)
    builder.add_cylinder((3.5, 0.50, -2.5), 0.34, 0.06, group="metal", segments=12)
    builder.add_cylinder((3.5, 1.00, -2.5), 0.34, 0.06, group="metal", segments=12)

    # On sagda 3 lastiklik yigin; delikler tek silindir kesimiyle acilir.
    for index, center_y in enumerate((0.41, 0.63, 0.85)):
        radius = 0.42 if index % 2 == 0 else 0.37
        builder.add_cylinder((3.3, center_y, 1.9), radius, 0.22, group="rubber", segments=12)
    builder.cut_cylinder((3.3, 0.64, 1.9), 0.24, 0.64, segments=10)

    return builder.build()


def _build_garage_mesh() -> MeshData:
    """Garaj govdesi ve ic duzenini tek mesh'te birlestirir."""
    return _build_shell().merge(_build_interior())


def _world_aabb(
    origin: Sequence[float],
    rotation: Sequence[float],
    local_min: Sequence[float],
    local_max: Sequence[float],
) -> Box:
    """Yerel AABB'yi yaw ile dondurup dunya uzayi AABB'sine yaklastirir."""
    minimum = [math.inf, math.inf, math.inf]
    maximum = [-math.inf, -math.inf, -math.inf]
    for x in (local_min[0], local_max[0]):
        for y in (local_min[1], local_max[1]):
            for z in (local_min[2], local_max[2]):
                rotated = quat_rotate(rotation, (x, y, z))
                world = (
                    rotated[0] + float(origin[0]),
                    rotated[1] + float(origin[1]),
                    rotated[2] + float(origin[2]),
                )
                for axis in range(3):
                    minimum[axis] = min(minimum[axis], world[axis])
                    maximum[axis] = max(maximum[axis], world[axis])
    return (
        (minimum[0], minimum[1], minimum[2]),
        (maximum[0], maximum[1], maximum[2]),
    )


def _collision_locals() -> List[Box]:
    """Uc ana duvar, on duvarin kapi yani segmentleri ve buyuk esyalar."""
    wall_low = FOUNDATION_HEIGHT
    wall_high = WALL_TOP
    front_min = FRONT_Z - WALL_THICKNESS * 0.5
    front_max = FRONT_Z + WALL_THICKNESS * 0.5
    back_min = -FRONT_Z - WALL_THICKNESS * 0.5
    back_max = -FRONT_Z + WALL_THICKNESS * 0.5
    side_low = WIDTH * 0.5 - WALL_THICKNESS
    side_high = WIDTH * 0.5
    door_low = -DOOR_WIDTH * 0.5
    door_high = DOOR_WIDTH * 0.5
    door_top = FOUNDATION_HEIGHT + DOOR_HEIGHT

    boxes: List[Box] = [
        # Arka ve iki yan duvar (acik on cephe disinda).
        ((-4.5, wall_low, back_min), (4.5, wall_high, back_max)),
        ((-side_high, wall_low, -INTERIOR_HALF_Z), (-side_low, wall_high, INTERIOR_HALF_Z)),
        ((side_low, wall_low, -INTERIOR_HALF_Z), (side_high, wall_high, INTERIOR_HALF_Z)),
        # On duvarin acikligin yaninda kalan segmentleri + ust baslik.
        ((-4.5, wall_low, front_min), (door_low, wall_high, front_max)),
        ((door_high, wall_low, front_min), (4.5, wall_high, front_max)),
        ((door_low, door_top, front_min), (door_high, wall_high, front_max)),
        # Ic tezgah, sag raflar ve buyuk varil.
        ((-2.80, 0.30, -3.20), (0.40, 1.28, -2.50)),
        ((3.55, 0.30, -1.40), (4.20, 2.60, 1.00)),
        ((3.15, 0.30, -2.85), (3.85, 1.25, -2.15)),
    ]
    return boxes


class GaragePrefab:
    """Tek garaj mesh'ini cache'leyip konum/yaw ile cizen prefab."""

    def __init__(self, surface) -> None:
        self._surface = surface
        self._model: Optional[CsgModel] = None

    def load(self) -> None:
        """Garaj mesh'ini bir kez uretir ve GPU modelini cache'ler."""
        if self._model is not None:
            return
        self._model = CsgModel(self._surface).build(
            _build_garage_mesh(), PALETTE, albedo=GARAGE_ALBEDO
        )
        _LOG.info("GaragePrefab yuklendi: %d ucgen", self._model.triangle_count)

    def unload(self) -> None:
        """Garaj modelini GPU'dan temizler."""
        if self._model is not None:
            self._model.unload()
            self._model = None
        _LOG.info("GaragePrefab kaldirildi")

    def draw(self, origin, yaw_deg: float, camera) -> None:
        """Garaji taban kokeni etrafinda yaw kadar dondurerek cizer."""
        if self._model is None or camera is None:
            return
        orientation = quat_from_euler(float(yaw_deg), 0.0, 0.0)
        self._model.draw(
            (float(origin[0]), float(origin[1]), float(origin[2])),
            1.0,
            camera,
            orientation=orientation,
        )

    def collision_boxes(self, origin, yaw_deg: float) -> List[Box]:
        """Dunya uzayi yaklasik AABB listesi (duvarlar + tezgah/raf/varil).

        Yerel kutular yaw ile dondurulur; sekiz kosenin min/max'i alinarak
        AABB yaklasimi uretilir. Acik on cephe disinda kalan on duvar
        segmentleri de carpismaya dahildir.
        """
        rotation = quat_from_euler(float(yaw_deg), 0.0, 0.0)
        return [
            _world_aabb(origin, rotation, low, high)
            for low, high in _collision_locals()
        ]

    def interior_bounds(self, origin, yaw_deg: float) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
        """Duvar kalinligi dusulmus ic bos alanin dunya uzayi AABB'si.

        Yerel bos hacim 8.4 x 6.4 m taban ve 3.7 m yuksekliktir; yaw donusu
        sonrasi sekiz kose dunya uzayina tasinip min/max alinir.
        """
        rotation = quat_from_euler(float(yaw_deg), 0.0, 0.0)
        origin_x = float(origin[0])
        origin_y = float(origin[1])
        origin_z = float(origin[2])
        minimum = [math.inf, math.inf, math.inf]
        maximum = [-math.inf, -math.inf, -math.inf]
        for x in (-INTERIOR_HALF_X, INTERIOR_HALF_X):
            for y in (INTERIOR_MIN_Y, INTERIOR_MAX_Y):
                for z in (-INTERIOR_HALF_Z, INTERIOR_HALF_Z):
                    rotated = quat_rotate(rotation, (x, y, z))
                    world = (
                        rotated[0] + origin_x,
                        rotated[1] + origin_y,
                        rotated[2] + origin_z,
                    )
                    for axis in range(3):
                        minimum[axis] = min(minimum[axis], world[axis])
                        maximum[axis] = max(maximum[axis], world[axis])
        return (
            (minimum[0], minimum[1], minimum[2]),
            (maximum[0], maximum[1], maximum[2]),
        )
