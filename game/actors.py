"""Rigid Blender segments with procedural poses cached by the scene."""

import json
from math import cos, pi, sin
from pathlib import Path

from .mesh import Geo

SEGMENTS = json.loads((Path(__file__).resolve().parents[1] / "assets" / "mannequin.json").read_text("utf8"))


def person(seated, phase=0, carry=False, duck=False, first=False):
    g = Geo()

    def place(name, x, y, z, a=0):
        points, faces = SEGMENTS[name]
        c, s = cos(a), sin(a)
        verts = [(x + u, y + v * c - j * s, z + v * s + j * c) for u, v, j in points]
        for f in faces:
            g.face([verts[i] for i in f], 0xFFFFFF)

    def limb(name, x, y, z, length, angle):
        dy, dz = -length * cos(angle), -length * sin(angle)
        place(name, x, y + dy * 0.5, z + dz * 0.5, angle)
        return y + dy, z + dz

    wave = sin(pi * phase / 6) if not seated else 0
    hip = 0.69 if seated else 0.59 if duck else 0.91 - 0.031 * wave**2
    lean = -0.137 if duck else -0.033 if seated else 0.0
    if not first:
        place("head", 0, hip + 0.651, lean)
        place("neck", 0, hip + 0.507, lean)
    if not first or not duck:
        place("chest", 0, hip + 0.264, lean * 0.6, -0.24 if duck else 0.0)
    place("pelvis", 0, hip, 0)
    for side in (-1, 1):
        x = 0.096 * side
        y, z = limb("thigh", x, hip, 0, 0.411, 1.426 if seated else 1.093 if duck else side * wave * 0.461)
        y, z = limb(
            "leg", x, y, z, 0.406, -0.12 if seated else -0.608 if duck else min(0, side * wave) * 0.436
        )
        place("foot", x, y - 0.023, z - 0.05)
        if first and (seated or duck):
            continue
        x = side * (0.182 if seated else 0.239)
        reaching = carry or seated
        y, z = limb("upper", x, hip + 0.418, lean, 0.296, 0.534 if reaching else -0.378 * wave * side)
        y, z = limb("fore", x, y, z, 0.268, 1.78 if reaching else 0.144 - 0.29 * wave * side)
        place(
            "hand",
            x,
            y - (0 if reaching else 0.062),
            z - (0.045 if reaching else 0.012),
            1.57 if reaching else 0.0,
        )
    return g
