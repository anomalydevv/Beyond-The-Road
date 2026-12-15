"""32x32 pixel-art col dokulari uretir (deterministik, OpenCV + numpy).

Calistirma:
    python tools/make_textures.py

Cikti: assets/textures/*.png. Dosyalar 32x32'dir; raylib'de point (nearest)
filtre ile keskin gorunur. Script tekrar calistirilabilir; klasor yoksa olusturur.
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, Tuple

import cv2
import numpy as np

SIZE = 32
ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "assets" / "textures"

# Col paleti: kum, kil, ahsap kahve, kizil kiremit, soluk metal, tas.
WOOD_DARK = (62, 42, 28)
WOOD_SHADOW = (84, 58, 38)
WOOD_BASE = (112, 78, 50)
WOOD_LIGHT = (138, 100, 64)
WOOD_HIGHLIGHT = (164, 124, 82)

FLOOR_BASE = (124, 92, 60)
FLOOR_LIGHT = (146, 110, 74)

STONE_MORTAR = (76, 70, 62)
STONE_DARK = (102, 94, 82)
STONE_BASE = (128, 118, 102)
STONE_LIGHT = (150, 140, 122)
STONE_HIGHLIGHT = (166, 156, 136)

ROOF_GAP = (56, 26, 20)
ROOF_DARK = (94, 42, 28)
ROOF_BASE = (124, 58, 40)
ROOF_LIGHT = (150, 76, 52)
ROOF_HIGHLIGHT = (176, 102, 66)

METAL_DARK = (84, 86, 82)
METAL_BASE = (114, 116, 110)
METAL_LIGHT = (140, 142, 134)
METAL_HIGHLIGHT = (160, 162, 152)
RUST = (124, 78, 48)
RUST_DARK = (94, 56, 36)

NAIL_DARK = (52, 36, 24)
NAIL_LIGHT = (186, 158, 118)

Color = Tuple[int, int, int]
Builder = Callable[[np.random.Generator], np.ndarray]


def _canvas(color: Color) -> np.ndarray:
    image = np.zeros((SIZE, SIZE, 3), dtype=np.uint8)
    image[:, :] = color
    return image


def _fill(image: np.ndarray, x0: int, y0: int, x1: int, y1: int, color: Color) -> None:
    x0 = max(0, int(x0))
    x1 = min(SIZE, int(x1))
    y0 = max(0, int(y0))
    y1 = min(SIZE, int(y1))
    if x1 <= x0 or y1 <= y0:
        return
    image[y0:y1, x0:x1] = color


def _set(image: np.ndarray, x: int, y: int, color: Color) -> None:
    if 0 <= x < SIZE and 0 <= y < SIZE:
        image[y, x] = color


def _shade(rng: np.random.Generator, color: Color, amount: int = 8) -> Color:
    delta = int(rng.integers(-amount, amount + 1))
    return (
        int(np.clip(color[0] + delta, 0, 255)),
        int(np.clip(color[1] + delta, 0, 255)),
        int(np.clip(color[2] + delta, 0, 255)),
    )


def _speckles(
    image: np.ndarray,
    rng: np.random.Generator,
    color: Color,
    count: int,
    y0: int = 0,
    y1: int = SIZE,
) -> None:
    for _ in range(count):
        x = int(rng.integers(0, SIZE))
        y = int(rng.integers(y0, y1))
        _set(image, x, y, color)


def make_wood_wall(rng: np.random.Generator) -> np.ndarray:
    """Yatay ahsap kaplama: tahta aralari, damar ve civi."""
    image = _canvas(WOOD_BASE)
    plank_height = 8
    for row in range(SIZE // plank_height):
        y0 = row * plank_height
        base = _shade(rng, WOOD_BASE, 10)
        _fill(image, 0, y0, SIZE, y0 + 1, WOOD_DARK)
        _fill(image, 0, y0 + 1, SIZE, y0 + plank_height - 1, base)
        _fill(image, 0, y0 + plank_height - 1, SIZE, y0 + plank_height, WOOD_SHADOW)
        for _ in range(3):
            gy = int(rng.integers(y0 + 2, y0 + plank_height - 1))
            gx = int(rng.integers(1, SIZE - 6))
            length = int(rng.integers(3, 8))
            _fill(image, gx, gy, gx + length, gy + 1, WOOD_SHADOW)
        nail_y = y0 + 3
        for nx in (2, SIZE - 3):
            _set(image, nx, nail_y, NAIL_DARK)
            _set(image, nx, nail_y + 1, NAIL_DARK)
            _set(image, nx + 1, nail_y, NAIL_LIGHT)
            _set(image, nx + 1, nail_y + 1, WOOD_SHADOW)
        if row % 2 == 1:
            joint_x = int(rng.integers(10, 22))
            _fill(image, joint_x, y0 + 1, joint_x + 1, y0 + plank_height - 1, WOOD_DARK)
    return image


def make_stone_base(rng: np.random.Generator) -> np.ndarray:
    """Tas temel: harcli, kirik kose bloklari."""
    image = _canvas(STONE_MORTAR)
    courses = ((0, 10), (10, 21), (21, SIZE))
    widths = (10, 12, 10)
    for course_index, (y0, y1) in enumerate(courses):
        offset = (0, 6, 3)[course_index]
        _fill(image, 0, y0, SIZE, y0 + 1, STONE_MORTAR)
        x = -offset
        width_index = 0
        while x < SIZE:
            width = widths[(width_index + course_index) % len(widths)]
            bx0 = x
            bx1 = x + width
            block = _shade(rng, STONE_BASE, 12)
            _fill(image, bx0, y0 + 1, bx1, y1, block)
            _fill(image, bx0, y0 + 1, bx1, y0 + 2, STONE_LIGHT)
            _fill(image, bx0, y1 - 1, bx1, y1, STONE_DARK)
            _fill(image, bx0, y0 + 1, bx0 + 1, y1, STONE_DARK)
            _fill(image, bx1 - 1, y0 + 1, bx1, y1, STONE_MORTAR)
            _speckles(image, rng, STONE_DARK, 2, y0 + 2, y1 - 1)
            _speckles(image, rng, STONE_HIGHLIGHT, 1, y0 + 2, y1 - 1)
            if width_index == 0 and course_index == 1:
                crack_x = int(rng.integers(bx0 + 2, max(bx0 + 3, bx1 - 2)))
                _set(image, crack_x, y0 + 3, STONE_MORTAR)
                _set(image, crack_x + 1, y0 + 4, STONE_MORTAR)
                _set(image, crack_x + 1, y0 + 5, STONE_MORTAR)
            x = bx1
            width_index += 1
    return image


def make_roof_tile(rng: np.random.Generator) -> np.ndarray:
    """Kizil col kiremidi: kademeli kavisli kiremit siralari."""
    image = _canvas(ROOF_GAP)
    tile_w = 8
    tile_h = 8
    for row in range(SIZE // tile_h):
        y0 = row * tile_h
        offset = (row % 2) * (tile_w // 2)
        _fill(image, 0, y0, SIZE, y0 + 1, ROOF_GAP)
        x = -offset
        while x < SIZE:
            bx0 = x
            bx1 = x + tile_w
            base = _shade(rng, ROOF_BASE, 8)
            _fill(image, bx0, y0 + 1, bx1, y0 + tile_h, base)
            _fill(image, bx0, y0 + 1, bx1, y0 + 2, ROOF_LIGHT)
            _fill(image, bx0, y0 + 2, bx0 + 3, y0 + 3, ROOF_HIGHLIGHT)
            _fill(image, bx0, y0 + tile_h - 1, bx1, y0 + tile_h, ROOF_DARK)
            _fill(image, bx1 - 1, y0 + 1, bx1, y0 + tile_h, ROOF_GAP)
            center = bx0 + tile_w // 2
            _set(image, center, y0 + tile_h - 1, ROOF_BASE)
            _set(image, center - 1, y0 + tile_h - 1, ROOF_BASE)
            _set(image, center + 1, y0 + tile_h - 1, ROOF_BASE)
            x = bx1
    return image


def make_metal_panel(rng: np.random.Generator) -> np.ndarray:
    """Oluklu garaj sac paneli: dikey oluklar, percin ve pas."""
    image = _canvas(METAL_BASE)
    for x in range(SIZE):
        pattern = x % 4
        if pattern == 0:
            color = METAL_HIGHLIGHT
        elif pattern == 1:
            color = METAL_LIGHT
        elif pattern == 2:
            color = METAL_BASE
        else:
            color = METAL_DARK
        for y in range(SIZE):
            _set(image, x, y, _shade(rng, color, 4))
    for y in (0, 16):
        _fill(image, 0, y, SIZE, y + 1, METAL_DARK)
        _fill(image, 0, y + 1, SIZE, y + 2, METAL_HIGHLIGHT)
    for y in (1, 17):
        for x in (2, 10, 18, 26):
            _set(image, x, y, METAL_HIGHLIGHT)
            _set(image, x + 1, y, METAL_DARK)
            _set(image, x, y + 1, METAL_DARK)
    for _ in range(14):
        x = int(rng.integers(0, SIZE))
        y = int(rng.integers(10, SIZE))
        _set(image, x, y, RUST if rng.random() < 0.6 else RUST_DARK)
    return image


def make_floor_wood(rng: np.random.Generator) -> np.ndarray:
    """Ic mekan tahta zemini: genis tahtalar, budak ve damar."""
    image = _canvas(FLOOR_BASE)
    plank_height = 8
    joints = (11, 22, 6, 27)
    for row in range(SIZE // plank_height):
        y0 = row * plank_height
        base = _shade(rng, FLOOR_BASE, 8)
        _fill(image, 0, y0, SIZE, y0 + 1, WOOD_DARK)
        _fill(image, 0, y0 + 1, SIZE, y0 + plank_height - 1, base)
        _fill(image, 0, y0 + plank_height - 1, SIZE, y0 + plank_height, WOOD_SHADOW)
        _fill(image, 0, y0 + 1, SIZE, y0 + 2, FLOOR_LIGHT)
        for _ in range(4):
            gy = int(rng.integers(y0 + 2, y0 + plank_height - 1))
            gx = int(rng.integers(0, SIZE - 5))
            length = int(rng.integers(4, 10))
            _fill(image, gx, gy, gx + length, gy + 1, WOOD_SHADOW)
        if row % 2 == 0:
            knot_x = int(rng.integers(4, SIZE - 4))
            knot_y = y0 + 4
            _set(image, knot_x, knot_y, WOOD_DARK)
            _set(image, knot_x + 1, knot_y, WOOD_SHADOW)
            _set(image, knot_x, knot_y + 1, WOOD_SHADOW)
        _fill(image, joints[row], y0 + 1, joints[row] + 1, y0 + plank_height - 1, WOOD_DARK)
    return image


def make_door_wood(rng: np.random.Generator) -> np.ndarray:
    """Kapi ahsabi: dikey tahtalar, cerceve, iki kusak ve metal tokmak."""
    image = _canvas(WOOD_BASE)
    plank_w = 7
    for col in range(4):
        x0 = 2 + col * plank_w
        base = _shade(rng, WOOD_BASE, 8)
        _fill(image, x0, 2, x0 + plank_w, SIZE - 2, base)
        for _ in range(3):
            gx = int(rng.integers(x0 + 1, x0 + plank_w - 1))
            gy = int(rng.integers(3, SIZE - 6))
            length = int(rng.integers(3, 9))
            _fill(image, gx, gy, gx + 1, gy + length, WOOD_SHADOW)
        _fill(image, x0, 2, x0 + 1, SIZE - 2, WOOD_DARK)
    for rail_y0 in (7, 21):
        _fill(image, 2, rail_y0, SIZE - 2, rail_y0 + 3, WOOD_LIGHT)
        _fill(image, 2, rail_y0, SIZE - 2, rail_y0 + 1, WOOD_HIGHLIGHT)
        _fill(image, 2, rail_y0 + 2, SIZE - 2, rail_y0 + 3, WOOD_SHADOW)
    _fill(image, 0, 0, SIZE, 2, WOOD_DARK)
    _fill(image, 0, SIZE - 2, SIZE, SIZE, WOOD_DARK)
    _fill(image, 0, 0, 2, SIZE, WOOD_DARK)
    _fill(image, SIZE - 2, 0, SIZE, SIZE, WOOD_DARK)
    _set(image, 26, 16, METAL_HIGHLIGHT)
    _set(image, 27, 16, METAL_BASE)
    _set(image, 26, 17, METAL_BASE)
    _set(image, 27, 17, METAL_DARK)
    return image


_TEXTURES: Dict[str, Tuple[Builder, int]] = {
    "wood_wall.png": (make_wood_wall, 20261214),
    "stone_base.png": (make_stone_base, 20261215),
    "roof_tile.png": (make_roof_tile, 20261216),
    "metal_panel.png": (make_metal_panel, 20261217),
    "floor_wood.png": (make_floor_wood, 20261218),
    "door_wood.png": (make_door_wood, 20261219),
}


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, (builder, seed) in _TEXTURES.items():
        rng = np.random.default_rng(seed)
        image = builder(rng)
        path = OUT_DIR / name
        written = cv2.imwrite(str(path), cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
        if not written:
            print("HATA: yazilamadi: {0}".format(path))
            return 1
        print("yazildi: {0} (32x32)".format(path))
    print("tamam: {0} doku".format(len(_TEXTURES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
