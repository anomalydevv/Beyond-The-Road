"""Tek yerden güncelleme yapılandırması."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Tuple


@dataclass(frozen=True)
class UpdateConfig:
    root: Path
    owner: str = "anomalydevv"
    repo: str = "Beyond-The-Road"
    branch: str = "main"
    api_base: str = "https://api.github.com"
    timeout: float = 8.0
    max_download_bytes: int = 200 * 1024 * 1024
    backup_limit: int = 2

    # zip içinde değiştirilmesine izin verilen kökler
    updatable_roots: Tuple[str, ...] = (
        "AnomalyEngine",
        "GameCore",
        "assets",
        "main.py",
        "run.bat",
        "requirements.txt",
        "README.md",
    )

    # asla dokunulmayan yollar
    protected_paths: Tuple[str, ...] = (
        "saves",
        "logs",
        "version.json",
        "config.local.json",
        ".git",
        ".backup",
        ".update_staging",
        ".update_cache",
    )

    @property
    def version_file(self) -> Path:
        return self.root / "version.json"

    @property
    def staging_dir(self) -> Path:
        return self.root / ".update_staging"

    @property
    def cache_dir(self) -> Path:
        return self.root / ".update_cache"

    @property
    def backup_dir(self) -> Path:
        return self.root / ".backup"

    @property
    def log_file(self) -> Path:
        return self.root / "logs" / "updater.log"

    @classmethod
    def default(cls, root: Path) -> "UpdateConfig":
        return cls(root=Path(root).resolve())
