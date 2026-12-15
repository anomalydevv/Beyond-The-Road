"""Chunk yoneticisi: oyuncu etrafinda 3x3 chunk zemin/yol/yerlesim/direk.

Zemin ve yol MeshData'lari chunk basina uretilip LRU cache'lenir; GPU
modelleri (CsgModel) yalnizca aktif chunk'lar icin tutulur. Uzaklasan
chunk'in modelleri bosaltilir, mesh verisi cache'te kalir. Yeni chunk
yuklemesi kare basina en fazla 1 tanedir (kuyruk) ki oyun donmasin.
Kaktus/direk cizimi `GameCore.structures` paketine devredilir; paket
henuz yoksa yalnizca zemin/yol/tel cizilir.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from AnomalyEngine.csg import MeshData
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.wrappers.csg_model import CsgModel
from AnomalyEngine.wrappers.drawing import Drawing

from .powerlines import PowerLines, wire_visible
from .rng import unit
from .road import PALETTE as ROAD_PALETTE
from .road import Road
from .scatter import ChunkSamples, Scatter
from .terrain import CHUNK_SIZE, PALETTE as TERRAIN_PALETTE, SAND_COLOR, Terrain

_LOG = LogManager.get()

VIEW_RADIUS = 1  # 3x3 chunk
_MESH_CACHE_LIMIT = 48
#: Bu mesafeden uzak chunk'lar cizilmez (guvenlik siniri).
_CHUNK_DRAW_DISTANCE = 220.0
#: Merkezi kameranin bu kadar gerisinde kalan chunk'lar tumuyle arkadadir.
_BEHIND_MARGIN = CHUNK_SIZE * 0.72


def _camera_frame(camera):
    """Kamera sarmalayicisindan (konum, XZ ileri) cifti cikarir."""
    if camera is None:
        return None, None
    raw = getattr(camera, "raw", camera)
    position = getattr(raw, "position", None)
    target = getattr(raw, "target", None)
    if position is None:
        return None, None
    camera_pos = (float(position.x), float(position.y), float(position.z))
    if target is None:
        return camera_pos, None
    delta_x = float(target.x) - camera_pos[0]
    delta_z = float(target.z) - camera_pos[2]
    length = math.hypot(delta_x, delta_z)
    if length < 1e-6:
        return camera_pos, None
    return camera_pos, (delta_x / length, delta_z / length)


@dataclass
class _Chunk:
    """Aktif bir chunk'in GPU modelleri ve ornek listeleri."""

    cx: int
    cz: int
    terrain_model: CsgModel
    road_model: CsgModel
    samples: ChunkSamples
    poles: list
    wires: list
    tint: Tuple[int, int, int, int]


class ChunkManager:
    """Sonsuz col dunyasini oyuncu cevresinde yukleyen/bosaltan yonetici."""

    def __init__(self, surface, seed: int = 1337) -> None:
        self._surface = surface
        self._seed = int(seed)
        self._road: Optional[Road] = None
        self._terrain: Optional[Terrain] = None
        self._scatter: Optional[Scatter] = None
        self._power: Optional[PowerLines] = None
        self._cactus_field = None
        self._pole_field = None
        self._active: Dict[Tuple[int, int], _Chunk] = {}
        self._mesh_cache: Dict[Tuple[str, int, int], MeshData] = {}
        self._wanted: Set[Tuple[int, int]] = set()
        self._queue: List[Tuple[int, int]] = []

    # -- yasam dongusu -------------------------------------------------

    def load(self) -> None:
        """Yol, zemin, yerlesim, direk ve (varsa) structure alanlarini kurar."""
        self._road = Road(self._seed)
        self._terrain = Terrain(self._road, self._seed)
        self._scatter = Scatter(self._surface, self._road, self._terrain.height_at, self._seed)
        self._power = PowerLines(self._road, self._terrain.height_at, self._seed)
        self._scatter.load()
        self._cactus_field = self._make_cactus_field()
        self._pole_field = self._make_pole_field()
        _LOG.info(
            "ChunkManager yuklendi (seed=%d, kaktus=%s, direk=%s)",
            self._seed,
            self._cactus_field is not None,
            self._pole_field is not None,
        )

    def unload(self) -> None:
        """Tum aktif chunk modellerini, cache'leri ve structure alanlarini bosaltir."""
        for key in list(self._active):
            self._unload_chunk(key)
        cache_size = len(self._mesh_cache)
        self._mesh_cache.clear()
        self._queue.clear()
        self._wanted.clear()
        if self._scatter is not None:
            self._scatter.unload()
        if self._cactus_field is not None:
            self._cactus_field.unload()
        if self._pole_field is not None:
            self._pole_field.unload()
        self._scatter = None
        self._cactus_field = None
        self._pole_field = None
        _LOG.info("ChunkManager kaldirildi (%d mesh cache temizlendi)", cache_size)

    # -- sorgular ------------------------------------------------------

    @property
    def road(self) -> Road:
        self._require_loaded()
        return self._road

    @property
    def active_count(self) -> int:
        return len(self._active)

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def terrain_height(self, x: float, z: float) -> float:
        """Oyuncu yuruyusu icin zemin yuksekligi (yol koridorunda 0)."""
        self._require_loaded()
        return self._terrain.height_at(x, z)

    # -- kare dongusu --------------------------------------------------

    def update(self, player_pos, camera=None) -> None:
        """Oyuncu cevresindeki chunk kumesini esitler; en fazla 1 chunk yukler."""
        self._require_loaded()
        center_cx = int(player_pos[0] // CHUNK_SIZE)
        center_cz = int(player_pos[2] // CHUNK_SIZE)
        wanted = {
            (center_cx + dx, center_cz + dz)
            for dx in range(-VIEW_RADIUS, VIEW_RADIUS + 1)
            for dz in range(-VIEW_RADIUS, VIEW_RADIUS + 1)
        }
        if wanted != self._wanted:
            self._wanted = wanted
            for key in list(self._active):
                if key not in wanted:
                    self._unload_chunk(key)
            missing = [key for key in wanted if key not in self._active]
            missing.sort(key=lambda key: (abs(key[0] - center_cx) + abs(key[1] - center_cz), key))
            self._queue = missing

        if self._queue:
            key = self._queue.pop(0)
            if key not in self._active:
                self._active[key] = self._build_chunk(key[0], key[1])

    def draw(self, camera) -> None:
        """Aktif chunk'lari uzaklik sirali cizer; arkadaki/uzaktakileri atlar.

        Kare basina yukleme kuyrugu `update` icinde kalir; cizim yalnizca
        kameraya gore gorunur chunk'lari gezer (frustum yaklasimi).
        """
        if not self._active or camera is None:
            return
        camera_pos, forward = _camera_frame(camera)
        visible: List[Tuple[float, _Chunk]] = []
        for chunk in self._active.values():
            center_x = (chunk.cx + 0.5) * CHUNK_SIZE
            center_z = (chunk.cz + 0.5) * CHUNK_SIZE
            if camera_pos is not None:
                delta_x = center_x - camera_pos[0]
                delta_z = center_z - camera_pos[2]
                distance = math.hypot(delta_x, delta_z)
                if distance > _CHUNK_DRAW_DISTANCE:
                    continue
                if (
                    forward is not None
                    and distance > _BEHIND_MARGIN
                    and delta_x * forward[0] + delta_z * forward[1] < -_BEHIND_MARGIN
                ):
                    continue
            else:
                distance = 0.0
            visible.append((distance, chunk))
        visible.sort(key=lambda entry: entry[0])

        for _distance, chunk in visible:
            chunk.terrain_model.draw((0.0, 0.0, 0.0), 1.0, camera, tint=chunk.tint)
            chunk.road_model.draw((0.0, 0.0, 0.0), 1.0, camera)

        if self._scatter is not None:
            for _distance, chunk in visible:
                self._scatter.draw(chunk.samples, camera)

        if self._cactus_field is not None:
            cacti = [item for _distance, chunk in visible for item in chunk.samples.cacti]
            if cacti:
                self._cactus_field.draw(cacti, camera)

        if self._pole_field is not None:
            poles = [pole for _distance, chunk in visible for pole in chunk.poles]
            if poles:
                self._pole_field.draw(poles, camera)

        wires = [
            segment
            for _distance, chunk in visible
            for segment in chunk.wires
            if wire_visible(segment, camera_pos)
        ]
        Drawing.lines_3d(wires, 54, 52, 48)

    # -- chunk uretimi -------------------------------------------------

    def _build_chunk(self, cx: int, cz: int) -> _Chunk:
        started = time.perf_counter()
        terrain_mesh = self._cached_mesh("terrain", cx, cz, self._terrain.mesh_for_chunk)
        road_mesh = self._cached_mesh("road", cx, cz, self._road.strip_mesh)
        chunk = _Chunk(
            cx=cx,
            cz=cz,
            terrain_model=CsgModel(self._surface).build(terrain_mesh, TERRAIN_PALETTE),
            road_model=CsgModel(self._surface).build(road_mesh, ROAD_PALETTE),
            samples=self._scatter.for_chunk(cx, cz),
            poles=self._power.poles_in_chunk(cx, cz),
            wires=self._power.wire_segments_in_chunk(cx, cz),
            tint=self._chunk_tint(cx, cz),
        )
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        _LOG.debug("chunk (%d,%d) hazir: %.1f ms, %d direk", cx, cz, elapsed_ms, len(chunk.poles))
        return chunk

    def _unload_chunk(self, key: Tuple[int, int]) -> None:
        chunk = self._active.pop(key, None)
        if chunk is None:
            return
        chunk.terrain_model.unload()
        chunk.road_model.unload()

    def _cached_mesh(self, kind: str, cx: int, cz: int, builder) -> MeshData:
        key = (kind, cx, cz)
        mesh = self._mesh_cache.pop(key, None)
        if mesh is None:
            mesh = builder(cx, cz)
        self._mesh_cache[key] = mesh
        while len(self._mesh_cache) > _MESH_CACHE_LIMIT:
            self._mesh_cache.pop(next(iter(self._mesh_cache)))
        return mesh

    def _chunk_tint(self, cx: int, cz: int) -> Tuple[int, int, int, int]:
        """Kum renginde chunk basina hafif (+/-4) sicak varyasyon."""
        shifts = [int(unit(self._seed, cx, cz, 0x91 + axis) * 9.0) - 4 for axis in range(3)]
        tint = []
        for base, shift in zip(SAND_COLOR, shifts):
            desired = base + shift
            tint.append(max(0, min(255, int(round(desired * 255.0 / base)))))
        return (tint[0], tint[1], tint[2], 255)

    # -- structures sozlesmesi (gec yuklenir) --------------------------

    def _make_cactus_field(self):
        try:
            from GameCore.structures.cactus import CactusField
        except ImportError:
            _LOG.info("CactusField yok; kaktusler atlandi")
            return None
        field = CactusField(self._surface)
        field.load()
        return field

    def _make_pole_field(self):
        try:
            from GameCore.structures.power_pole import PowerPoleField
        except ImportError:
            _LOG.info("PowerPoleField yok; direkler atlandi")
            return None
        field = PowerPoleField(self._surface)
        field.load()
        return field

    def _require_loaded(self) -> None:
        if self._terrain is None:
            raise RuntimeError("ChunkManager yuklenmedi; once load() cagirin")
