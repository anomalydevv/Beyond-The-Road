"""Sahne yÃ¶neticisi: sahneleri kaydeder, geÃ§iÅŸ yapar, gÃ¼nceller/Ã§izer."""

from __future__ import annotations

from typing import Dict, Optional

from AnomalyEngine.logging_manager import LogManager

_LOG = LogManager.get()


class SceneManager:
    def __init__(self) -> None:
        self._scenes: Dict[str, object] = {}
        self._current = None
        self._current_name: Optional[str] = None
        self._action = None
        self._loaded = set()

    def register(self, name: str, scene) -> None:
        self._scenes[name] = scene

    @property
    def current_name(self) -> Optional[str]:
        return self._current_name

    def unload_all(self) -> None:
        for name in self._loaded:
            self._scenes[name].unload()
        self._loaded.clear()

    def switch(self, name: str, **kwargs) -> None:
        scene = self._scenes.get(name)
        if scene is None:
            raise KeyError("sahne yok: {0}".format(name))
        if name not in self._loaded:
            scene.load()
            self._loaded.add(name)
        if self._current is not None and hasattr(self._current, "on_exit"):
            self._current.on_exit()
        self._current = scene
        self._current_name = name
        if hasattr(scene, "on_enter"):
            scene.on_enter(**kwargs)
        _LOG.info("Sahne: %s", name)

    def exit_current(self) -> None:
        if self._current is not None and hasattr(self._current, "on_exit"):
            self._current.on_exit()

    def update(self) -> None:
        if self._current is not None:
            self._current.update()

    def draw(self) -> None:
        if self._current is not None:
            self._current.draw()

    def poll_action(self):
        if self._current is None:
            return None
        if hasattr(self._current, "poll_action"):
            return self._current.poll_action()
        return None

