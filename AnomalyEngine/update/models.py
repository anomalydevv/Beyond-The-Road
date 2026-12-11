"""Güncelleme sonuç tipleri."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional


class UpdateStatus(Enum):
    UP_TO_DATE = "up_to_date"
    UPDATED = "updated"
    SKIPPED = "skipped"
    FAILED = "failed"


class UpdateError(Exception):
    """Ağ/API/indirme kaynaklı beklenen hata."""


@dataclass
class UpdateResult:
    status: UpdateStatus
    local_commit: Optional[str]
    remote_commit: Optional[str]
    message: str
    restart_required: bool = False
