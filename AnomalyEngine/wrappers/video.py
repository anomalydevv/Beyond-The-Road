"""Video arka plan sarmalayıcısı: OpenCV ile çözer, raylib dokusuna yazar."""

from __future__ import annotations

from pathlib import Path
from typing import Optional, Tuple

from ..logging_manager import LogManager
from ._raylib import require

_LOG = LogManager.get()


class VideoPlayer:
    def __init__(self, path: str, target_height: int = 720, loop: bool = True) -> None:
        self._path = str(path)
        self._target_height = int(target_height)
        self._loop = bool(loop)
        self._capture = None
        self._fps = 30.0
        self._texture = None
        self._image = None
        self._buffer = None
        self._next_time = 0.0
        self._size: Tuple[int, int] = (0, 0)

    def load(self) -> None:
        import cv2

        rl = require()
        self._capture = cv2.VideoCapture(self._path)
        if not self._capture.isOpened():
            raise RuntimeError("video acilamadi: {0}".format(self._path))
        self._fps = float(self._capture.get(cv2.CAP_PROP_FPS) or 30.0)
        if self._fps <= 0.0:
            self._fps = 30.0
        self._image = rl.Image()
        self._read_frame()
        self._next_time = rl.get_time()
        _LOG.info("VideoPlayer.load %s (%.1f fps)", self._path, self._fps)

    def update(self) -> None:
        if self._capture is None:
            return
        rl = require()
        now = rl.get_time()
        if now < self._next_time:
            return
        self._read_frame()
        self._next_time = now + 1.0 / self._fps

    def draw_cover(self, screen_width: int, screen_height: int) -> None:
        if self._texture is None:
            return
        rl = require()
        tex_w, tex_h = float(self._texture.width), float(self._texture.height)
        if tex_w <= 0 or tex_h <= 0:
            return
        scale = max(screen_width / tex_w, screen_height / tex_h)
        draw_w, draw_h = tex_w * scale, tex_h * scale
        offset_x = (screen_width - draw_w) * 0.5
        offset_y = (screen_height - draw_h) * 0.5
        rl.draw_texture_pro(
            self._texture,
            rl.Rectangle(0.0, 0.0, tex_w, tex_h),
            rl.Rectangle(offset_x, offset_y, draw_w, draw_h),
            rl.Vector2(0.0, 0.0),
            0.0,
            rl.WHITE,
        )

    def unload(self) -> None:
        rl = require()
        if self._texture is not None:
            rl.unload_texture(self._texture)
            self._texture = None
        if self._capture is not None:
            self._capture.release()
            self._capture = None
        self._image = None
        self._buffer = None
        _LOG.info("VideoPlayer.unload")

    def _read_frame(self) -> None:
        import cv2

        rl = require()
        ok, frame = self._capture.read()
        if not ok:
            if not self._loop:
                return
            self._capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self._capture.read()
            if not ok:
                return

        height, width = frame.shape[:2]
        if height > self._target_height:
            ratio = self._target_height / float(height)
            frame = cv2.resize(
                frame, (max(1, int(width * ratio)), self._target_height), interpolation=cv2.INTER_AREA
            )
        rgba = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
        h, w = rgba.shape[:2]
        self._buffer = rl.ffi.new("unsigned char[]", rgba.tobytes())

        image = self._image
        image.data = rl.ffi.cast("void *", self._buffer)
        image.width = w
        image.height = h
        image.mipmaps = 1
        image.format = rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8
        self._size = (w, h)

        if self._texture is None:
            self._texture = rl.load_texture_from_image(image)
        else:
            rl.update_texture(self._texture, self._buffer)
