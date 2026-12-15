"""TLD baslangic evi prefabi: 8 x 7 m, CSG ile kapi ve iki pencere boslugu.

Sozlesme:
    prefab = HousePrefab(surface)
    prefab.load()
    prefab.draw((x, y, z), yaw_deg, camera)
    boxes = prefab.collision_boxes((x, y, z), yaw_deg)
    prefab.unload()

Yerel koken tabandadir (y=0); kapi +Z cephesindedir. Ev ici v4 karariyla
TEK ODA + DEPO olarak bolunur: on tarafta karyola, dolap, masa + sandalye ve
soba; arkada raflar, kasa yigini ve alet panosu. Ic bolme duvari CSG ile
kesilerek depo kapi boslugu acilir.

Grup anahtarlari (C1 texture baglamaya hazir):
    wall, trim, foundation, roof, floor, glass, wall_inner, furniture, door

Camlar kesimden etkilenmesin diye kesicisiz ikinci builder'da uretilip ana
mesh'e merge edilir. Mobilya da kesicisiz builder'dadir; boylece kapi/pencere
kesimleri esyalari yanlislikla kesmez.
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
    "wall": (168, 142, 104),
    "roof": (76, 66, 58),
    "floor": (112, 96, 76),
    "trim": (208, 194, 168),
    "glass": (40, 54, 68),
    "foundation": (122, 116, 106),
    "wall_inner": (186, 170, 142),
    "furniture": (128, 96, 64),
    "door": (112, 76, 50),
}

#: Grup -> pixel-art doku yolu (proje kokune goreli). Glass bilerek duz kalir.
HOUSE_ALBEDO = {
    "wall": "assets/textures/wood_wall.png",
    "trim": "assets/textures/wood_wall.png",
    "foundation": "assets/textures/stone_base.png",
    "roof": "assets/textures/roof_tile.png",
    "floor": "assets/textures/floor_wood.png",
    "door": "assets/textures/door_wood.png",
    "wall_inner": "assets/textures/wood_wall.png",
    "furniture": "assets/textures/floor_wood.png",
}

WIDTH = 8.0
DEPTH = 7.0
WALL_THICKNESS = 0.24
FOUNDATION_HEIGHT = 0.35
WALL_HEIGHT = 2.65
WALL_TOP = FOUNDATION_HEIGHT + WALL_HEIGHT
RIDGE_HEIGHT = 4.55
ROOF_THICKNESS = 0.16
FRONT_Z = DEPTH * 0.5 - WALL_THICKNESS * 0.5
DOOR_WIDTH = 1.15
DOOR_HEIGHT = 2.10
WINDOW_WIDTH = 1.30
WINDOW_HEIGHT = 1.15
WINDOW_CENTER_Y = 1.85
WINDOW_OFFSET_X = 2.35

# Ic duzen: tek oda (on) + depo (arka).
INNER_HALF_X = WIDTH * 0.5 - WALL_THICKNESS
INNER_HALF_Z = DEPTH * 0.5 - WALL_THICKNESS
DIVIDER_Z = -0.90
DIVIDER_THICKNESS = 0.16
DIVIDER_FRONT = DIVIDER_Z + DIVIDER_THICKNESS * 0.5
DIVIDER_BACK = DIVIDER_Z - DIVIDER_THICKNESS * 0.5
STORAGE_DOOR_WIDTH = 0.95
STORAGE_DOOR_HEIGHT = 2.05
STORAGE_DOOR_CX = 1.55

Vec3 = Tuple[float, float, float]
Box = Tuple[Vec3, Vec3]


def _build_shell() -> MeshData:
    """Taban, duvarlar, alcak cati, veranda, basamak ve dis sove."""
    builder = CsgBuilder()
    builder.add_box(
        (0.0, FOUNDATION_HEIGHT * 0.5, 0.0),
        (WIDTH + 0.2, FOUNDATION_HEIGHT, DEPTH + 0.2),
        group="floor",
    )

    # Taban bandi (disaridan gorunen tas temel); slab'e yaslanir, ic ice girmez.
    band_z = DEPTH * 0.5 + 0.11
    band_x = WIDTH * 0.5 + 0.11
    builder.add_box((0.0, 0.15, band_z), (WIDTH + 0.2, 0.30, 0.12), group="foundation")
    builder.add_box((0.0, 0.15, -band_z), (WIDTH + 0.2, 0.30, 0.12), group="foundation")
    for x in (-band_x, band_x):
        builder.add_box((x, 0.15, 0.0), (0.12, 0.30, DEPTH + 0.2), group="foundation")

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

    # Alinlik ucgenleri: her ucta iki dik ucgen wedge, zirve z=0.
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
    panel_width = WIDTH + 0.8
    builder.add_box(
        (0.0, panel_center_y, panel_center_z),
        (panel_width, ROOF_THICKNESS, slope + 0.15),
        group="roof",
        rotation_deg=(roof_angle, 0.0, 0.0),
    )
    builder.add_box(
        (0.0, panel_center_y, -panel_center_z),
        (panel_width, ROOF_THICKNESS, slope + 0.15),
        group="roof",
        rotation_deg=(-roof_angle, 0.0, 0.0),
    )
    builder.add_box((0.0, RIDGE_HEIGHT + 0.07, 0.0), (WIDTH + 0.9, 0.12, 0.34), group="roof")

    # Veranda, basamak, iki direk ve egik veranda cati.
    builder.add_box((0.0, 0.20, DEPTH * 0.5 + 0.75), (WIDTH - 0.4, 0.28, 1.5), group="floor")
    builder.add_box((0.0, 0.12, DEPTH * 0.5 + 1.85), (2.4, 0.24, 0.7), group="floor")
    for x in (-3.5, 3.5):
        builder.add_box((x, 1.69, DEPTH * 0.5 + 1.4), (0.16, 2.7, 0.16), group="trim")
    builder.add_box(
        (0.0, 3.12, DEPTH * 0.5 + 1.05),
        (WIDTH - 0.2, 0.14, 1.7),
        group="roof",
        rotation_deg=(14.0, 0.0, 0.0),
    )

    # Kapi ve iki pencere boslugu (tum duvarlardan global kesilir).
    builder.cut_box((0.0, FOUNDATION_HEIGHT + DOOR_HEIGHT * 0.5, FRONT_Z), (DOOR_WIDTH, DOOR_HEIGHT, 0.6))
    for x in (-WINDOW_OFFSET_X, WINDOW_OFFSET_X):
        builder.cut_box((x, WINDOW_CENTER_Y, FRONT_Z), (WINDOW_WIDTH, WINDOW_HEIGHT, 0.6))

    # Kapi ve pencere cerceveleri (dis sove).
    trim_z = FRONT_Z + 0.13
    builder.add_box((-0.615, 1.40, trim_z), (0.09, 2.16, 0.10), group="trim")
    builder.add_box((0.615, 1.40, trim_z), (0.09, 2.16, 0.10), group="trim")
    builder.add_box((0.0, 2.50, trim_z), (1.32, 0.10, 0.10), group="trim")
    for x in (-WINDOW_OFFSET_X, WINDOW_OFFSET_X):
        builder.add_box((x - 0.665, WINDOW_CENTER_Y, trim_z), (0.09, 1.30, 0.10), group="trim")
        builder.add_box((x + 0.665, WINDOW_CENTER_Y, trim_z), (0.09, 1.30, 0.10), group="trim")
        builder.add_box((x, WINDOW_CENTER_Y - 0.665, trim_z), (1.42, 0.09, 0.10), group="trim")
        builder.add_box((x, WINDOW_CENTER_Y + 0.665, trim_z), (1.42, 0.09, 0.10), group="trim")

    # Ic taraftaki kapi kasasi (C1'de "door" dokusuna baglanacak).
    inner_trim_z = INNER_HALF_Z - 0.03
    builder.add_box((-0.62, 1.40, inner_trim_z), (0.08, 2.16, 0.06), group="door")
    builder.add_box((0.62, 1.40, inner_trim_z), (0.08, 2.16, 0.06), group="door")
    builder.add_box((0.0, 2.50, inner_trim_z), (1.32, 0.10, 0.06), group="door")

    # Kose soveleri.
    for x in (-3.95, 3.95):
        for z in (-3.45, 3.45):
            builder.add_box((x, 1.69, z), (0.13, 2.72, 0.13), group="trim")

    return builder.build()


def _build_divider() -> MeshData:
    """Ic bolme duvari + depo kapi boslugu (CSG cut), kasa ve ic tavan."""
    builder = CsgBuilder()
    builder.add_box(
        (0.0, FOUNDATION_HEIGHT + WALL_HEIGHT * 0.5, DIVIDER_Z),
        (INNER_HALF_X * 2.0, WALL_HEIGHT, DIVIDER_THICKNESS),
        group="wall_inner",
    )
    builder.add_box(
        (0.0, WALL_TOP - 0.04, 0.0),
        (INNER_HALF_X * 2.0, 0.08, INNER_HALF_Z * 2.0),
        group="wall_inner",
    )
    builder.cut_box(
        (
            STORAGE_DOOR_CX,
            FOUNDATION_HEIGHT + STORAGE_DOOR_HEIGHT * 0.5,
            DIVIDER_Z,
        ),
        (STORAGE_DOOR_WIDTH, STORAGE_DOOR_HEIGHT, 0.6),
    )

    frame_y = FOUNDATION_HEIGHT + 2.13 * 0.5
    jamb = STORAGE_DOOR_WIDTH * 0.5 + 0.04
    builder.add_box(
        (STORAGE_DOOR_CX - jamb, frame_y, DIVIDER_Z),
        (0.08, 2.13, 0.20),
        group="door",
    )
    builder.add_box(
        (STORAGE_DOOR_CX + jamb, frame_y, DIVIDER_Z),
        (0.08, 2.13, 0.20),
        group="door",
    )
    builder.add_box(
        (
            STORAGE_DOOR_CX,
            FOUNDATION_HEIGHT + STORAGE_DOOR_HEIGHT + 0.04,
            DIVIDER_Z,
        ),
        (STORAGE_DOOR_WIDTH + 0.16, 0.08, 0.20),
        group="door",
    )
    return builder.build()


def _build_furniture() -> MeshData:
    """Oda mobilyasi ve depo duzeni (kesicisiz; dusuk poly kutu/CSG)."""
    builder = CsgBuilder()

    # -- ODA: karyola (sol duvarda, basi bolmeye donuk) --------------------
    builder.add_box((-3.15, 0.525, 0.55), (1.05, 0.35, 2.05), group="furniture")
    builder.add_box((-3.15, 0.78, 0.55), (0.95, 0.16, 1.95), group="furniture")
    builder.add_box((-3.15, 0.90, 1.30), (0.72, 0.10, 0.34), group="furniture")
    builder.add_box((-3.15, 0.95, -0.51), (1.05, 0.62, 0.08), group="furniture")

    # -- ODA: dolap (sag duvarda) ------------------------------------------
    builder.add_box((3.42, 1.25, 0.05), (0.62, 1.80, 1.30), group="furniture")
    builder.add_box((3.42, 2.19, 0.05), (0.68, 0.08, 1.36), group="furniture")
    builder.add_box((3.095, 1.25, -0.31), (0.04, 1.62, 0.56), group="door")
    builder.add_box((3.095, 1.25, 0.31), (0.04, 1.62, 0.56), group="door")
    builder.add_box((3.05, 1.25, -0.06), (0.04, 0.18, 0.05), group="trim")
    builder.add_box((3.05, 1.25, 0.06), (0.04, 0.18, 0.05), group="trim")

    # -- ODA: masa + sandalye (on-sol) -------------------------------------
    builder.add_box((-1.30, 1.09, 2.00), (1.25, 0.07, 0.75), group="furniture")
    for x in (-1.86, -0.74):
        for z in (1.68, 2.32):
            builder.add_box((x, 0.72, z), (0.08, 0.74, 0.08), group="furniture")
    builder.add_box((-1.30, 0.80, 2.68), (0.48, 0.06, 0.45), group="furniture")
    for x in (-1.52, -1.08):
        for z in (2.49, 2.87):
            builder.add_box((x, 0.56, z), (0.05, 0.42, 0.05), group="furniture")
    builder.add_box((-1.30, 1.12, 2.89), (0.48, 0.64, 0.06), group="furniture")

    # -- ODA: soba (on-sag kose) -------------------------------------------
    builder.add_box((2.55, 0.38, 2.55), (0.92, 0.06, 0.92), group="trim")
    builder.add_box((2.55, 0.78, 2.55), (0.62, 0.74, 0.62), group="furniture")
    builder.add_box((2.55, 1.175, 2.55), (0.70, 0.05, 0.70), group="trim")
    builder.add_box((2.55, 0.75, 2.23), (0.36, 0.30, 0.04), group="trim")
    builder.add_cylinder((2.55, 1.95, 2.55), 0.075, 1.55, group="trim", segments=10)
    builder.add_cylinder((2.55, 2.70, 2.55), 0.10, 0.08, group="trim", segments=10)

    # -- DEPO: arka duvarda raf --------------------------------------------
    for shelf_y in (0.72, 1.20, 1.68):
        builder.add_box((-2.65, shelf_y, -3.00), (1.55, 0.05, 0.42), group="furniture")
    for x in (-3.40, -1.90):
        builder.add_box((x, 1.075, -3.00), (0.07, 1.45, 0.42), group="furniture")

    # -- DEPO: sol duvarda raf ---------------------------------------------
    for shelf_y in (0.72, 1.20, 1.68):
        builder.add_box((-3.50, shelf_y, -1.90), (0.42, 0.05, 1.20), group="furniture")
    for z in (-2.45, -1.35):
        builder.add_box((-3.50, 1.075, z), (0.42, 1.45, 0.07), group="furniture")

    # -- DEPO: kasa / tahta kutu yigini (sagda) ----------------------------
    builder.add_box((2.90, 0.65, -2.75), (0.62, 0.60, 0.62), group="furniture")
    builder.add_box((2.90, 1.22, -2.75), (0.56, 0.54, 0.56), group="furniture")
    builder.add_box((2.90, 0.62, -2.08), (0.54, 0.54, 0.54), group="furniture")
    builder.add_box((2.90, 0.96, -2.75), (0.58, 0.04, 0.58), group="trim")
    builder.add_box((2.90, 1.51, -2.75), (0.52, 0.04, 0.52), group="trim")
    builder.add_box((2.90, 0.90, -2.08), (0.50, 0.04, 0.50), group="trim")

    # -- DEPO: alet panosu (bolme duvarinin depo yuzunde) ------------------
    builder.add_box((-1.20, 1.75, -1.00), (1.30, 0.85, 0.04), group="furniture")
    builder.add_box((-1.45, 1.65, -1.035), (0.05, 0.38, 0.03), group="trim")
    builder.add_box((-1.45, 1.85, -1.04), (0.18, 0.07, 0.04), group="trim")
    builder.add_box((-0.95, 1.68, -1.035), (0.05, 0.42, 0.03), group="trim")
    builder.add_box((-0.95, 1.90, -1.04), (0.12, 0.06, 0.04), group="trim")

    return builder.build()


def _build_detail() -> MeshData:
    """Kesicisiz detaylar: cam panelleri, kayit citalari, esik."""
    builder = CsgBuilder()
    for x in (-WINDOW_OFFSET_X, WINDOW_OFFSET_X):
        builder.add_box((x, WINDOW_CENTER_Y, FRONT_Z + 0.01), (1.22, 1.08, 0.05), group="glass")
        builder.add_box((x, WINDOW_CENTER_Y, FRONT_Z + 0.06), (0.055, 1.12, 0.06), group="trim")
        builder.add_box((x, WINDOW_CENTER_Y, FRONT_Z + 0.06), (1.26, 0.055, 0.06), group="trim")
    builder.add_box((0.0, FOUNDATION_HEIGHT + 0.03, FRONT_Z), (1.30, 0.06, 0.30), group="trim")
    return builder.build()


def _build_house_mesh() -> MeshData:
    """Ev mesh'ini (govde + ic bolme + mobilya + kesicisiz detay) birlestirir."""
    return (
        _build_shell()
        .merge(_build_divider())
        .merge(_build_furniture())
        .merge(_build_detail())
    )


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
    """Duvarlar (kapi/pencere payli), ic bolme ve buyuk mobilya kutulari."""
    wall_low = FOUNDATION_HEIGHT
    wall_high = WALL_TOP
    front_min = FRONT_Z - WALL_THICKNESS * 0.5
    front_max = FRONT_Z + WALL_THICKNESS * 0.5
    back_min = -FRONT_Z - WALL_THICKNESS * 0.5
    back_max = -FRONT_Z + WALL_THICKNESS * 0.5
    side_low = WIDTH * 0.5 - WALL_THICKNESS
    side_high = WIDTH * 0.5

    # Pencere araligi: merkez +-2.35, genislik 1.30 -> x 1.70..3.00.
    win_low = WINDOW_CENTER_Y - WINDOW_HEIGHT * 0.5
    win_high = WINDOW_CENTER_Y + WINDOW_HEIGHT * 0.5
    door_low = -DOOR_WIDTH * 0.5
    door_high = DOOR_WIDTH * 0.5
    door_top = FOUNDATION_HEIGHT + DOOR_HEIGHT

    boxes: List[Box] = [
        # On duvar: kapi ve pencere bosluklarina pay birakilir.
        ((-4.0, wall_low, front_min), (-3.0, wall_high, front_max)),
        ((-3.0, wall_low, front_min), (-1.7, win_low, front_max)),
        ((-3.0, win_high, front_min), (-1.7, wall_high, front_max)),
        ((-1.7, wall_low, front_min), (door_low, wall_high, front_max)),
        ((door_low, door_top, front_min), (door_high, wall_high, front_max)),
        ((door_high, wall_low, front_min), (1.7, wall_high, front_max)),
        ((1.7, wall_low, front_min), (3.0, win_low, front_max)),
        ((1.7, win_high, front_min), (3.0, wall_high, front_max)),
        ((3.0, wall_low, front_min), (4.0, wall_high, front_max)),
        # Arka duvar.
        ((-4.0, wall_low, back_min), (4.0, wall_high, back_max)),
        # Yan duvarlar.
        ((-side_high, wall_low, -INNER_HALF_Z), (-side_low, wall_high, INNER_HALF_Z)),
        ((side_low, wall_low, -INNER_HALF_Z), (side_high, wall_high, INNER_HALF_Z)),
    ]

    # Ic bolme: depo kapi boslugu ile segmentlere bolunur.
    storage_low = STORAGE_DOOR_CX - STORAGE_DOOR_WIDTH * 0.5
    storage_high = STORAGE_DOOR_CX + STORAGE_DOOR_WIDTH * 0.5
    storage_top = FOUNDATION_HEIGHT + STORAGE_DOOR_HEIGHT
    boxes.extend(
        [
            (
                (-INNER_HALF_X, wall_low, DIVIDER_BACK),
                (storage_low, wall_high, DIVIDER_FRONT),
            ),
            (
                (storage_low, storage_top, DIVIDER_BACK),
                (storage_high, wall_high, DIVIDER_FRONT),
            ),
            (
                (storage_high, wall_low, DIVIDER_BACK),
                (INNER_HALF_X, wall_high, DIVIDER_FRONT),
            ),
        ]
    )

    # Buyuk mobilya: dolap, soba, karyola, raflar ve kasa yigini.
    boxes.extend(
        [
            ((-3.70, 0.35, -0.58), (-2.60, 1.00, 1.60)),   # karyola
            ((3.08, 0.35, -0.62), (3.76, 2.23, 0.72)),     # dolap
            ((-1.95, 0.35, 1.62), (-0.65, 1.13, 2.38)),    # masa
            ((-1.56, 0.35, 2.44), (-1.04, 1.46, 2.94)),    # sandalye
            ((2.18, 0.35, 2.18), (2.92, 1.28, 2.92)),      # soba
            ((-3.46, 0.35, -3.24), (-1.84, 1.80, -2.76)),  # depo rafi (arka)
            ((-3.73, 0.35, -2.52), (-3.27, 1.80, -1.28)),  # depo rafi (sol)
            ((2.55, 0.35, -3.10), (3.24, 1.55, -1.78)),    # kasa yigini
        ]
    )
    return boxes


class HousePrefab:
    """Tek ev mesh'ini cache'leyip konum/yaw ile cizen prefab."""

    def __init__(self, surface) -> None:
        self._surface = surface
        self._model: Optional[CsgModel] = None

    def load(self) -> None:
        """Ev mesh'ini bir kez uretir ve GPU modelini cache'ler."""
        if self._model is not None:
            return
        self._model = CsgModel(self._surface).build(
            _build_house_mesh(), PALETTE, albedo=HOUSE_ALBEDO
        )
        _LOG.info("HousePrefab yuklendi: %d ucgen", self._model.triangle_count)

    def unload(self) -> None:
        """Ev modelini GPU'dan temizler."""
        if self._model is not None:
            self._model.unload()
            self._model = None
        _LOG.info("HousePrefab kaldirildi")

    def draw(self, origin, yaw_deg: float, camera) -> None:
        """Evi taban kokeni etrafinda yaw kadar dondurerek cizer."""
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
        """Dunya uzayi yaklasik AABB listesi (duvarlar + ic bolme + mobilya).

        Yerel kutular yaw ile dondurulur; sekiz kosenin min/max'i alinarak
        AABB yaklasimi uretilir. Kapi ve pencere bosluklari pay birakilarak
        segmentlenir; pencere alti/ustu duvar olarak kapali kalir.
        """
        rotation = quat_from_euler(float(yaw_deg), 0.0, 0.0)
        return [
            _world_aabb(origin, rotation, low, high)
            for low, high in _collision_locals()
        ]
