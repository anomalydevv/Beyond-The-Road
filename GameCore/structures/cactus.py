"""CSG kaktus prefabi: 5 varyant x 3 boy, tek seferlik mesh cache.

Sozlesme:
    field = CactusField(surface)
    field.load()
    field.draw([(x, y, z, yaw_deg, scale, variant), ...], camera)
    field.unload()

Varyantlar sirasiyla 0, 1, 1, 2, 3 dirsekli kola sahiptir; her kol yatay
silindir + dikey silindirden olusur. Govde hafif konik, ustu kureyle
yuvarlatilmis, taban kahverengi kisa silindirdir. Uc boy onceden
olceklenmis mesh olarak cache'lenir; draw yalnizca ornek cizer.
"""

from __future__ import annotations

import math
from typing import List, Tuple

from AnomalyEngine.csg import CsgBuilder, MeshData
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics.math3d import quat_from_euler
from AnomalyEngine.wrappers.csg_model import CsgModel

from ._shapes import tapered_cylinder

_LOG = LogManager.get()

PALETTE = {
    "body": (52, 92, 58),
    "top": (86, 128, 74),
    "base": (92, 74, 50),
}

VARIANT_COUNT = 5
SIZE_SCALES = (0.78, 1.0, 1.28)
SIZE_THRESHOLDS = (0.95, 1.12)

_BASE_HEIGHT = 0.16
_BODY_BOTTOM = 0.14
_BODY_HEIGHT = 2.28
_BODY_RADIUS_BOTTOM = 0.30
_BODY_RADIUS_TOP = 0.22
_BODY_TOP = _BODY_BOTTOM + _BODY_HEIGHT
_ARM_RADIUS = 0.125
_ARM_LENGTH = 0.46
_ARM_RISE = 0.78
_ARM_START_RADIUS = 0.18
_ARM_SEGMENTS = 5
_BODY_SEGMENTS = 8

#: Bu mesafeden uzaktaki kaktusler tek govdeli dusuk-poly LOD ile cizilir.
LOD_DISTANCE = 60.0
_LOD_BODY_SEGMENTS = 6

# Varyant basina (yon acisi radyan, govdeye baglanma yuksekligi) ciftleri.
# Yon 0 = +Z, pi/2 = +X.
_ARM_LAYOUTS: Tuple[Tuple[Tuple[float, float], ...], ...] = (
    (),
    ((0.0, 1.20),),
    ((math.pi, 1.45),),
    ((0.0, 1.05), (math.pi, 1.55)),
    ((0.0, 0.95), (math.pi, 1.30), (math.pi * 0.5, 1.65)),
)


def _add_arm(builder: CsgBuilder, angle: float, height: float) -> None:
    """Govdeden yana cikan yatay kol + dirsek + yukari uzanan dikey kol."""
    sin_a = math.sin(angle)
    cos_a = math.cos(angle)
    mid_distance = _ARM_START_RADIUS + _ARM_LENGTH * 0.5
    end_distance = _ARM_START_RADIUS + _ARM_LENGTH
    builder.add_brush(
        tapered_cylinder(
            (sin_a * mid_distance, height, cos_a * mid_distance),
            _ARM_RADIUS,
            _ARM_RADIUS * 0.92,
            _ARM_LENGTH,
            _ARM_SEGMENTS,
            "body",
            rotation_deg=(90.0, math.degrees(angle), 0.0),
        )
    )
    elbow_x = sin_a * end_distance
    elbow_z = cos_a * end_distance
    builder.add_brush(
        tapered_cylinder(
            (elbow_x, height + _ARM_RISE * 0.5, elbow_z),
            _ARM_RADIUS * 0.92,
            _ARM_RADIUS * 0.72,
            _ARM_RISE,
            _ARM_SEGMENTS,
            "body",
        )
    )
    builder.add_sphere(
        (elbow_x, height + _ARM_RISE, elbow_z),
        _ARM_RADIUS * 0.72,
        group="top",
        segments=_ARM_SEGMENTS,
        rings=2,
    )


def _build_variant_mesh(variant: int) -> MeshData:
    """Bir kaktus varyantinin nominal boy CSG mesh'ini uretir."""
    layout = _ARM_LAYOUTS[int(variant) % VARIANT_COUNT]
    builder = CsgBuilder()
    builder.add_cylinder(
        (0.0, _BASE_HEIGHT * 0.5, 0.0),
        0.34,
        _BASE_HEIGHT,
        group="base",
        segments=_BODY_SEGMENTS,
    )
    builder.add_brush(
        tapered_cylinder(
            (0.0, _BODY_BOTTOM + _BODY_HEIGHT * 0.5, 0.0),
            _BODY_RADIUS_BOTTOM,
            _BODY_RADIUS_TOP,
            _BODY_HEIGHT,
            _BODY_SEGMENTS,
            "body",
        )
    )
    builder.add_sphere(
        (0.0, _BODY_TOP - 0.03, 0.0),
        _BODY_RADIUS_TOP,
        group="top",
        segments=_BODY_SEGMENTS,
        rings=3,
    )
    for angle, height in layout:
        _add_arm(builder, angle, height)
    return builder.build()


def _size_index(scale: float) -> int:
    """Ornek olcegini 3 onceden olceklenmis boy sinifindan birine esler."""
    if scale < SIZE_THRESHOLDS[0]:
        return 0
    if scale < SIZE_THRESHOLDS[1]:
        return 1
    return 2


def _build_lod_mesh() -> MeshData:
    """Uzak LOD: yalnizca tek govde (kollar yok), dusuk segment sayisi."""
    builder = CsgBuilder()
    builder.add_cylinder(
        (0.0, _BASE_HEIGHT * 0.5, 0.0),
        0.34,
        _BASE_HEIGHT,
        group="base",
        segments=_LOD_BODY_SEGMENTS,
    )
    builder.add_brush(
        tapered_cylinder(
            (0.0, _BODY_BOTTOM + _BODY_HEIGHT * 0.5, 0.0),
            _BODY_RADIUS_BOTTOM,
            _BODY_RADIUS_TOP,
            _BODY_HEIGHT,
            _LOD_BODY_SEGMENTS,
            "body",
        )
    )
    builder.add_sphere(
        (0.0, _BODY_TOP - 0.03, 0.0),
        _BODY_RADIUS_TOP,
        group="top",
        segments=_LOD_BODY_SEGMENTS,
        rings=2,
    )
    return builder.build()


def _camera_position(camera):
    """Sarmalayici/kamera nesnesinden world konumunu cikarir."""
    if camera is None:
        return None
    raw = getattr(camera, "raw", camera)
    position = getattr(raw, "position", None)
    if position is None:
        return None
    return (float(position.x), float(position.y), float(position.z))


class CactusField:
    """Kaktus orneklerini tek seferlik uretilmis CSG mesh'lerinden cizer."""

    def __init__(self, surface) -> None:
        self._surface = surface
        self._models: List[List[CsgModel]] = []
        self._lod_models: List[CsgModel] = []

    def load(self) -> None:
        """5 varyant x 3 boy mesh'i bir kez uretir ve GPU cache'ine alir."""
        if self._models:
            return
        models: List[List[CsgModel]] = []
        total = 0
        for variant in range(VARIANT_COUNT):
            base_mesh = _build_variant_mesh(variant)
            variant_models: List[CsgModel] = []
            for size in SIZE_SCALES:
                mesh = base_mesh.transform(scale=size)
                model = CsgModel(self._surface).build(mesh, PALETTE)
                variant_models.append(model)
                total += model.triangle_count
            models.append(variant_models)
        self._models = models
        lod_mesh = _build_lod_mesh()
        self._lod_models = [
            CsgModel(self._surface).build(lod_mesh.transform(scale=size), PALETTE)
            for size in SIZE_SCALES
        ]
        _LOG.info(
            "CactusField yuklendi: %d varyant x %d boy + %d LOD, %d ucgen",
            VARIANT_COUNT,
            len(SIZE_SCALES),
            len(self._lod_models),
            total,
        )

    def unload(self) -> None:
        """Cache'lenen tum kaktus modellerini bosaltir."""
        for variant_models in self._models:
            for model in variant_models:
                model.unload()
        for model in self._lod_models:
            model.unload()
        self._models = []
        self._lod_models = []
        _LOG.info("CactusField kaldirildi")

    def draw(self, items, camera) -> None:
        """[(x, y, z, yaw_deg, scale, variant)] listesini ornek olarak cizer."""
        if not self._models or camera is None:
            return
        camera_pos = _camera_position(camera)
        for item in items:
            x, y, z, yaw, scale, variant = item
            size = _size_index(float(scale))
            distant = False
            if camera_pos is not None:
                dx = float(x) - camera_pos[0]
                dz = float(z) - camera_pos[2]
                distant = dx * dx + dz * dz > LOD_DISTANCE * LOD_DISTANCE
            if distant and self._lod_models:
                model = self._lod_models[size]
            else:
                variant_models = self._models[int(variant) % VARIANT_COUNT]
                model = variant_models[size]
            orientation = quat_from_euler(float(yaw), 0.0, 0.0)
            model.draw(
                (float(x), float(y), float(z)),
                1.0,
                camera,
                orientation=orientation,
            )
        _LOG.debug("CactusField.draw %d ornek", len(items))
