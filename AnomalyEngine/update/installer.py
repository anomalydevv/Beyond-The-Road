"""Arşivi açar, korunan yolları atlar, yedek alır ve dosyaları atomik değiştirir."""

from __future__ import annotations

import os
import shutil
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List

from ..config import UpdateConfig


class InstallerError(Exception):
    """Paket uygulanırken oluşan beklenen hata."""


class PackageInstaller:
    def __init__(self, config: UpdateConfig) -> None:
        self._config = config

    def apply(self, archive_path: Path) -> List[str]:
        package_root = self._extract(archive_path)
        changed = self._collect(package_root)
        if not changed:
            shutil.rmtree(self._config.staging_dir, ignore_errors=True)
            raise InstallerError("güncellenecek dosya bulunamadı")
        self._backup(changed)
        self._replace(package_root, changed)
        shutil.rmtree(self._config.staging_dir, ignore_errors=True)
        return changed

    def _extract(self, archive_path: Path) -> Path:
        staging = self._config.staging_dir
        shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True, exist_ok=True)
        try:
            with zipfile.ZipFile(archive_path) as archive:
                for member in archive.infolist():
                    target = self._safe_join(staging, member.filename)
                    if target is None:
                        continue
                    if member.is_dir():
                        target.mkdir(parents=True, exist_ok=True)
                        continue
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(member) as source, open(target, "wb") as sink:
                        shutil.copyfileobj(source, sink)
        except zipfile.BadZipFile as exc:
            raise InstallerError("arşiv bozuk: {0}".format(exc)) from exc
        except OSError as exc:
            raise InstallerError("arşiv açılamadı: {0}".format(exc)) from exc

        entries = list(staging.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            return entries[0]
        return staging

    def _collect(self, package_root: Path) -> List[str]:
        changed: List[str] = []
        for path in package_root.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(package_root).as_posix()
            if self._is_protected(relative):
                continue
            if relative.split("/", 1)[0] not in self._config.updatable_roots:
                continue
            changed.append(relative)
        return sorted(changed)

    def _is_protected(self, relative: str) -> bool:
        head = relative.split("/", 1)[0]
        return relative in self._config.protected_paths or head in self._config.protected_paths

    def _backup(self, changed: List[str]) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup_root = self._config.backup_dir / stamp
        for relative in changed:
            source = self._config.root / relative
            if not source.is_file():
                continue
            destination = backup_root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(source, destination)
            except OSError:
                continue
        self._prune_backups()

    def _prune_backups(self) -> None:
        backup_dir = self._config.backup_dir
        if not backup_dir.is_dir():
            return
        entries = sorted((p for p in backup_dir.iterdir() if p.is_dir()), key=lambda p: p.name)
        excess = len(entries) - self._config.backup_limit
        for stale in entries[: max(excess, 0)]:
            shutil.rmtree(stale, ignore_errors=True)

    def _replace(self, package_root: Path, changed: List[str]) -> None:
        for relative in changed:
            source = package_root / relative
            destination = self._config.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            self._replace_with_retry(source, destination)

    @staticmethod
    def _replace_with_retry(source: Path, destination: Path, attempts: int = 5) -> None:
        for attempt in range(attempts):
            try:
                os.replace(str(source), str(destination))
                return
            except PermissionError:
                if attempt == attempts - 1:
                    raise InstallerError("dosya kilitli: {0}".format(destination))
                time.sleep(0.2 * (attempt + 1))

    @staticmethod
    def _safe_join(root: Path, member_name: str):
        candidate = Path(member_name)
        if candidate.is_absolute():
            return None
        parts = [part for part in candidate.parts if part not in ("", ".")]
        if any(part == ".." for part in parts):
            return None
        resolved = root.joinpath(*parts)
        try:
            resolved.resolve().relative_to(root.resolve())
        except ValueError:
            return None
        return resolved
