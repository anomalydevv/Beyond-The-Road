"""Yerel sürüm izini (version.json) okur/yazar."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


class VersionStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> Optional[str]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if isinstance(data, dict):
            commit = data.get("commit")
            if isinstance(commit, str) and commit.strip():
                return commit.strip()
        return None

    def write(self, commit: str) -> None:
        payload = {
            "commit": commit,
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
