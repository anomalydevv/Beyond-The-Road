"""Ayarlar: settings.json okuma (auto_update vb.)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Settings:
    auto_update: bool = False
    window_width: int = 1280
    window_height: int = 720
    fullscreen: bool = False
    video_background: bool = True

    @classmethod
    def load(cls, root: Path) -> "Settings":
        path = Path(root) / "settings.json"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        if not isinstance(data, dict):
            return cls()
        return cls(
            auto_update=bool(data.get("auto_update", False)),
            window_width=cls._positive_int(data.get("window_width"), 1280),
            window_height=cls._positive_int(data.get("window_height"), 720),
            fullscreen=bool(data.get("fullscreen", False)),
            video_background=bool(data.get("video_background", True)),
        )

    def save(self, root: Path) -> None:
        path = Path(root) / "settings.json"
        payload = {
            "auto_update": bool(self.auto_update),
            "window_width": int(self.window_width),
            "window_height": int(self.window_height),
            "fullscreen": bool(self.fullscreen),
            "video_background": bool(self.video_background),
        }
        try:
            path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        except OSError:
            pass

    @staticmethod
    def _positive_int(value, fallback: int) -> int:
        try:
            number = int(value)
        except (TypeError, ValueError):
            return fallback
        return number if number > 0 else fallback
