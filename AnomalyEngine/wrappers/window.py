"""Pencere sarmalayıcısı."""

from __future__ import annotations

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class Window:
    def __init__(self, width: int, height: int, title: str) -> None:
        self.width = int(width)
        self.height = int(height)
        self.title = str(title)
        self._opened = False
        _LOG.debug("Window.__init__(%dx%d, %r)", self.width, self.height, self.title)

    def open(self) -> None:
        rl = require()
        _LOG.info("Window.open %dx%d %r", self.width, self.height, self.title)
        rl.set_trace_log_level(rl.LOG_WARNING)
        rl.init_window(self.width, self.height, self.title)
        self._opened = True

    def set_target_fps(self, fps: int) -> None:
        _LOG.debug("Window.set_target_fps(%d)", fps)
        require().set_target_fps(int(fps))

    def is_open(self) -> bool:
        if not self._opened:
            return False
        return not require().window_should_close()

    def close(self) -> None:
        if not self._opened:
            return
        _LOG.info("Window.close")
        require().close_window()
        self._opened = False

    @staticmethod
    def frame_time() -> float:
        return float(require().get_frame_time())

    @staticmethod
    def time() -> float:
        return float(require().get_time())

    @staticmethod
    def fps() -> int:
        return int(require().get_fps())

    @staticmethod
    def screen_size():
        rl = require()
        return int(rl.get_screen_width()), int(rl.get_screen_height())
