"""Araba parcalari: GLB modellerinden govde, tekerlek, yakit kapagi ve
sokulebilir parcalar.

Govde (`body.glb`) + arka tampon + 4 tekerlek (`wheel.glb`) + yakit kapagi
(`fuel_cap.glb`) yalnizca gorseldir ve araba kokenine gore cizilir. Sokulup
takilabilen 13 parca ayri fizik cisimleridir; her biri bir `RigidBody`, tek
GLB modelinden olusan bir `Piece` (`PartMesh` adaptoru) ve `attach` tanimi
tasir. Parca kokeni dogrudan attach noktasidir; model yerel merkezi attach
merkeziyle cakistirilir, gerekirse `model_offset`/`model_scale`/
`model_orientation` ince ayari `_build_part_specs` icinde yapilir.

Model eslemeleri:
- bumper -> bumper_front.glb, windshield -> windshield.glb,
  rear_glass -> rear_glass.glb, hood -> hood.glb, seat/seat_passenger ->
  seat.glb, steering_wheel -> steering_wheel.glb, steering_column ->
  steering_column.glb, door_left -> door_left.glb, door_right ->
  door_right.glb, engine -> engine.glb, radiator -> radiator.glb,
  battery -> battery.glb.
- Govde -> body.glb (tek model, yaw uygulanir), arka tampon ->
  bumper_rear.glb, tekerlekler -> wheel.glb x4 (sol/sag aynali),
  yakit kapagi -> fuel_cap.glb.

Tekerlekler simdilik sokulemez (Dalga C surus animasyonu `self.wheels`
listesini kullanacak).

Simetri tasarimi:
- `mirror_x`, YZ duzlemine gore konum ve donus aynasidir; kuaterniyonun y/z
  bilesenleri ters isaretlenir (x/w ayni kalir).
- Kapilar yalnizca sol tanimla yazilir; sag taraf `_mirror_part` ile uretilir
  (ayri `door_right.glb` dosyasi). Yolcu koltugu sofor koltugunun X aynasidir
  (ayni `seat.glb` modeli).
- `yaw_deg`, tum govdeyi, tekerlek dunya konumlarini, attach noktalarini,
  mentese merkez/pivotlarini ve parca spawn konumlarini `origin` etrafinda
  dondurur. `yaw_deg=0` eski davranistir (tam geriye uyum).
"""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.materials import Material
from AnomalyEngine.physics import (
    AABB,
    RigidBody,
    add,
    clamp,
    distance,
    quat_from_axis_angle,
    quat_from_euler,
    quat_identity,
    quat_mul,
    quat_rotate,
    sub,
)
from AnomalyEngine.wrappers import ModelLoader, PrimitiveFactory

from GameCore.interact.hinge import (
    HingedPart,
    ray_hit_name,
    ray_hit_ok,
    ray_hit_point,
)
from GameCore.props import Item, Piece, PropField

_LOG = LogManager.get()

_D = {
    "origin": (0.0, 0.0, -10.0),
    "length": 4.2,
    "width": 1.9,
    "half_w": 0.95,
    "height": 1.55,
    "wheel_r": 0.36,
    "wheel_x": 1.0,
    "wheel_z": 1.3,
    "wheel_w": 0.26,
    "sill_top": 0.71,
    "door_top": 1.08,
    "win_top": 1.45,
    "roof_y": 1.55,
    "door_z0": -0.73,
    "door_z1": 0.62,
    "door_x": 0.95,
    "door_t": 0.10,
    "win_t": 0.06,
    "hood_x0": -0.75,
    "hood_x1": 0.75,
    "hood_z0": 0.72,
    "hood_z1": 1.88,
    "a_pillar_z": 0.66,
    "b_pillar_z": -0.78,
    "fuel_cap_x": 1.0,
    "fuel_cap_y": 0.90,
    "fuel_cap_z": -1.35,
    "fuel_cap_w": 0.035,
    "fuel_cap_h": 0.28,
}

_IDENTITY = (0.0, 0.0, 0.0, 1.0)
#: Tekerlek modeli +X disa bakar; sol tekerlek 180 derece Y ile aynalanir
#: (silindir kendi X ekseni etrafinda simetrik oldugundan bu gercek aynadir).
_WHEEL_MIRROR_Q = quat_from_axis_angle((0.0, 1.0, 0.0), 180.0)
#: Direksiyon janti XY duzleminde (normal +Z) modellendi; surucuye donuk
#: durmasi icin ust taraf -Z'ye (surucuye) 20 derece yatirilir.
_STEERING_WHEEL_Q = quat_from_axis_angle((1.0, 0.0, 0.0), -20.0)
#: Kolon GLB'si Z eksenine yakin yataydir (knob ucu (0, +0.34, -0.94));
#: direksiyon gobegine uzanmasi icin (0, 0.94, -0.34) yonune 50 derece cevrilir.
_STEERING_COLUMN_Q = quat_from_axis_angle((1.0, 0.0, 0.0), 50.0)

_MODEL_DIR = "assets/models/car/"
_CHASSIS_MODELS = ("body.glb", "bumper_rear.glb", "wheel.glb", "fuel_cap.glb")

_FUEL_CAP_ID = "fuel_cap"
_HINGE_HIT_MARGIN = 0.07
_HINGE_NEAR_RADIUS = 0.32
#: Gorsel on teker direksiyon acisi (derece; fizik 32 derece ile uyumlu).
WHEEL_STEER_MAX_DEG = 32.0

_HINGE_ALIASES = {
    "sol_kapi": "door_left",
    "sag_kapi": "door_right",
    "kaput": "hood",
    "door_left": "door_left",
    "door_right": "door_right",
    "hood": "hood",
    "fuel_cap": "fuel_cap",
}

_ROOT = Path(__file__).resolve().parents[1]
_BOUNDS_CACHE: dict = {}


def _car_model(filename: str) -> str:
    """Proje kokune goreli araba GLB yolu."""
    return _MODEL_DIR + filename


def _resolve_model_path(path: str) -> Path:
    candidate = Path(path)
    if candidate.is_absolute():
        return candidate
    resolved = _ROOT / candidate
    if resolved.exists():
        return resolved
    return _ROOT / "assets" / candidate


def glb_bounds(path: str):
    """GLB dosyasindan POSITION accessor min/max ile yerel AABB okur.

    raylib gerektirmez; `start_area` gibi saf veri kullanicilari icin
    modelin gercek boyutunu verir. Sonuc onbelleklenir.
    """
    cached = _BOUNDS_CACHE.get(path)
    if cached is not None:
        return cached
    resolved = _resolve_model_path(path)
    data = resolved.read_bytes()
    if len(data) < 20:
        raise ValueError("gecersiz GLB: %s" % path)
    magic, _version, _total = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67:
        raise ValueError("GLB imzasi gecersiz: %s" % path)
    chunk_len, chunk_type = struct.unpack_from("<II", data, 12)
    if chunk_type != 0x4E4F534A:
        raise ValueError("GLB JSON chunk yok: %s" % path)
    document = json.loads(data[20:20 + chunk_len].decode("utf-8"))
    accessors = document.get("accessors", [])
    low = [math.inf, math.inf, math.inf]
    high = [-math.inf, -math.inf, -math.inf]
    for mesh in document.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            index = primitive.get("attributes", {}).get("POSITION")
            if index is None:
                continue
            accessor = accessors[index]
            minimum = accessor.get("min")
            maximum = accessor.get("max")
            if not minimum or not maximum:
                continue
            for axis in range(3):
                low[axis] = min(low[axis], float(minimum[axis]))
                high[axis] = max(high[axis], float(maximum[axis]))
    if low[0] == math.inf:
        raise ValueError("GLB POSITION bbox yok: %s" % path)
    bounds = (tuple(low), tuple(high))
    _BOUNDS_CACHE[path] = bounds
    return bounds


def _scale_components(value):
    if isinstance(value, (int, float)):
        scale = float(value)
        return (scale, scale, scale)
    return (float(value[0]), float(value[1]), float(value[2]))


def part_local_bounds(spec: "_PartSpec"):
    """Parcanin attach merkezine gore yerel gorsel AABB'si.

    GLB bbox'ina `model_scale`, `model_offset` ve `model_orientation`
    uygulanir; `start_area` spot yaricap/duvar kelepcesi bunu kullanir.
    """
    low, high = glb_bounds(spec.model_path)
    scale = _scale_components(spec.model_scale)
    offset = tuple(float(value) for value in spec.model_offset)
    corners = []
    for x in (low[0], high[0]):
        for y in (low[1], high[1]):
            for z in (low[2], high[2]):
                moved = (
                    x * scale[0] + offset[0],
                    y * scale[1] + offset[1],
                    z * scale[2] + offset[2],
                )
                corners.append(quat_rotate(spec.model_orientation, moved))
    out_low = tuple(min(corner[axis] for corner in corners) for axis in range(3))
    out_high = tuple(max(corner[axis] for corner in corners) for axis in range(3))
    return out_low, out_high


class _GlassDoorHinge(HingedPart):
    """Kapi mentesesi: ray isabet kutusu cam ustune (win_top) kadar uzar.

    TLD'de cam parcasi da kapali kapi sayilir. Gorsel/pivot merkezi
    degismez; yalnizca isabet kutusu ayri merkez ve yari boyut kullanir.
    `base_rotation` araba yaw'idir; isabet kutusu govdeyle birlikte doner.
    """

    def __init__(
        self,
        *args,
        hit_center=None,
        hit_half_extents=None,
        base_rotation=None,
        **kwargs,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.hit_center = (
            tuple(float(value) for value in hit_center)
            if hit_center is not None
            else self.center
        )
        self.hit_half_extents = (
            tuple(float(value) for value in hit_half_extents)
            if hit_half_extents is not None
            else self.half_extents
        )
        self.base_rotation = (
            tuple(float(value) for value in base_rotation)
            if base_rotation is not None
            else (0.0, 0.0, 0.0, 1.0)
        )

    def contains_point(self, point, margin: float = 0.06) -> bool:
        half = self.hit_half_extents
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
        center_offset = sub(self.hit_center, pivot_world)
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


# ---------------------------------------------------------------------------
# Simetri yardimcilari
# ---------------------------------------------------------------------------


def mirror_point(point) -> tuple:
    """X=0 duzlemine gore noktayi aynalar (x ters, y/z ayni)."""
    return (-float(point[0]), float(point[1]), float(point[2]))


def mirror_x(offset, orientation=_IDENTITY) -> tuple:
    """Sol taraf konum/donusunden sag tarafin esdegerini uretir.

    Aynalama donusun eksenini de yansittigi icin kuaterniyonun y ve z
    bilesenleri ters isaretlenir (x ve w ayni kalir).
    """
    reflected_offset = mirror_point(offset)
    reflected_orientation = (
        float(orientation[0]),
        -float(orientation[1]),
        -float(orientation[2]),
        float(orientation[3]),
    )
    return reflected_offset, reflected_orientation


# ---------------------------------------------------------------------------
# Veri tanimlari (mesh yuklemeden; saf Python)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _PieceSpec:
    """Govde/tekerlek gibi sabit bir GLB gorselinin tanimi."""

    model_path: str
    offset: tuple = (0.0, 0.0, 0.0)
    orientation: tuple = _IDENTITY
    pivot: tuple = (0.0, 0.0, 0.0)
    scale: float = 1.0
    metallic: float = 0.45
    roughness: float = 0.40


@dataclass(frozen=True)
class _PartSpec:
    """Sokulebilir parca: GLB modeli, attach, spawn ve fizik yari boyutlari.

    `attach_normal` yerel uzayda disa bakan soket yonudur; `CarParts.load`
    bunu araba yaw'iyla dunya uzayina cevirip `attach["normal"]`e yazar.
    `model_offset`/`model_scale` model-yerel (donus oncesi) ince ayardir.
    """

    part_id: str
    name: str
    spawn_x: float
    spawn_z: float
    attach: tuple
    half: tuple
    mass: float
    model_path: str
    attach_orientation: tuple = _IDENTITY
    attach_normal: tuple = (0.0, 0.0, 1.0)
    model_offset: tuple = (0.0, 0.0, 0.0)
    model_scale: object = 1.0
    model_orientation: tuple = _IDENTITY
    metallic: float = 0.40
    roughness: float = 0.42
    glass_model_path: str = ""
    fragility: float = 20.0


@dataclass(frozen=True)
class Wheel:
    """Tekerlek dunya bilgisi (Dalga C surus animasyonu icin)."""

    name: str
    side: str
    front: bool
    axle: str
    local_position: tuple
    position: tuple
    radius: float
    width: float


# ---------------------------------------------------------------------------
# Govde / tekerlek GLB tanimlari
# ---------------------------------------------------------------------------

#: Sabit govde gorselleri: govde (yaw uygulanir) + arka tampon.
_CHASSIS_PIECES = (
    _PieceSpec(
        model_path=_car_model("body.glb"),
        metallic=0.45,
        roughness=0.36,
    ),
    _PieceSpec(
        model_path=_car_model("bumper_rear.glb"),
        offset=(0.0, 0.55, -2.08),
        metallic=0.40,
        roughness=0.40,
    ),
)


def _wheel_layout() -> tuple:
    """(isim, taraf, on_mu, eksen, yerel_konum) listesi."""
    rows = []
    for z, front, axle in (
        (_D["wheel_z"], True, "front"),
        (-_D["wheel_z"], False, "rear"),
    ):
        rows.append(("wheel_%s_left" % axle, "left", front, axle, (-_D["wheel_x"], _D["wheel_r"], z)))
        rows.append(("wheel_%s_right" % axle, "right", front, axle, (_D["wheel_x"], _D["wheel_r"], z)))
    return tuple(rows)


def _wheel_piece_specs() -> tuple:
    specs = []
    for _name, side, _front, _axle, local in _wheel_layout():
        orientation = _IDENTITY if side == "right" else _WHEEL_MIRROR_Q
        specs.append(
            _PieceSpec(
                model_path=_car_model("wheel.glb"),
                offset=local,
                orientation=orientation,
                metallic=0.45,
                roughness=0.45,
            )
        )
    return tuple(specs)


# ---------------------------------------------------------------------------
# Sokulebilir parca spesifikasyonlari
# ---------------------------------------------------------------------------


def _mirror_part(
    spec: _PartSpec,
    name: str,
    part_id: str,
    model_path: Optional[str] = None,
    glass_model_path: str = "",
) -> _PartSpec:
    """Sol parca tanimindan sag ikiz spec uretir (boyut ayni, x aynali)."""
    attach, attach_orientation = mirror_x(spec.attach, spec.attach_orientation)
    offset, orientation = mirror_x(spec.model_offset, spec.model_orientation)
    return _PartSpec(
        part_id=part_id,
        name=name,
        spawn_x=-spec.spawn_x,
        spawn_z=spec.spawn_z,
        attach=attach,
        half=spec.half,
        mass=spec.mass,
        model_path=model_path or spec.model_path,
        attach_orientation=attach_orientation,
        attach_normal=mirror_point(spec.attach_normal),
        model_offset=offset,
        model_scale=spec.model_scale,
        model_orientation=orientation,
        metallic=spec.metallic,
        roughness=spec.roughness,
        glass_model_path=glass_model_path,
        fragility=spec.fragility,
    )


def _build_part_specs() -> tuple:
    """Sokulebilir parcalarin saf veri tanimini dondurur (mesh yuklemez).

    13 parca; attach konum/acis/normal/half degerleri eski surumle aynidir.
    """
    D = _D
    door_len = (D["door_z1"] - D["door_z0"]) + 0.04
    door_cy = (D["sill_top"] + D["door_top"]) * 0.5
    door_cz = (D["door_z0"] + D["door_z1"]) * 0.5
    # Kapi GLB'si pencere dahil olceklenince govde alti -0.315'e iner; fizik
    # kutusu tabani da gercek model bbox'ina cekilir (spotlarda zemine gomulmez).
    half_door = (0.07, 0.32, door_len * 0.5)

    # GLB kapisi eski govdeye gore asagi ortalanmis; yeni govde acikligi
    # (marspiyel 0.58 -> tavan 1.48) doldurmak icin dikeyde 1.10 olceklenir.
    door_left = _PartSpec(
        part_id="door_left",
        name="sol_kapi",
        spawn_x=-2.4,
        spawn_z=-5.8,
        attach=(-D["door_x"], door_cy, door_cz),
        half=half_door,
        mass=5.0,
        model_path=_car_model("door_left.glb"),
        attach_normal=(-1.0, 0.0, 0.0),
        model_offset=(0.0, 0.106, 0.0),
        model_scale=(1.0, 1.10, 1.0),
        metallic=0.45,
        roughness=0.36,
        glass_model_path=_car_model("door_left_glass.glb"),
        fragility=20.0,
    )
    seat = _PartSpec(
        part_id="seat",
        name="koltuk",
        spawn_x=0.95,
        spawn_z=-4.4,
        attach=(-0.42, 0.78, -0.15),
        half=(0.28, 0.42, 0.32),
        mass=7.0,
        model_path=_car_model("seat.glb"),
        attach_normal=(0.0, 1.0, 0.0),
        model_offset=(0.0, -0.13, 0.0),
        metallic=0.08,
        roughness=0.68,
        fragility=28.0,
    )

    specs = [
        _PartSpec(
            part_id="bumper",
            name="tampon",
            spawn_x=-2.0,
            spawn_z=-3.2,
            attach=(0.0, 0.60, 2.10),
            half=(0.95, 0.23, 0.16),
            mass=8.0,
            model_path=_car_model("bumper_front.glb"),
            attach_normal=(0.0, 0.0, 1.0),
            model_offset=(0.0, -0.08, 0.0),
            metallic=0.42,
            roughness=0.40,
            fragility=14.0,
        ),
        _PartSpec(
            part_id="windshield",
            name="on_cam",
            spawn_x=0.0,
            spawn_z=-3.2,
            attach=(0.0, 1.28, 0.72),
            half=(0.84, 0.325, 0.13),
            mass=5.0,
            model_path=_car_model("windshield.glb"),
            attach_normal=(0.0, 0.0, 1.0),
            model_offset=(0.0, -0.01, 0.0),
            model_scale=(1.0, 0.85, 1.0),
            metallic=0.20,
            roughness=0.12,
            glass_model_path=_car_model("windshield_glass.glb"),
            fragility=9.0,
        ),
        _PartSpec(
            part_id="rear_glass",
            name="arka_cam",
            spawn_x=2.05,
            spawn_z=-3.2,
            attach=(0.0, 1.24, -0.86),
            half=(0.81, 0.315, 0.12),
            mass=5.0,
            model_path=_car_model("rear_glass.glb"),
            attach_normal=(0.0, 0.0, -1.0),
            model_scale=(1.0, 0.87, 1.0),
            metallic=0.20,
            roughness=0.12,
            glass_model_path=_car_model("rear_glass_glass.glb"),
            fragility=9.0,
        ),
        _PartSpec(
            part_id="hood",
            name="kaput",
            spawn_x=-1.2,
            spawn_z=-4.4,
            attach=(0.0, 1.03, 1.30),
            half=(0.77, 0.08, 0.63),
            mass=6.0,
            model_path=_car_model("hood.glb"),
            attach_normal=(0.0, 1.0, 0.0),
            model_offset=(0.0, -0.04, 0.0),
            metallic=0.45,
            roughness=0.36,
            fragility=16.0,
        ),
        seat,
        _mirror_part(seat, "yolcu_koltugu", "seat_passenger"),
        _PartSpec(
            part_id="steering_wheel",
            name="direksiyon",
            spawn_x=2.55,
            spawn_z=-4.4,
            attach=(-0.42, 1.08, 0.42),
            half=(0.20, 0.21, 0.14),
            mass=1.5,
            model_path=_car_model("steering_wheel.glb"),
            attach_normal=(0.0, 0.0, -1.0),
            # Jant egimli; model-yerel offset attach uzayinda (0,-0.027,0)
            # kaydirir: fizik kutusu tabaniyla hizalanir (spotta zemine oturur).
            model_offset=(0.0, -0.0254, -0.0092),
            model_orientation=_STEERING_WHEEL_Q,
            metallic=0.35,
            roughness=0.45,
            fragility=30.0,
        ),
        _PartSpec(
            part_id="steering_column",
            name="kolon",
            spawn_x=1.9,
            spawn_z=-4.4,
            attach=(-0.42, 0.72, 0.55),
            half=(0.09, 0.25, 0.18),
            mass=1.2,
            model_path=_car_model("steering_column.glb"),
            attach_normal=(0.0, 0.0, -1.0),
            # Attach uzayinda (0,+0.031,0): dikey model sinirlari fizik
            # kutusu tabanina oturur.
            model_offset=(0.0, 0.0199, -0.0237),
            model_orientation=_STEERING_COLUMN_Q,
            metallic=0.50,
            roughness=0.40,
            fragility=28.0,
        ),
        door_left,
        _mirror_part(
            door_left,
            "sag_kapi",
            "door_right",
            model_path=_car_model("door_right.glb"),
            glass_model_path=_car_model("door_right_glass.glb"),
        ),
        _PartSpec(
            part_id="engine",
            name="motor",
            spawn_x=-2.6,
            spawn_z=-4.9,
            attach=(0.0, 0.62, 1.30),
            half=(0.38, 0.30, 0.46),
            mass=90.0,
            model_path=_car_model("engine.glb"),
            attach_normal=(0.0, 1.0, 0.0),
            model_offset=(0.0, 0.02, 0.0),
            metallic=0.45,
            roughness=0.42,
            fragility=45.0,
        ),
        _PartSpec(
            part_id="radiator",
            name="radyator",
            spawn_x=2.35,
            spawn_z=-5.4,
            attach=(0.0, 0.65, 1.87),
            half=(0.36, 0.29, 0.07),
            mass=8.0,
            model_path=_car_model("radiator.glb"),
            attach_normal=(0.0, 0.0, 1.0),
            model_offset=(0.0, -0.03, 0.0),
            model_scale=(1.0, 0.88, 1.0),
            metallic=0.40,
            roughness=0.55,
            fragility=22.0,
        ),
        _PartSpec(
            part_id="battery",
            name="aku",
            spawn_x=-3.0,
            spawn_z=-3.6,
            attach=(0.52, 0.58, 1.02),
            half=(0.16, 0.15, 0.12),
            mass=12.0,
            model_path=_car_model("battery.glb"),
            attach_normal=(0.0, 1.0, 0.0),
            model_offset=(0.0, -0.055, 0.0),
            metallic=0.25,
            roughness=0.58,
            fragility=24.0,
        ),
    ]
    return tuple(specs)


# ---------------------------------------------------------------------------
# PartMesh: GLB ModelInstance -> Piece mesh arayuzu
# ---------------------------------------------------------------------------


class PartMesh:
    """Tek GLB `ModelInstance`'i `Piece.mesh` arayuzune uyarlar.

    `draw_rotated` / `draw_wires_rotated` / `unload` sunar. `offset`/`scale`
    model-yerel ince ayardir (modelin kendi eksenlerinde). `unload`
    idempotenttir; model + materyal tek seferlik bosaltilir.
    """

    def __init__(self, instance, material, offset=(0.0, 0.0, 0.0), scale=1.0) -> None:
        self.instance = instance
        self.material = material
        self.offset = tuple(float(value) for value in offset)
        self.scale = scale
        self._unloaded = False

    @property
    def triangle_count(self) -> int:
        return self.instance.triangle_count

    def bounds(self):
        return self.instance.bounds()

    def _transform(self, position, scale, orientation, pivot):
        base = _scale_components(scale)
        local_scale = _scale_components(self.scale)
        factor = tuple(base[axis] * local_scale[axis] for axis in range(3))
        local = tuple(
            (local_scale[axis] - 1.0) * float(pivot[axis]) + self.offset[axis]
            for axis in range(3)
        )
        delta = quat_rotate(
            orientation,
            tuple(base[axis] * local[axis] for axis in range(3)),
        )
        moved = tuple(float(position[axis]) + delta[axis] for axis in range(3))
        if factor[0] == factor[1] == factor[2]:
            return moved, factor[0]
        return moved, factor

    def draw_rotated(self, position, scale, camera, orientation, pivot, tint=None) -> None:
        moved, factor = self._transform(position, scale, orientation, pivot)
        self.instance.draw_rotated(moved, factor, camera, orientation, pivot, tint)

    def draw_wires_rotated(self, position, scale, camera, orientation, pivot, tint=None) -> None:
        moved, factor = self._transform(position, scale, orientation, pivot)
        color = tint if tint is not None else (0, 255, 0, 255)
        self.instance.draw_wires_rotated(
            moved, factor, camera, orientation, pivot, color
        )

    def unload(self) -> None:
        if self._unloaded:
            return
        self._unloaded = True
        self.instance.unload()
        if self.material is not None:
            self.material.unload()


# ---------------------------------------------------------------------------
# CarParts
# ---------------------------------------------------------------------------


class CarParts:
    def __init__(self, surface, origin=_D["origin"], yaw_deg: float = 0.0) -> None:
        self._surface = surface
        self._loader = ModelLoader(surface)
        self._origin = (float(origin[0]), float(origin[1]), float(origin[2]))
        self._yaw_deg = float(yaw_deg)
        # math3d.quat_from_euler imzasi (yaw, pitch, roll): yaw ilk arguman.
        self._rotation = quat_from_euler(self._yaw_deg, 0.0, 0.0)
        self._chassis: List[Piece] = []
        self._body_pieces: List[Piece] = []
        self._wheel_pieces: dict[str, Piece] = {}
        self._items: dict[str, Item] = {}
        self.hinges: dict[str, HingedPart] = {}
        self._hinge_bases: dict[str, tuple] = {}
        self._base_centers: dict[str, tuple] = {}
        self._hinge_local: dict[str, tuple] = {}
        self._hinge_hit_local: dict[str, tuple] = {}
        self._attach_local: dict[str, tuple] = {}
        self._attach_normal_local: dict[str, tuple] = {}
        self._wheel_spin: dict[str, float] = {}
        self._wheel_steer_deg: dict[str, float] = {}
        for spec in _build_part_specs():
            self._attach_local[spec.part_id] = (
                tuple(float(value) for value in spec.attach),
                tuple(float(value) for value in spec.attach_orientation),
            )
            self._attach_normal_local[spec.part_id] = tuple(
                float(value) for value in spec.attach_normal
            )
        for wheel_name, _side, _front, _axle, _local in _wheel_layout():
            self._wheel_spin[wheel_name] = 0.0
            self._wheel_steer_deg[wheel_name] = 0.0
        self._fuel_cap_piece = None
        self.wheels: List[Wheel] = self._build_wheel_info()
        self._steer_deg = 0.0
        self._dash_speed = 0.0
        self._dash_rpm = 0.0
        self._prop_field = None
        self._interior_shapes = []
        self._interior_pieces = []
        self._gauge_shapes = []
        self._needle_shapes = []
        self._gear_knob = None
        self._gear_lever = None
        self._dash_materials = ()
        self._fragility = {
            spec.part_id: float(spec.fragility) for spec in _build_part_specs()
        }

    # -- yaw / dunya donusumu ---------------------------------------------

    @property
    def origin(self) -> tuple:
        """Araba kokeninin guncel world konumu."""
        return self._origin

    @property
    def yaw_deg(self) -> float:
        """Arabanin guncel yaw acisi (derece)."""
        return self._yaw_deg

    @property
    def rotation(self) -> tuple:
        """Arabanin guncel yonelimi (yaw + gorsel pitch/roll kuaterniyonu)."""
        return self._rotation

    def _to_world(self, local) -> tuple:
        """Araba yerel noktasini koken + yaw ile dunya uzayina tasir."""
        return add(self._origin, quat_rotate(self._rotation, local))

    def _rotate_about_origin(self, point) -> tuple:
        """World noktasini origin etrafinda yaw kadar dondurur (spawn icin)."""
        local = sub(point, self._origin)
        return add(self._origin, quat_rotate(self._rotation, local))

    def _world_orientation(self, local_orientation=None) -> tuple:
        """Yerel yonelimi araba yaw'i ile birlestirir."""
        return quat_mul(self._rotation, local_orientation or quat_identity())

    def _spawn_position(self, spec: _PartSpec) -> tuple:
        local = (spec.spawn_x, spec.half[1] + 0.02, spec.spawn_z)
        return self._rotate_about_origin(local)

    def attach_data(self, spec: _PartSpec) -> dict:
        """Parcanin dunya attach verisi (position/orientation/normal).

        `load` ve testler ayni kaynagi kullanir; normal dunya uzayinda disa
        bakar (araba yaw'i uygulanmistir).
        """
        return {
            "position": self._to_world(spec.attach),
            "orientation": self._world_orientation(spec.attach_orientation),
            "normal": quat_rotate(self._rotation, spec.attach_normal),
        }

    def _hinge_world_rotation(self, hinge: HingedPart) -> tuple:
        """Mentese acisini araba yaw'i ile birlestirilmis dunya donusune cevirir."""
        local = quat_from_axis_angle(hinge.axis_vector(), hinge.angle * hinge.sign)
        inverse = (
            -self._rotation[0], -self._rotation[1],
            -self._rotation[2], self._rotation[3],
        )
        return quat_mul(quat_mul(self._rotation, local), inverse)

    def _build_wheel_info(self) -> List[Wheel]:
        wheels: List[Wheel] = []
        for name, side, front, axle, local in _wheel_layout():
            wheels.append(
                Wheel(
                    name=name,
                    side=side,
                    front=front,
                    axle=axle,
                    local_position=local,
                    position=self._to_world(local),
                    radius=float(_D["wheel_r"]),
                    width=float(_D["wheel_w"]),
                )
            )
        return wheels

    # -- pose / surus animasyonu ------------------------------------------

    def _capture_missing_locals(self) -> None:
        """Yerel attach'i bilinmeyen (stub) parcalari mevcut pozdan saklar."""
        inverse = (
            -self._rotation[0], -self._rotation[1],
            -self._rotation[2], self._rotation[3],
        )
        for part_id, item in self._items.items():
            if part_id in self._attach_local:
                continue
            attach = getattr(item, "attach", None)
            if not isinstance(attach, dict):
                continue
            position = attach.get("position")
            if position is None:
                continue
            orientation = attach.get("orientation", quat_identity())
            self._attach_local[part_id] = (
                quat_rotate(inverse, sub(position, self._origin)),
                quat_mul(inverse, orientation),
            )
            normal = attach.get("normal")
            if normal is not None:
                self._attach_normal_local[part_id] = tuple(
                    quat_rotate(inverse, normal)
                )

    def set_pose(
        self,
        position,
        yaw_deg: float,
        pitch_deg: float = 0.0,
        roll_deg: float = 0.0,
    ) -> None:
        """Araba koken/yon acisini ayarlar; takili parca ve tekerleri tasir.

        `pitch_deg`/`roll_deg` gorsel govde egilmesidir (viraj yatisi, gaz/
        fren dalma). Takili parcalarin attach konumu/yonu ve fizik govdeleri
        yeni poza gore guncellenir; acik mentese acilari korunur. Sokuk
        parcalarin govdelerine dokunulmaz; yalnizca soket hedefi izler.
        """
        self._capture_missing_locals()
        self._origin = (
            float(position[0]),
            float(position[1]),
            float(position[2]),
        )
        self._yaw_deg = float(yaw_deg)
        self._rotation = quat_from_euler(
            self._yaw_deg, float(pitch_deg), float(roll_deg)
        )
        self.wheels = self._build_wheel_info()
        self._update_hinge_pose()
        self._sync_items_to_pose()

    def _update_hinge_pose(self) -> None:
        for part_id, hinge in self.hinges.items():
            local_center = self._hinge_local.get(part_id)
            if local_center is None:
                continue
            center = self._to_world(local_center)
            hinge.center = center
            self._base_centers[part_id] = center
            self._hinge_bases[part_id] = (center, self._rotation)
            if hasattr(hinge, "hit_center"):
                local_hit = self._hinge_hit_local.get(part_id)
                if local_hit is not None:
                    hinge.hit_center = self._to_world(local_hit)
                if hasattr(hinge, "base_rotation"):
                    hinge.base_rotation = self._rotation

    def _sync_items_to_pose(self) -> None:
        for part_id, item in self._items.items():
            attach = getattr(item, "attach", None)
            if not isinstance(attach, dict):
                continue
            local = self._attach_local.get(part_id)
            if local is None:
                continue
            attach["position"] = self._to_world(local[0])
            attach["orientation"] = self._world_orientation(local[1])
            normal = self._attach_normal_local.get(part_id)
            if normal is not None:
                attach["normal"] = quat_rotate(self._rotation, normal)
        for part_id, item in self._items.items():
            if part_id == _FUEL_CAP_ID or not getattr(item, "attached", False):
                continue
            hinge = self.hinges.get(part_id)
            if hinge is not None and item.attach is not None:
                self._apply_hinge(part_id, hinge, item)
        for _part_id, item in self._items.items():
            if not getattr(item, "attached", False):
                continue
            attach = getattr(item, "attach", None)
            if not isinstance(attach, dict):
                continue
            position = attach.get("position")
            orientation = attach.get("orientation")
            body = getattr(item, "body", None)
            if body is None:
                continue
            if position is not None and hasattr(body, "teleport"):
                body.teleport(position)
            if orientation is not None and hasattr(body, "set_orientation"):
                body.set_orientation(orientation)
        self._apply_steering_rotation()

    def _apply_steering_rotation(self) -> None:
        """Direksiyon jantini guncel direksiyon acisina gore dondurur."""
        item = self._items.get("steering_wheel")
        local = self._attach_local.get("steering_wheel")
        if item is None or local is None or not getattr(item, "attached", False):
            return
        spin = quat_from_axis_angle((0.0, 0.0, 1.0), self._steer_deg)
        orientation = quat_mul(self._world_orientation(local[1]), spin)
        if isinstance(getattr(item, "attach", None), dict):
            item.attach["orientation"] = orientation
        body = getattr(item, "body", None)
        if body is not None and hasattr(body, "set_orientation"):
            body.set_orientation(orientation)

    def set_steering(self, steer: float) -> None:
        """Gorsel direksiyon janti acisini ayarlar (-1..+1, + sag)."""
        self._steer_deg = -clamp(float(steer), -1.0, 1.0) * 140.0
        self._apply_steering_rotation()

    def set_dashboard(self, speed_mps: float, rpm: float) -> None:
        """Gosterge paneli ibreleri icin hiz (m/s) ve devir degerleri."""
        self._dash_speed = float(speed_mps)
        self._dash_rpm = float(rpm)

    def update_wheels(self, dt: float, speed: float, steer: float) -> None:
        """Teker donusunu ve on teker direksiyon acisini ilerletir.

        Donus acisi `spin += speed / radius * dt` (radyan); on tekerler
        `steer * 32` derece Y ekseninde doner. `wheels` API'si (D1) korunur.
        """
        step = max(0.0, float(dt))
        steer_c = clamp(float(steer), -1.0, 1.0)
        radius = float(_D["wheel_r"])
        for name, _side, front, _axle, _local in _wheel_layout():
            spin = self._wheel_spin.get(name, 0.0)
            if radius > 0.0:
                spin += float(speed) / radius * step
            self._wheel_spin[name] = spin
            self._wheel_steer_deg[name] = (
                steer_c * WHEEL_STEER_MAX_DEG if front else 0.0
            )
        self.set_steering(steer_c)

    def wheel_spin(self, name: str) -> float:
        """Tekerin birikmis donus acisi (radyan)."""
        return float(self._wheel_spin.get(str(name), 0.0))

    def wheel_steer_deg(self, name: str) -> float:
        """Tekerin guncel direksiyon acisi (derece; arka tekerler 0)."""
        return float(self._wheel_steer_deg.get(str(name), 0.0))

    def _draw_wheel(self, name: str, piece: Piece, camera) -> None:
        spin = self._wheel_spin.get(name, 0.0)
        steer_deg = self._wheel_steer_deg.get(name, 0.0)
        # Spin araba yerel +X ekseni etrafinda (ileri +Z icin ust +Z'ye
        # gider); on tekerlerde Y steering once uygulanir. Sol tekerlek
        # Ry(180) aynali oldugundan spin/steer araba uzayinda pre-multiply
        # edilir; boylece iki taraf da ayni yonde doner.
        spin_q = quat_from_axis_angle((1.0, 0.0, 0.0), math.degrees(spin))
        if steer_deg != 0.0:
            steer_q = quat_from_axis_angle((0.0, 1.0, 0.0), steer_deg)
        else:
            steer_q = quat_identity()
        local_orientation = quat_mul(
            steer_q, quat_mul(spin_q, piece.orientation)
        )
        world_orientation = quat_mul(self._rotation, local_orientation)
        piece.mesh.draw_rotated(
            self._to_world(piece.offset),
            piece.scale,
            camera,
            world_orientation,
            piece.pivot,
        )

    # -- yasam dongusu -----------------------------------------------------

    def load(self, prop_field: PropField) -> None:
        self._prop_field = prop_field
        self._build_chassis()
        self._build_hinges()
        specs = _build_part_specs()
        for spec in specs:
            half = spec.half
            spawn = self._spawn_position(spec)
            shape = AABB.from_center(spawn, half)
            body = RigidBody(
                shape,
                mass=spec.mass,
                restitution=0.1,
                friction=0.7,
                name=spec.part_id,
            )
            self._attach_local[spec.part_id] = (
                tuple(float(value) for value in spec.attach),
                tuple(float(value) for value in spec.attach_orientation),
            )
            self._attach_normal_local[spec.part_id] = tuple(
                float(value) for value in spec.attach_normal
            )
            attach = self.attach_data(spec)
            item = prop_field.add_item(body, self._part_pieces(spec), attach)
            self._items[spec.part_id] = item
        _LOG.info(
            "CarParts yuklendi (%d GLB parca, %d mentese, %d tekerlek, yaw=%.1f)",
            len(specs), len(self.hinges), len(self.wheels), self._yaw_deg,
        )

    def draw(self, camera) -> None:
        if self._body_pieces or self._wheel_pieces:
            for piece in self._body_pieces:
                piece.mesh.draw_rotated(
                    self._to_world(piece.offset),
                    piece.scale,
                    camera,
                    self._world_orientation(piece.orientation),
                    piece.pivot,
                )
            for name, piece in self._wheel_pieces.items():
                self._draw_wheel(name, piece, camera)
        else:
            for piece in self._chassis:
                piece.mesh.draw_rotated(
                    self._to_world(piece.offset),
                    piece.scale,
                    camera,
                    self._world_orientation(piece.orientation),
                    piece.pivot,
                )
        self._draw_interior(camera)
        self._draw_fuel_cap(camera)

    def unload(self) -> None:
        for piece in self._chassis:
            self._unload_piece(piece)
        self._chassis.clear()
        if self._fuel_cap_piece is not None:
            self._unload_piece(self._fuel_cap_piece)
            self._fuel_cap_piece = None
        for item in self._items.values():
            for piece in item.pieces:
                self._unload_piece(piece)
        self._items.clear()
        self._body_pieces.clear()
        self._wheel_pieces.clear()
        self.hinges.clear()
        self._hinge_bases.clear()
        self._base_centers.clear()
        self._hinge_local.clear()
        self._hinge_hit_local.clear()
        for name in self._wheel_spin:
            self._wheel_spin[name] = 0.0
            self._wheel_steer_deg[name] = 0.0
        for shape in self._interior_shapes:
            shape.unload()
        self._interior_shapes.clear()
        self._interior_pieces.clear()
        self._gauge_shapes.clear()
        self._needle_shapes.clear()
        self._gear_knob = None
        self._gear_lever = None
        for material in self._dash_materials:
            material.unload()
        self._dash_materials = ()
        self._prop_field = None
        _LOG.info("CarParts kaldirildi")

    @staticmethod
    def _unload_piece(piece) -> None:
        if piece.mesh is not None:
            piece.mesh.unload()
        if piece.material is not None:
            piece.material.unload()

    # -- GLB yukleme -------------------------------------------------------

    def _load_mesh(
        self,
        path: str,
        offset=(0.0, 0.0, 0.0),
        scale=1.0,
        metallic: float = 0.40,
        roughness: float = 0.42,
    ) -> PartMesh:
        material = Material(
            base_color=None, metallic=metallic, roughness=roughness
        )
        instance = self._loader.load(path, material=material)
        return PartMesh(instance, material, offset=offset, scale=scale)

    def _piece_from_spec(self, spec: _PieceSpec) -> Piece:
        mesh = self._load_mesh(
            spec.model_path,
            scale=spec.scale,
            metallic=spec.metallic,
            roughness=spec.roughness,
        )
        return Piece(
            mesh=mesh,
            material=None,
            offset=spec.offset,
            orientation=spec.orientation,
            pivot=spec.pivot,
            scale=1.0,
        )

    def _part_pieces(self, spec: _PartSpec) -> List[Piece]:
        mesh = self._load_mesh(
            spec.model_path,
            offset=spec.model_offset,
            scale=spec.model_scale,
            metallic=spec.metallic,
            roughness=spec.roughness,
        )
        pieces = [
            Piece(
                mesh=mesh,
                material=None,
                offset=(0.0, 0.0, 0.0),
                orientation=spec.model_orientation,
                pivot=(0.0, 0.0, 0.0),
            )
        ]
        if spec.glass_model_path:
            glass_material = Material(
                base_color=(118, 178, 214, 46),
                metallic=0.60,
                roughness=0.06,
            )
            glass_instance = self._loader.load(
                spec.glass_model_path, material=glass_material
            )
            glass_mesh = PartMesh(
                glass_instance,
                glass_material,
                offset=spec.model_offset,
                scale=spec.model_scale,
            )
            pieces.append(
                Piece(
                    mesh=glass_mesh,
                    material=None,
                    offset=(0.0, 0.0, 0.0),
                    orientation=spec.model_orientation,
                    pivot=(0.0, 0.0, 0.0),
                    transparent=True,
                )
            )
        return pieces

    # -- govde -------------------------------------------------------------

    def _build_chassis(self) -> None:
        self._body_pieces = [
            self._piece_from_spec(spec) for spec in _CHASSIS_PIECES
        ]
        self._build_interior()
        self._wheel_pieces = {}
        layout = _wheel_layout()
        for index, spec in enumerate(_wheel_piece_specs()):
            piece = self._piece_from_spec(spec)
            self._wheel_pieces[layout[index][0]] = piece
        pieces = list(self._body_pieces)
        pieces.extend(self._wheel_pieces.values())
        self._fuel_cap_piece = Piece(
            mesh=self._load_mesh(
                _car_model("fuel_cap.glb"),
                offset=(-0.048, 0.0, 0.0),
                metallic=0.70,
                roughness=0.22,
            ),
            material=None,
            offset=(_D["fuel_cap_x"], _D["fuel_cap_y"], _D["fuel_cap_z"]),
            orientation=quat_identity(),
            pivot=(0.0, 0.0, 0.0),
        )
        self._chassis = pieces

    # -- ic mekan (gorsel: torpido, gosterge, konsol, ayna, siperlik) -------

    def _build_interior(self) -> None:
        """Simetrik kabin detaylari: torpido, gosterge paneli, orta konsol,
        vites/handbrake kolu, dikiz aynasi, ikiz guneslik ve tutamaklar."""
        if self._surface is None:
            return
        factory = PrimitiveFactory(self._surface)
        dark = Material(base_color=(38, 40, 45, 255), metallic=0.15, roughness=0.62)
        panel = Material(base_color=(52, 46, 42, 255), metallic=0.10, roughness=0.68)
        brown = Material(base_color=(74, 55, 40, 255), metallic=0.08, roughness=0.72)
        chrome = Material(base_color=(188, 192, 198, 255), metallic=0.85, roughness=0.22)
        face = Material(base_color=(226, 221, 205, 255), metallic=0.05, roughness=0.55)
        rubber = Material(base_color=(24, 24, 26, 255), metallic=0.05, roughness=0.80)
        red = Material(base_color=(214, 48, 38, 255), metallic=0.10, roughness=0.45)
        self._dash_materials = (dark, panel, brown, chrome, face, rubber, red)
        self._interior_shapes = []

        def add(shape) -> object:
            self._interior_shapes.append(shape)
            return shape

        def block(w, h, l, offset, material, orientation=quat_identity()):
            return (
                add(factory.block(w, h, l, material=material)),
                offset,
                orientation,
                1.0,
            )

        rx90 = quat_from_axis_angle((1.0, 0.0, 0.0), 90.0)
        rx = quat_from_axis_angle((1.0, 0.0, 0.0), -18.0)
        pieces = [
            # Torpido govdesi (tam genislik, simetrik); ust yuzey goz
            # hizasinin altinda kalir, kadranlar onun uzerinde yukselir.
            block(1.72, 0.10, 0.20, (0.0, 0.93, 0.60), panel),
            block(1.72, 0.08, 0.04, (0.0, 0.86, 0.665), dark),
            # Orta konsol + vites kolu + el freni (merkezde).
            block(0.22, 0.26, 0.78, (0.0, 0.80, 0.14), dark),
            block(0.16, 0.03, 0.46, (0.0, 0.945, 0.16), brown),
            block(0.025, 0.03, 0.22, (0.0, 0.965, 0.04), chrome),
            # Dikiz aynasi (merkez ust) + sapi.
            block(0.22, 0.055, 0.02, (0.0, 1.40, 0.60), dark),
            block(0.018, 0.07, 0.018, (0.0, 1.45, 0.635), chrome),
            # Ikiz guneslikler (sol/sag simetrik).
            block(0.30, 0.014, 0.10, (-0.36, 1.49, 0.62), brown),
            block(0.30, 0.014, 0.10, (0.36, 1.49, 0.62), brown),
            # Tavan tutamaklari (sol/sag simetrik).
            block(0.02, 0.025, 0.18, (-0.84, 1.43, -0.05), chrome),
            block(0.02, 0.025, 0.18, (0.84, 1.43, -0.05), chrome),
            # Torpido gozu (yolcu tarafi) + krom mandal.
            block(0.46, 0.16, 0.04, (0.42, 0.84, 0.655), panel),
            block(0.10, 0.022, 0.02, (0.42, 0.84, 0.632), chrome),
            # Sofor tarafi alt panel (simetrik karsilik).
            block(0.46, 0.16, 0.04, (-0.42, 0.84, 0.655), panel),
            # Gosterge yuvasi: siyah cerceve + ust siperlik.
            block(0.46, 0.30, 0.10, (-0.42, 1.10, 0.55), dark),
            block(0.48, 0.025, 0.14, (-0.42, 1.258, 0.53), dark),
            # Pedallar (sadece sofor tarafi; kucuk siyah plakalar).
            block(0.07, 0.10, 0.02, (-0.52, 0.68, 0.50), rubber, rx),
            block(0.07, 0.10, 0.02, (-0.42, 0.68, 0.50), rubber, rx),
            block(0.06, 0.10, 0.02, (-0.33, 0.68, 0.50), rubber, rx),
        ]
        self._interior_pieces = pieces
        # Yuvarlak kadranlar (silindir ekseni Z'ye cevrildi): krom cerceve +
        # acik renk kadran yuzu. Sofor koltugu hizasinda (-0.42).
        self._gauge_shapes = []
        for gauge_x in (-0.53, -0.31):
            ring = add(factory.cylinder(0.070, 0.010, material=chrome, slices=22))
            face_disc = add(factory.cylinder(0.060, 0.010, material=face, slices=22))
            self._gauge_shapes.append((ring, (gauge_x, 1.16, 0.496), rx90))
            self._gauge_shapes.append((face_disc, (gauge_x, 1.16, 0.487), rx90))
        knob = add(factory.sphere(0.030, material=dark))
        lever = add(factory.cylinder(0.012, 0.20, material=chrome, slices=12))
        self._gear_knob = (knob, (0.0, 1.13, 0.30))
        self._gear_lever = (lever, (0.0, 1.03, 0.30))
        # Ibreler: ince dikdortgenler, kadran merkezinden doner.
        self._needle_shapes = []
        for gauge_x in (-0.53, -0.31):
            needle = add(factory.block(0.010, 0.085, 0.008, material=red))
            self._needle_shapes.append((needle, (gauge_x, 1.16, 0.474)))

    def _draw_interior(self, camera) -> None:
        for shape, offset, orientation, scale in self._interior_pieces:
            shape.draw_rotated(
                self._to_world(offset),
                scale,
                camera,
                self._world_orientation(orientation),
                (0.0, 0.0, 0.0),
            )
        if not self._interior_shapes:
            return
        for shape, offset, orientation in self._gauge_shapes:
            shape.draw_rotated(
                self._to_world(offset),
                1.0,
                camera,
                self._world_orientation(orientation),
                (0.0, 0.0, 0.0),
            )
        knob, lever = self._gear_knob, self._gear_lever
        knob[0].draw(self._to_world(knob[1]), 1.0, camera)
        lever[0].draw(self._to_world(lever[1]), 1.0, camera)
        # Ibreler: hiz 0..180 km/h ve devir 0..6000 rpm, -135..+135 derece.
        speed_ratio = clamp(abs(self._dash_speed) * 3.6 / 180.0, 0.0, 1.0)
        rpm_ratio = clamp(self._dash_rpm / 6000.0, 0.0, 1.0)
        for index, (needle, offset) in enumerate(self._needle_shapes):
            ratio = speed_ratio if index == 0 else rpm_ratio
            angle = 135.0 - 270.0 * ratio
            spin = quat_from_axis_angle((0.0, 0.0, 1.0), angle)
            needle.draw_rotated(
                self._to_world(offset),
                1.0,
                camera,
                self._world_orientation(spin),
                (0.0, -0.0425, 0.0),
            )

    # -- mentese -----------------------------------------------------------

    def update_hinges(self, dt: float) -> None:
        """Mentese yaylarini ilerletir; takili parcalarin attach'ini gunceller.

        Sahne her karede bir kez cagirmalidir. Sokuk parcalarin mentesesi
        sifira doner ve gorsel uygulanmaz.
        """
        if not self.hinges:
            return
        for part_id, hinge in self.hinges.items():
            if part_id == _FUEL_CAP_ID:
                hinge.update(dt)
                continue
            item = self._items.get(part_id)
            if item is None or not item.attached:
                hinge.snap(hinge.min_angle)
                self._reset_attach(part_id, item)
                continue
            hinge.update(dt)
            self._apply_hinge(part_id, hinge, item)

    def set_hinge_angle(self, part_id: str, angle: float) -> bool:
        """Mentese hedef acisini ayarlar (yay oraya yumusakca gider)."""
        hinge = self.hinges.get(part_id)
        if hinge is None:
            return False
        hinge.set_target(clamp(float(angle), hinge.min_angle, hinge.max_angle))
        _LOG.debug("mentese hedefi: %s -> %.1f", part_id, hinge.target)
        return True

    def hinge(self, part_id: str):
        return self.hinges.get(part_id)

    def hinge_angle(self, part_id: str):
        hinge = self.hinges.get(part_id)
        return None if hinge is None else hinge.angle

    def hinge_from_hit(self, hit):
        """Ray isabetini ada ya da konum kutusuna gore bir menteseye eslestirir."""
        if not ray_hit_ok(hit):
            return None
        name = ray_hit_name(hit)
        if name:
            part_id = self._hinge_id_from_name(name)
            hinge = self.hinges.get(part_id) if part_id is not None else None
            if hinge is not None:
                if part_id != _FUEL_CAP_ID:
                    item = self._items.get(part_id)
                    if item is None or not item.attached:
                        return None
                return hinge
        point = ray_hit_point(hit)
        if point is None:
            return None
        best = None
        best_distance = float("inf")
        for part_id, hinge in self.hinges.items():
            if part_id != _FUEL_CAP_ID:
                item = self._items.get(part_id)
                if item is None or not item.attached:
                    continue
            if hinge.contains_point(point, _HINGE_HIT_MARGIN):
                current = distance(point, hinge.world_pivot())
                if current < best_distance:
                    best_distance = current
                    best = hinge
        if best is not None:
            return best
        for part_id, hinge in self.hinges.items():
            if part_id != _FUEL_CAP_ID:
                item = self._items.get(part_id)
                if item is None or not item.attached:
                    continue
            current = distance(point, hinge.center)
            if current <= _HINGE_NEAR_RADIUS and current < best_distance:
                best_distance = current
                best = hinge
        return best

    def hinge_id_from_hit(self, hit):
        hinge = self.hinge_from_hit(hit)
        return None if hinge is None else hinge.part_id

    def hinge_hit(self, hit) -> bool:
        return self.hinge_from_hit(hit) is not None

    def fuel_cap_position(self):
        """Depo kapagi parcasinin taban (kapali) world merkezi."""
        if self._fuel_cap_piece is None:
            return None
        return self._to_world(self._fuel_cap_piece.offset)

    # -- sahne entegrasyonu ------------------------------------------------

    def item(self, part_id: str) -> Optional[Item]:
        """Sokulebilir parcanin Item kaydini dondurur (yoksa None)."""
        return self._items.get(str(part_id))

    def attached_ids(self) -> List[str]:
        """Su an araca takili parcalarin kimlikleri."""
        return sorted(
            part_id for part_id, item in self._items.items() if item.attached
        )

    def install_all(self) -> int:
        """Tum sokulebilir parcalari araca takar (baslangic: hazir arac)."""
        count = 0
        for item in self._items.values():
            if item.attached or item.attach is None:
                continue
            if self._prop_field is not None:
                if not self._prop_field.attach(item.body):
                    continue
            else:
                item.attached = True
                item.body.active = False
                item.body.teleport(item.attach["position"])
                item.body.set_orientation(item.attach["orientation"])
            count += 1
        if count:
            self._sync_items_to_pose()
            _LOG.info("CarParts: %d parca takildi (%d takili)", count, len(self.attached_ids()))
        return count

    def detach_part(
        self, part_id: str, velocity=(0.0, 0.0, 0.0), spin=(0.0, 0.0, 0.0)
    ) -> bool:
        """Takili bir parcayi sokup serbest fizik govdesi olarak firlatir."""
        item = self._items.get(str(part_id))
        if item is None or not item.attached:
            return False
        body = item.body
        if item.attach is not None:
            body.teleport(item.attach["position"])
            body.set_orientation(item.attach["orientation"])
        if self._prop_field is not None and hasattr(self._prop_field, "detach"):
            self._prop_field.detach(body)
        else:
            item.attached = False
            body.active = True
        body.velocity = tuple(float(value) for value in velocity)
        body.angular_velocity = tuple(float(value) for value in spin)
        _LOG.info("parca koptu: %s", part_id)
        return True

    def detach_on_crash(
        self, impact_mps: float, forward=(0.0, 0.0, 1.0), right=(1.0, 0.0, 0.0)
    ) -> List[str]:
        """Carpisma siddetine (m/s) gore zayif takili parcalari koparir.

        Her parcanin `fragility` esigi (km/h) vardir; esik asilirsa parca
        arac hizi dogrultusunda + yukari + yana savrularak serbest kalir.
        """
        impact_kmh = abs(float(impact_mps)) * 3.6
        if impact_kmh <= 0.0:
            return []
        fx, fy, fz = (float(forward[0]), float(forward[1]), float(forward[2]))
        rx, _ry, rz = (float(right[0]), 0.0, float(right[2]))
        detached: List[str] = []
        for part_id in sorted(self._items):
            item = self._items[part_id]
            if not item.attached:
                continue
            threshold = float(self._fragility.get(part_id, 20.0))
            if impact_kmh < threshold:
                continue
            if not self.detach_part(part_id):
                continue
            seed = sum(ord(char) for char in part_id) % 17 - 8
            spread = 0.18 * seed
            speed = float(impact_mps)
            velocity = (
                fx * speed * 0.55 + rx * spread * max(1.0, speed),
                min(4.0, 0.8 + speed * 0.28),
                fz * speed * 0.55 + rz * spread * max(1.0, speed),
            )
            spin = (
                (seed % 5) * 0.6,
                (1 if seed % 2 else -1) * (1.0 + 0.15 * abs(seed)),
                ((seed + 3) % 4 - 1.5) * 0.7,
            )
            body = item.body
            body.velocity = velocity
            body.angular_velocity = spin
            detached.append(part_id)
        if detached:
            _LOG.info(
                "carpisma %.1f km/h: kopan parcalar %s",
                impact_kmh,
                ", ".join(detached),
            )
            # Sokulen direksiyon/koltuk sonrasi direksiyon gorselini sifirla.
            if "steering_wheel" in detached:
                self._steer_deg = 0.0
        return detached

    def teleport_item(self, part_id: str, position, orientation=None) -> bool:
        """Parcayi verilen world konumuna tasir; sekil sinirlari da kayar.

        Hizlar sifirlanir ki parca birakildigi yerde kalsin. `orientation`
        verilirse gorsel/fizik donusu ayarlanir (carpisma yine AABB kalir).
        """
        item = self._items.get(str(part_id))
        if item is None:
            return False
        item.body.teleport(
            (float(position[0]), float(position[1]), float(position[2]))
        )
        item.body.velocity = (0.0, 0.0, 0.0)
        item.body.angular_velocity = (0.0, 0.0, 0.0)
        if orientation is not None:
            item.body.set_orientation(orientation)
        return True

    def _build_hinges(self) -> None:
        door_len = (_D["door_z1"] - _D["door_z0"]) + 0.04
        door_h = (_D["door_top"] - _D["sill_top"]) + 0.04
        door_cy = (_D["sill_top"] + _D["door_top"]) * 0.5
        door_cz = (_D["door_z0"] + _D["door_z1"]) * 0.5
        door_half = (0.07, door_h * 0.5, door_len * 0.5)

        # Isabet kutusu cam ustune (win_top) kadar uzar; gorsel merkez ayni
        # kalir. TLD'de cam parcasi da kapali kapi sayilir.
        door_hit_h = (_D["win_top"] - _D["sill_top"]) + 0.04
        door_hit_cy = (_D["sill_top"] + _D["win_top"]) * 0.5
        door_hit_half = (0.07, door_hit_h * 0.5, door_len * 0.5)

        # Sol kapi mentesesi tek yerde tanimlanir; sag kapi aynadan uretilir
        # (merkez x ters, donus yonu/sign ters; pivot ayni).
        left_center = (-_D["door_x"], door_cy, door_cz)
        left_hit_center = (-_D["door_x"], door_hit_cy, door_cz)
        left_pivot = (0.0, 0.0, door_len * 0.5)
        left_center_world = self._to_world(left_center)
        self._register_hinge(
            _GlassDoorHinge(
                axis="y",
                pivot=left_pivot,
                min_angle=0.0,
                max_angle=80.0,
                sign=1.0,
                stiffness=68.0,
                damping=0.9,
                part_id="door_left",
                center=left_center_world,
                half_extents=door_half,
                hit_center=self._to_world(left_hit_center),
                hit_half_extents=door_hit_half,
                base_rotation=self._rotation,
            ),
            left_center_world,
            local_center=left_center,
            local_hit_center=left_hit_center,
        )
        right_center = mirror_point(left_center)
        right_center_world = self._to_world(right_center)
        self._register_hinge(
            _GlassDoorHinge(
                axis="y",
                pivot=mirror_point(left_pivot),
                min_angle=0.0,
                max_angle=80.0,
                sign=-1.0,
                stiffness=68.0,
                damping=0.9,
                part_id="door_right",
                center=right_center_world,
                half_extents=door_half,
                hit_center=self._to_world(mirror_point(left_hit_center)),
                hit_half_extents=door_hit_half,
                base_rotation=self._rotation,
            ),
            right_center_world,
            local_center=right_center,
            local_hit_center=mirror_point(left_hit_center),
        )

        # Kaput merkezli; ekseni X, yaw ile birlikte dunyada doner.
        hood_center = (0.0, 1.03, 1.30)
        hood_center_world = self._to_world(hood_center)
        self._register_hinge(
            HingedPart(
                axis="x",
                pivot=(0.0, 0.0, -0.63),
                min_angle=0.0,
                max_angle=65.0,
                sign=-1.0,
                stiffness=60.0,
                damping=0.9,
                part_id="hood",
                center=hood_center_world,
                half_extents=(0.77, 0.08, 0.63),
            ),
            hood_center_world,
            local_center=hood_center,
        )

        if self._fuel_cap_piece is not None:
            cap_center_world = self._to_world(self._fuel_cap_piece.offset)
            cap_half = (
                _D["fuel_cap_w"] * 0.5 + 0.01,
                _D["fuel_cap_h"] * 0.5 + 0.02,
                _D["fuel_cap_h"] * 0.5 + 0.02,
            )
            self._register_hinge(
                HingedPart(
                    axis="y",
                    pivot=(0.0, 0.0, _D["fuel_cap_h"] * 0.5),
                    min_angle=0.0,
                    max_angle=70.0,
                    sign=-1.0,
                    stiffness=120.0,
                    damping=1.0,
                    part_id=_FUEL_CAP_ID,
                    center=cap_center_world,
                    half_extents=cap_half,
                    draggable=False,
                ),
                cap_center_world,
                local_center=self._fuel_cap_piece.offset,
            )

    def _register_hinge(
        self,
        hinge: HingedPart,
        center,
        local_center=None,
        local_hit_center=None,
    ) -> None:
        self.hinges[hinge.part_id] = hinge
        self._base_centers[hinge.part_id] = center
        self._hinge_bases[hinge.part_id] = (center, self._rotation)
        if local_center is None:
            inverse = (
                -self._rotation[0], -self._rotation[1],
                -self._rotation[2], self._rotation[3],
            )
            local_center = quat_rotate(inverse, sub(center, self._origin))
        self._hinge_local[hinge.part_id] = tuple(
            float(value) for value in local_center
        )
        if local_hit_center is not None:
            self._hinge_hit_local[hinge.part_id] = tuple(
                float(value) for value in local_hit_center
            )

    def _apply_hinge(self, part_id: str, hinge: HingedPart, item: Item) -> None:
        base = self._hinge_bases.get(part_id)
        if base is None or item.attach is None:
            return
        local = self._attach_local.get(part_id)
        if local is not None:
            base_position = self._to_world(local[0])
            base_orientation = self._world_orientation(local[1])
        else:
            base_position, base_orientation = base
        rotation = self._hinge_world_rotation(hinge)
        pivot_world = add(
            base_position, quat_rotate(base_orientation, hinge.pivot)
        )
        moved = sub(base_position, pivot_world)
        item.attach["position"] = add(
            pivot_world, quat_rotate(rotation, moved)
        )
        item.attach["orientation"] = quat_mul(rotation, base_orientation)

    def _reset_attach(self, part_id: str, item) -> None:
        """Sokuk/elde parcada attach'i taban (kapali) transformuna dondurur."""
        if item is None or item.attach is None:
            return
        local = self._attach_local.get(part_id)
        if local is not None:
            item.attach["position"] = self._to_world(local[0])
            item.attach["orientation"] = self._world_orientation(local[1])
            normal = self._attach_normal_local.get(part_id)
            if normal is not None and isinstance(item.attach, dict):
                item.attach["normal"] = quat_rotate(self._rotation, normal)
            return
        base = self._hinge_bases.get(part_id)
        if base is None:
            return
        item.attach["position"] = base[0]
        item.attach["orientation"] = base[1]

    def _hinge_id_from_name(self, name: str):
        low = str(name).lower()
        for alias, part_id in _HINGE_ALIASES.items():
            if alias in low:
                return part_id
        return None

    def _draw_fuel_cap(self, camera) -> None:
        piece = self._fuel_cap_piece
        if piece is None:
            return
        base_position = self._to_world(piece.offset)
        base_orientation = self._world_orientation(piece.orientation)
        hinge = self.hinges.get(_FUEL_CAP_ID)
        if hinge is None:
            piece.mesh.draw_rotated(
                base_position, piece.scale, camera, base_orientation, piece.pivot
            )
            return
        world_orientation = quat_mul(
            self._hinge_world_rotation(hinge), base_orientation
        )
        pivot_world = add(
            base_position, quat_rotate(base_orientation, piece.pivot)
        )
        piece.mesh.draw_rotated(
            pivot_world, piece.scale, camera, world_orientation, hinge.pivot
        )
