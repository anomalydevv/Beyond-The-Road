"""Ä°skelet animasyon sarmalayÄ±cÄ±sÄ± (raylib model animasyonlarÄ±)."""

from __future__ import annotations

from typing import Dict, List, Optional

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class AnimationClip:
    def __init__(self, raw, name: str, keyframes: int, fps: float = 30.0) -> None:
        self.raw = raw
        self.name = name
        self.keyframes = max(1, int(keyframes))
        self.fps = float(fps)

    @property
    def duration(self) -> float:
        return self.keyframes / self.fps

    def __repr__(self) -> str:
        return "AnimationClip({0!r}, {1}f)".format(self.name, self.keyframes)


class AnimatedModel:
    def __init__(self, path: str, surface, material, fps: float = 30.0) -> None:
        self._path = str(path)
        self._surface = surface
        self._material = material
        self._fps = float(fps)
        self._model = None
        self._animations = None
        self._count = 0
        self._clips: Dict[str, AnimationClip] = {}
        self._ordered: List[AnimationClip] = []
        self._current: Optional[AnimationClip] = None
        self._frame = 0.0
        self._loop = True
        self._speed = 1.0
        self._applied = -1.0
        self.min_y = 0.0
        self.max_y = 0.0

    def load(self) -> None:
        rl = require()
        self._model = rl.load_model(self._path)
        if not rl.is_model_valid(self._model):
            raise RuntimeError("model yuklenemedi: {0}".format(self._path))

        count_ptr = rl.ffi.new("int *", 0)
        self._animations = rl.load_model_animations(self._path, count_ptr)
        self._count = int(count_ptr[0])
        for index in range(self._count):
            raw = self._animations[index]
            name = rl.ffi.string(raw.name).decode("utf-8", errors="replace")
            clip = AnimationClip(raw, name, raw.keyframeCount, self._fps)
            self._clips[name.lower()] = clip
            self._ordered.append(clip)

        self._surface.apply_material_to(self._model, self._material)

        if self._ordered:
            rl.update_model_animation(self._model, self._ordered[0].raw, 0.0)
        bounds = rl.get_model_bounding_box(self._model)
        raw_min, raw_max = float(bounds.min.y), float(bounds.max.y)
        measured = self._measure_height()
        if measured is not None:
            raw_min, raw_max = measured
        self.min_y = raw_min
        self.max_y = raw_max
        _LOG.info("AnimatedModel.load %s (%d klip, boy %.2f)", self._path, self._count, self.max_y - self.min_y)

    @property
    def animation_names(self) -> List[str]:
        return [clip.name for clip in self._ordered]

    @property
    def model(self):
        return self._model

    def has_clip(self, name: str) -> bool:
        return name.lower() in self._clips

    def play(self, name: str, loop: bool = True, speed: float = 1.0, restart: bool = False) -> bool:
        clip = self._clips.get(name.lower())
        if clip is None:
            _LOG.warning("animasyon bulunamadi: %s", name)
            return False
        if clip is self._current and not restart:
            self._loop = loop
            self._speed = speed
            return True
        self._current = clip
        self._frame = 0.0
        self._loop = loop
        self._speed = speed
        self._applied = -1.0
        _LOG.debug("animasyon: %s (loop=%s)", clip.name, loop)
        return True

    def update(self, dt: float) -> None:
        if self._current is None or self._model is None:
            return
        self._frame += max(0.0, dt) * self._fps * self._speed
        last = float(self._current.keyframes - 1)
        if self._loop:
            self._frame = self._frame % max(1.0, last + 1.0)
        else:
            self._frame = min(self._frame, last)
        if abs(self._frame - self._applied) >= 0.001:
            require().update_model_animation(self._model, self._current.raw, float(self._frame))
            self._applied = self._frame

    def draw(self, position, scale: float, camera=None, axis=(0.0, 1.0, 0.0), angle=0.0, tint=None) -> None:
        rl = require()
        if camera is not None:
            self._surface.update(camera)
        self._surface.update_material(self._material)
        color = tint or rl.WHITE
        rl.draw_model_ex(
            self._model,
            rl.Vector3(float(position[0]), float(position[1]), float(position[2])),
            rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
            float(angle),
            rl.Vector3(float(scale), float(scale), float(scale)),
            color,
        )

    def unload(self) -> None:
        rl = require()
        if self._animations is not None:
            rl.unload_model_animations(self._animations, self._count)
            self._animations = None
            self._count = 0
        if self._model is not None:
            rl.unload_model(self._model)
            self._model = None
        _LOG.info("AnimatedModel.unload %s", self._path)

    def _measure_height(self):
        if self._model is None:
            return None
        minimum = 1e9
        maximum = -1e9
        found = False
        for index in range(self._model.meshCount):
            mesh = self._model.meshes[index]
            count = int(mesh.vertexCount)
            data = mesh.animVertices
            if data is None or "NULL" in str(data):
                data = mesh.vertices
            for vertex in range(count):
                value = float(data[vertex * 3 + 1])
                if value < minimum:
                    minimum = value
                if value > maximum:
                    maximum = value
                found = True
        return (minimum, maximum) if found else None

