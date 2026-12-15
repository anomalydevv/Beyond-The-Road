"""Binary dünya kayıtları (saves/*.btrw)."""

from __future__ import annotations

import random
import re
import struct
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List

from AnomalyEngine.logging_manager import LogManager

_LOG = LogManager.get()

_MAGIC = b"BTRW"
_HEADER = struct.Struct("<4sHHQd")  # magic, version, name_len, seed, created
_VERSION = 1
_INVALID = re.compile(r"[^0-9A-Za-z _-]+")


@dataclass
class WorldInfo:
    name: str
    seed: int
    created: float
    path: Path


class WorldStore:
    def __init__(self, root: Path) -> None:
        self._root = Path(root)
        self._dir = self._root / "saves"

    def list_worlds(self) -> List[WorldInfo]:
        if not self._dir.is_dir():
            return []
        worlds = []
        for path in sorted(self._dir.glob("*.btrw")):
            info = self._read_header(path)
            if info is not None:
                worlds.append(info)
        return sorted(worlds, key=lambda item: item.created, reverse=True)

    def create(self, name: str) -> WorldInfo:
        clean = self._sanitize(name)
        if not clean:
            raise ValueError("dunya adi bos")
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._unique_path(clean)
        seed = random.randrange(1, 2**63 - 1)
        created = time.time()
        encoded = clean.encode("utf-8")
        header = _HEADER.pack(_MAGIC, _VERSION, len(encoded), seed, created)
        with open(path, "wb") as handle:
            handle.write(header)
            handle.write(encoded)
        _LOG.info("dunya olusturuldu: %s (seed=%s)", clean, seed)
        return WorldInfo(name=clean, seed=seed, created=created, path=path)

    def delete(self, name: str) -> bool:
        """Adi verilen dunya dosyasini siler.

        Dosya adi create ile ayni kurallarla uretilir (yalnizca saves/*.btrw).
        Dunya yoksa veya silinemezse False doner; basariliysa True.
        """
        clean = self._sanitize(name)
        if not clean:
            _LOG.warning("dunya silinemedi: gecersiz ad")
            return False
        path = self._dir / (clean.replace(" ", "_") + ".btrw")
        if path.parent != self._dir:
            _LOG.warning("dunya silinemedi: guvensiz yol: %s", path)
            return False
        if not path.is_file():
            _LOG.warning("dunya silinemedi, bulunamadi: %s", clean)
            return False
        try:
            path.unlink()
        except OSError as exc:
            _LOG.warning("dunya silinemedi: %s (%s)", clean, exc)
            return False
        _LOG.info("dunya silindi: %s", clean)
        return True

    def _read_header(self, path: Path):
        try:
            with open(path, "rb") as handle:
                raw = handle.read(_HEADER.size)
                if len(raw) != _HEADER.size:
                    return None
                magic, version, name_len, seed, created = _HEADER.unpack(raw)
                if magic != _MAGIC or version != _VERSION:
                    return None
                name_bytes = handle.read(name_len)
                if len(name_bytes) != name_len:
                    return None
                name = name_bytes.decode("utf-8", errors="replace")
        except OSError:
            return None
        return WorldInfo(name=name, seed=seed, created=created, path=path)

    @staticmethod
    def _sanitize(name: str) -> str:
        cleaned = _INVALID.sub("", name).strip()
        return cleaned[:32]

    def _unique_path(self, name: str) -> Path:
        base = name.replace(" ", "_")
        candidate = self._dir / (base + ".btrw")
        index = 2
        while candidate.exists():
            candidate = self._dir / ("{0}_{1}.btrw".format(base, index))
            index += 1
        return candidate
