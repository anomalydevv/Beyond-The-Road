"""Deterministik col yerlesimi: kaktus, kaya, cali ve kuru ot noktalari.

Chunk seed'i `mix64(dunya_seed, cx, cz)` ile uretilir; Python `hash()` yok.
Kurallar: yoldan en az 8 m, baslangic ev alanindan (0,0 merkez, 26 m yaricap)
uzak. Kaya/cali modelleri CsgBuilder ile bir kez uretilip cache'lenir;
kaktus cizimi GameCore.structures paketine (CactusField) devredilir.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import List, Optional, Sequence, Tuple

from AnomalyEngine.csg import CsgBuilder
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics.math3d import quat_from_euler
from AnomalyEngine.wrappers.csg_model import CsgModel
from AnomalyEngine.wrappers.drawing import Drawing

from .rng import mix64, unit
from .terrain import CHUNK_SIZE

_LOG = LogManager.get()

ROAD_CLEARANCE = 8.0
HOUSE_CENTER = (0.0, 0.0)
HOUSE_RADIUS = 26.0

CACTUS_COUNT = (0, 3)
ROCK_COUNT = (0, 4)
BUSH_COUNT = (0, 6)
GRASS_COUNT = (0, 8)
CACTUS_VARIANTS = 5
ROCK_VARIANTS = 3
BUSH_VARIANTS = 2
ROCK_SCALE = (0.55, 1.30)
BUSH_SCALE = (0.70, 1.40)

_SALT_CACTUS = 0xC1
_SALT_ROCK = 0x7A
_SALT_BUSH = 0xB5
_SALT_GRASS = 0x6E

ROCK_PALETTE = {"body": (118, 106, 90)}
BUSH_PALETTES = (
    {"body": (92, 102, 60)},
    {"body": (82, 94, 54)},
)


@dataclass
class ChunkSamples:
    """Bir chunk'in yerlesim listeleri (dunya uzayi)."""

    cacti: List[Tuple[float, float, float, float, float, int]] = field(default_factory=list)
    rocks: List[Tuple[float, float, float, float, float, int]] = field(default_factory=list)
    bushes: List[Tuple[float, float, float, float, float, int]] = field(default_factory=list)
    grass: List[Tuple[float, float, float, float, float]] = field(default_factory=list)


class Scatter:
    """Chunk basina deterministik bitki/kaya ornekleri ve CSG model cache'i."""

    def __init__(self, surface, road, height_fn, seed: int = 1337) -> None:
        self._surface = surface
        self._road = road
        self._height = height_fn
        self._seed = mix64(int(seed), 0x5CA77E)
        self._rock_models: List[CsgModel] = []
        self._bush_models: List[CsgModel] = []

    # -- yasam dongusu -------------------------------------------------

    def load(self) -> None:
        """Kaya/cali CSG modellerini bir kez uretir (GPU cache)."""
        if self._rock_models:
            return
        self._rock_models = [self._build_rock(variant) for variant in range(ROCK_VARIANTS)]
        self._bush_models = [self._build_bush(variant) for variant in range(BUSH_VARIANTS)]
        _LOG.info("Scatter yuklendi: %d kaya, %d cali varyanti",
                  len(self._rock_models), len(self._bush_models))

    def unload(self) -> None:
        """CSG model cache'ini bosaltir."""
        for model in self._rock_models:
            model.unload()
        for model in self._bush_models:
            model.unload()
        self._rock_models = []
        self._bush_models = []
        _LOG.info("Scatter kaldirildi")

    # -- ornek uretimi -------------------------------------------------

    def for_chunk(self, cx: int, cz: int) -> ChunkSamples:
        """Chunk icin kaktus/kaya/cali/kuru ot listelerini dondurur."""
        samples = ChunkSamples()
        cactus_total = self._count(_SALT_CACTUS, CACTUS_COUNT, cx, cz)
        for index in range(cactus_total):
            point = self._place(_SALT_CACTUS, index, cx, cz)
            if point is None:
                continue
            x, z = point
            samples.cacti.append(
                (
                    x,
                    self._height(x, z),
                    z,
                    unit(self._seed, cx, cz, _SALT_CACTUS, index, 0x21) * 360.0,
                    0.80 + unit(self._seed, cx, cz, _SALT_CACTUS, index, 0x22) * 0.45,
                    mix64(self._seed, cx, cz, _SALT_CACTUS, index, 0x23) % CACTUS_VARIANTS,
                )
            )

        rock_total = self._count(_SALT_ROCK, ROCK_COUNT, cx, cz)
        for index in range(rock_total):
            point = self._place(_SALT_ROCK, index, cx, cz)
            if point is None:
                continue
            x, z = point
            samples.rocks.append(
                (
                    x,
                    self._height(x, z),
                    z,
                    unit(self._seed, cx, cz, _SALT_ROCK, index, 0x31) * 360.0,
                    _lerp(ROCK_SCALE, unit(self._seed, cx, cz, _SALT_ROCK, index, 0x32)),
                    mix64(self._seed, cx, cz, _SALT_ROCK, index, 0x33) % ROCK_VARIANTS,
                )
            )

        bush_total = self._count(_SALT_BUSH, BUSH_COUNT, cx, cz)
        for index in range(bush_total):
            point = self._place(_SALT_BUSH, index, cx, cz)
            if point is None:
                continue
            x, z = point
            samples.bushes.append(
                (
                    x,
                    self._height(x, z),
                    z,
                    unit(self._seed, cx, cz, _SALT_BUSH, index, 0x41) * 360.0,
                    _lerp(BUSH_SCALE, unit(self._seed, cx, cz, _SALT_BUSH, index, 0x42)),
                    mix64(self._seed, cx, cz, _SALT_BUSH, index, 0x43) % BUSH_VARIANTS,
                )
            )

        grass_total = self._count(_SALT_GRASS, GRASS_COUNT, cx, cz)
        for index in range(grass_total):
            point = self._place(_SALT_GRASS, index, cx, cz)
            if point is None:
                continue
            x, z = point
            samples.grass.append(
                (
                    x,
                    self._height(x, z),
                    z,
                    unit(self._seed, cx, cz, _SALT_GRASS, index, 0x51) * 360.0,
                    0.70 + unit(self._seed, cx, cz, _SALT_GRASS, index, 0x52) * 0.60,
                )
            )
        return samples

    def _count(self, salt: int, limits: Sequence[int], cx: int, cz: int) -> int:
        low, high = int(limits[0]), int(limits[1])
        span = high - low + 1
        return low + mix64(self._seed, cx, cz, salt, 0x0C) % span

    def _place(self, salt: int, index: int, cx: int, cz: int) -> Optional[Tuple[float, float]]:
        """Kurallara uyan deterministik nokta; 6 denemede bulunamazsa None."""
        margin = 3.0
        span = CHUNK_SIZE - margin * 2.0
        origin_x = float(cx) * CHUNK_SIZE + margin
        origin_z = float(cz) * CHUNK_SIZE + margin
        for attempt in range(6):
            x = origin_x + unit(self._seed, cx, cz, salt, index, attempt, 0x01) * span
            z = origin_z + unit(self._seed, cx, cz, salt, index, attempt, 0x02) * span
            if self._road.distance_to_road(x, z) < ROAD_CLEARANCE:
                continue
            if math.hypot(x - HOUSE_CENTER[0], z - HOUSE_CENTER[1]) < HOUSE_RADIUS:
                continue
            return x, z
        return None

    # -- cizim ---------------------------------------------------------

    def draw(self, samples: ChunkSamples, camera) -> None:
        """Kaya, cali ve kuru otlari cizer (kaktus CactusField'in isi)."""
        for x, y, z, yaw, scale, variant in samples.rocks:
            model = self._rock_models[variant % len(self._rock_models)]
            model.draw(
                (x, y - 0.04, z),
                scale,
                camera,
                orientation=quat_from_euler(yaw, 0.0, 0.0),
                tint=_tint(self._seed, x, z),
            )
        for x, y, z, yaw, scale, variant in samples.bushes:
            model = self._bush_models[variant % len(self._bush_models)]
            model.draw(
                (x, y - 0.03, z),
                scale,
                camera,
                orientation=quat_from_euler(yaw, 0.0, 0.0),
                tint=_tint(self._seed, x, z),
            )
        self._draw_grass(samples.grass)

    @staticmethod
    def _draw_grass(items) -> None:
        """Tum kuru ot bicaklarini tek 3D cizgi batch'inde cizer."""
        segments = []
        for x, y, z, yaw, scale in items:
            for blade in range(3):
                angle = math.radians(yaw + blade * 47.0)
                lean = 0.10 * scale
                height = (0.24 + blade * 0.05) * scale
                segments.append(
                    (
                        (x, y, z),
                        (
                            x + math.sin(angle) * lean,
                            y + height,
                            z + math.cos(angle) * lean,
                        ),
                    )
                )
        Drawing.lines_3d(segments, 148, 130, 84)

    # -- mesh cache ----------------------------------------------------

    def _build_rock(self, variant: int) -> CsgModel:
        builder = CsgBuilder()
        if variant == 0:
            builder.add_sphere((0.0, 0.30, 0.0), 0.55, group="body", segments=7, rings=4)
            mesh = builder.build().transform(scale=(1.30, 0.65, 1.05))
        elif variant == 1:
            builder.add_box(
                (0.0, 0.28, 0.0), (0.95, 0.55, 0.75), group="body", rotation_deg=(0.0, 18.0, 4.0)
            )
            builder.add_box(
                (0.18, 0.42, 0.10), (0.62, 0.50, 0.58), group="body", rotation_deg=(6.0, -30.0, 12.0)
            )
            mesh = builder.build()
        else:
            builder.add_sphere((0.0, 0.26, 0.0), 0.52, group="body", segments=6, rings=3)
            mesh = builder.build().transform(scale=(1.55, 0.62, 0.95))
        return CsgModel(self._surface).build(mesh, ROCK_PALETTE)

    def _build_bush(self, variant: int) -> CsgModel:
        builder = CsgBuilder()
        if variant == 0:
            builder.add_sphere((-0.26, 0.30, 0.02), 0.40, group="body", segments=6, rings=3)
            builder.add_sphere((0.28, 0.26, 0.10), 0.34, group="body", segments=6, rings=3)
            builder.add_sphere((0.02, 0.48, -0.18), 0.30, group="body", segments=6, rings=3)
            mesh = builder.build()
        else:
            builder.add_cone((0.0, 0.42, 0.0), 0.46, 0.85, group="body", segments=7)
            builder.add_sphere((0.0, 0.30, 0.0), 0.40, group="body", segments=6, rings=3)
            mesh = builder.build().transform(scale=(1.15, 1.0, 1.15))
        return CsgModel(self._surface).build(mesh, BUSH_PALETTES[variant])


def _lerp(limits: Sequence[float], t: float) -> float:
    return float(limits[0]) + (float(limits[1]) - float(limits[0])) * t


def _tint(seed: int, x: float, z: float) -> Tuple[int, int, int, int]:
    value = 228 + int(unit(seed, int(x * 10.0), int(z * 10.0), 0x71) * 27)
    return (value, value, value, 255)
