"""Sessiz günlük yöneticisi: logs/<tarih>.log dosyalarını yönetir.

Tek sorumluluk: günlük dosyası açmak/çevirmek ve oturum açılış/kapanışını yazmak.
Varsayılan seviye INFO'dur; BTR_LOG_LEVEL=DEBUG ile tüm sarmalayıcı çağrıları görünür.
"""

from __future__ import annotations

import logging
import os
import platform
import time
from datetime import date
from pathlib import Path
from typing import Optional


class LogManager:
    _instance: Optional["LogManager"] = None

    def __init__(self, root: Path) -> None:
        self._root = root
        self._logger = logging.getLogger("beyondtheroad")
        self._level = self._resolve_level()
        # Debug kayitlari yalnizca DEBUG seviyesinde uretilir; INFO'da sicak
        # cizim yollarindaki debug cagrilari neredeyse sifir maliyetlidir.
        self._logger.setLevel(self._level)
        self._logger.propagate = False
        self._handler: Optional[logging.Handler] = None
        self._current_day: Optional[date] = None
        self._started_at: Optional[float] = None

    @classmethod
    def get(cls) -> "LogManager":
        if cls._instance is None:
            root = Path(__file__).resolve().parents[1]
            cls._instance = cls(root)
        return cls._instance

    def debug(self, message: str, *args) -> None:
        self._logger.debug(message, *args)

    def info(self, message: str, *args) -> None:
        self._rotate(date.today())
        self._logger.info(message, *args)

    def warning(self, message: str, *args) -> None:
        self._rotate(date.today())
        self._logger.warning(message, *args)

    def error(self, message: str, *args) -> None:
        self._rotate(date.today())
        self._logger.error(message, *args)

    def session_start(self, app_version: str = "", argv=None) -> None:
        self._started_at = time.monotonic()
        self._rotate(date.today())
        self._logger.info("=== oturum basladi ===")
        self._logger.info(
            "surum %s | python %s | %s",
            app_version or "?",
            platform.python_version(),
            platform.platform(),
        )
        if argv:
            self._logger.info("argv: %s", " ".join(argv))

    def session_end(self, exit_code: Optional[int] = None) -> None:
        self._rotate(date.today())
        elapsed = 0.0
        if self._started_at is not None:
            elapsed = time.monotonic() - self._started_at
        self._logger.info("=== oturum kapandi (cikis=%s, %.2fs) ===", exit_code, elapsed)
        self._close_handler()

    def close(self) -> None:
        self._close_handler()

    def _rotate(self, day: date) -> None:
        if day == self._current_day and self._handler is not None:
            return
        self._close_handler()
        folder = self._root / "logs"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "{0}.log".format(day.isoformat())
        handler = logging.FileHandler(str(path), encoding="utf-8")
        handler.setLevel(self._level)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-7s %(name)s | %(message)s")
        )
        self._logger.addHandler(handler)
        self._handler = handler
        self._current_day = day

    def _close_handler(self) -> None:
        if self._handler is not None:
            self._logger.removeHandler(self._handler)
            self._handler.close()
            self._handler = None
            self._current_day = None

    @staticmethod
    def _resolve_level() -> int:
        name = os.environ.get("BTR_LOG_LEVEL", "INFO").strip().upper()
        return getattr(logging, name, logging.INFO)
