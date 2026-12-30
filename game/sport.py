"""Sirok GT panels exported from Blender. No Blender installation is needed at play time."""

import json
from functools import lru_cache
from pathlib import Path

from .mesh import Geo


@lru_cache(maxsize=3)
def source(model="sport"):
    return json.loads((Path(__file__).resolve().parents[1] / "assets" / f"{model}.json").read_bytes())


def panel(*names, model="sport"):
    g = Geo()
    for name in names:
        points, triangles, colors = source(model)[name]
        palette = [(r << 16 | g << 8 | b, tag) for r, g, b, tag in colors]
        for a, b, c, material in triangles:
            g.face((points[a], points[b], points[c]), *palette[material])
    return g
