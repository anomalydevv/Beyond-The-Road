"""Original hard-surface mesh library. The same triangles feed Blender and PyRay."""

from itertools import pairwise

from . import landscape, workshop
from .layout import (
    GARAGE_VENDOR,
    POSTS,
    biome,
    bridge_distance,
    WALLS,
    ground,
    nearby,
    road,
    scenery,
    stop,
)
from .mesh import BLACK, GOLD, IRON, IVORY, ORANGE, SILVER, TEAL, WHITE, Geo
from .vehicles import chassis, component
from .workshop import door_geo

__all__ = ["chassis", "component", "desert", "desert_steps", "door_geo", "garage"]


def kiosk(g):
    x, z = GARAGE_VENDOR
    # Turn the roadside counter to face the garage exit.
    start = len(g.v)
    landscape.counter(g, 0, 0, -10.55, TEAL)
    for i in range(start, len(g.v), 3):
        g.v[i], g.v[i + 2] = x - g.v[i], z - g.v[i + 2]
        g.n[i], g.n[i + 2] = -g.n[i], -g.n[i + 2]
    b = g.box
    b(x, 1.21, z - 1.07, 4.4, 2.42, 0.12, 0x244748)
    b(x, 0.72, z + 1.08, 4.14, 0.042, 0.035, GOLD)
    for sign in (-1, 1):
        b(x + sign * 2.1, 1.29, z + 0.77, 0.09, 2.58, 0.09, IRON)
        for row in range(3):
            b(x + sign * 1.32, 1.02 + row * 0.38, z - 0.83, 1.48, 0.045, 0.42, 0xA77443)
            for col in range(6):
                color = (ORANGE, GOLD, TEAL, SILVER, 0xB1432C)[(col + row) % 5]
                b(x + sign * (0.78 + 0.213 * col), 1.19 + row * 0.38, z - 0.81, 0.15, 0.29, 0.21, color)
    for i in range(-6, 7):
        tint = ORANGE if i % 2 else IVORY
        b(x + i * 0.38, 2.54, z + 0.1, 0.38, 0.095, 2.95, tint)
        b(x + i * 0.38, 2.42, z + 1.55, 0.38, 0.21, 0.045, tint)
    b(x, 2.8, z + 1.55, 3.35, 0.66, 0.12, IRON)
    g.lettering("MARKET", x, 2.8, z + 1.617, 0.096, GOLD, False, 252)
    b(x, 2.44, z + 0.23, 2.4, 0.08, 0.22, WHITE, 252)


def garage():
    g = Geo()
    kiosk(g)
    B, R = g.box, g.rod
    B(0, -0.105, 0, 36, 0.22, 26, 0xBEC3BD, 253)
    B(0, -0.12, -18, 35, 0.22, 10, 0xB3B0A6, 248)
    for x, z, w, d in WALLS:
        if abs(x) == 18:
            workshop.windows(g, 1 if x > 0 else -1)
        else:
            B(x, 3.5, z, w, 7, d, 0xE7E9E5, 253)
        B(x, 0.52, z, w + 0.02, 1.04, d + 0.02, 0x396767)
        B(x, 1.19, z, w + 0.03, 0.12, d + 0.03, ORANGE)
        B(x, 0.11, z, w + 0.04, 0.22, d + 0.04, IRON)
    B(0, 5.1, 7, 36, 3.8, 0.23, 0xEEEAE2, 253)
    B(0, 5.85, -13, 8, 2.3, 0.31, IRON)
    B(0, 7.12, 0, 37, 0.3, 27, 0xC1C4BB)
    for x, z in POSTS:
        B(x, 3.5, z, 0.48, 7, 0.48, TEAL)
        B(x, 0.7, z, 0.55, 1.4, 0.55, GOLD)
        for y in (0.33, 0.83, 1.33):
            B(x, y, z, 0.56, 0.2, 0.56, BLACK)
        B(x, 0.08, z, 0.72, 0.16, 0.72, IRON)
    for z in (-11, -6, -1, 4, 9):
        B(0, 6.69, z, 36, 0.44, 0.22, IRON)
        B(0, 6.44, z, 36, 0.06, 0.37, TEAL)
        for x in (-12, -4, 4, 12):
            B(x, 6.29, z, 3.7, 0.2, 0.67, IRON)
            for i in (-0.16, 0.16):
                B(x, 6.16, z + i, 3.46, 0.075, 0.12, WHITE, 252)
    for x in (-9, 9):
        R((x, 5.91, -13), (x, 5.91, 13), 0.22, SILVER, 12)
        R(
            (x + (0.47 if x > 0 else -0.47), 5.85, -13),
            (x + (0.47 if x > 0 else -0.47), 5.85, 13),
            0.08,
            ORANGE,
        )
        for z in range(-12, 13, 4):
            R((x, 5.91, z), (x, 5.91, z + 0.13), 0.255, IRON, 12)
    for side in (-1, 1):
        B(side * 4.13, 2.4, -12.79, 0.26, 4.8, 0.25, ORANGE)
        B(side * 3.02, 0.018, -3, 0.095, 0.015, 19, GOLD)
        B(side * 3.21, 0.018, -3, 0.04, 0.015, 19, IVORY)
        for z in range(-11, 7, 2):
            B(side * 5, 0.02, z, 0.18, 0.02, 1.2, IVORY)
        for z in range(-11, 7):
            B(side * 2.61, 0.019, z, 0.52, 0.018, 0.23, GOLD, 255, 0.54 * side)
        B(side * 8, 2.2, -12.82, 4.5, 2.75, 0.1, TEAL)
        g.lettering("01" if side < 0 else "02", side * 8, 2.2, -12.75, 0.364, IVORY)
    B(0, 5.09, -12.79, 8.52, 0.24, 0.26, ORANGE)
    g.lettering("DUSTBOUND", 0, 6.025, -12.825, 0.199, IVORY)
    workshop.furnishings(g)
    workshop.details(g)
    for x in (-12, 0, 12):
        B(x, 3.5, 6.82, 2.1, 0.49, 0.15, TEAL)
        B(x, 3.5, 7.18, 2.1, 0.49, 0.15, TEAL)
        for i in (-1, 1):
            B(x + i * 1.04, 1.6, 7, 0.12, 3.2, 0.34, IRON)
    g.word("SERVIS", -0.878, 3.66, 7.27, 0.08, IVORY)
    for x, word in ((-12, "OFIS"), (0, "ODA"), (12, "DEPO")):
        g.word(word, x + (len(word) * 2 - 1) * 0.082, 3.66, 6.71, 0.082, IVORY, True)
    R((16, 0, 17), (16, 4.7, 17), 1.9, 0xA1ADA6, 20)
    for j in (0, 1, 3, 4.6):
        R((16, j, 17), (16, j + 0.12, 17), 1.95, IRON, 20)
    R((16, 4.7, 17), (16, 5.18, 17), 1.92, TEAL, 20, 255, 0.31)
    for i in (-1, 1):
        B(i * 4, 2.17, 12.8, 2.13, 1.07, 0.14, IRON)
        B(i * 4, 2.17, 12.71, 1.92, 0.89, 0.08, IVORY)
        for a in range(3):
            B(i * 4, 2.4 - a * 0.2, 12.66, 1.2, 0.027, 0.03, TEAL)
    for i in range(-5, 6):
        B(i * 0.75, 0.023, -12, 0.42, 0.02, 0.49, GOLD, 255, 0.48)
    # compressor cylinders, wall vents and work lights
    for x in (-16, 16):
        for j in range(3):
            z = -12.09 + j * 0.58
            R((x, 0, z), (x, 1.29, z), 0.25, ORANGE, 12)
            R((x, 1.29, z), (x, 1.47, z), 0.25, ORANGE, 12, 255, 0.075)
            R((x, 1.47, z), (x, 1.61, z), 0.07, BLACK)
    for i in (-1, 1):
        x = i * 10
        B(x, 3.6, -17, 10, 0.25, 6, TEAL)
        for z in (-19, -14):
            B(x + i * 4, 1.8, z, 0.18, 3.6, 0.18, IRON)
    return g


def horizon(index, seed, column):
    return desert(index, seed, -1, column)


def desert(index, seed, detail=1, column=0, route=1):
    for result in desert_steps(index, seed, detail, column, route):
        if result is not None:
            return result


def desert_steps(index, seed, detail=1, column=0, route=1):
    g = Geo()
    start = index * 256

    def path(z, x, h=0.025):
        u = road(z, seed) + x
        return (u, ground(u, z, seed) + h, z - start)

    def strip(lo, hi, z, d, c, h):
        g.face(
            [path(z, lo, h), path(z + d, lo, h), path(z + d, hi, h), path(z, hi, h)],
            c,
            249 if lo == -4.6 and z < 0 else 236 if h > 0 else 248,
        )

    # The road is the central strip. Add a moving window of samples in the open desert.
    centre = column * 256
    bands = {-14, -6, -4.6, 4.6, 6, 14}
    bands.update(range(centre - 2560, centre + 2561, 256))
    bands.update(range(centre - 512, centre + 513, 64))
    if detail >= 0:
        bands.update(range(centre - 256, centre + 257, 8))
    bands = sorted(u for u in bands if abs(u) >= 4.6 and abs(u - centre) <= 2560)
    sites = ([-178] if index == -1 else []) + [
        stop(n, seed)[2] for n in nearby(start + 128, route) if start - 28 < stop(n, seed)[2] < start + 284
    ]
    if sites and abs(centre) < 512 and detail >= 0:
        bands = sorted(set(bands).union({side * v for side in (-1, 1) for v in (7, *range(8, 33, 2))}))
    z = start
    while z < start + 256:
        step = 16 if detail < 0 else 2 if z % 8 or any(abs(z - k) <= 32 for k in sites) else 8
        if bridge_distance(z) <= 56:
            step = 2
        step = min(step, start + 256 - z)
        yield
        for i, j in pairwise(bands):
            if z >= 0:
                c = 0xE6B675
            elif i == -4.6:
                c = 0x495057
            elif abs(i) == 6 and j == -4.6 or i == 4.6:
                c = (0xB8A383, 0x878570, 0xACBACA)[biome(z)]
            else:
                c = (0xE6B675, 0x759553, 0xE0EBF2)[biome(z)]
            strip(i, j, z, step, c, -0.025 if i != -4.6 else -0.006)
        if z >= -16 or abs(centre) > 2304 or detail < 0:
            z += step
            continue
        if bridge_distance(z + 1) < 32:
            for side in (-1, 1):
                edge = side * 5.45
                x, y, d = path(z + 1, edge, 0)
                g.box(x, y + 0.53, d, 0.23, 1.14, 0.23, IRON)
                g.box(x, y + 1.12, d, 0.25, 0.14, 0.25, GOLD, 250)
                for h in (0.41, 1.02):
                    g.rod(path(z, edge, h), path(z + 2, edge, h), 0.095, SILVER, 6)
                a, b = (0, 5.2) if z % 4 else (5.2, 0)
                g.rod(path(z, edge, a), path(z + 2, edge, b), 0.14, 0x963E25, 6)
                g.rod(path(z, edge, 5.2), path(z + 2, edge, 5.2), 0.16, 0xAE4827, 6)
                if side == 1 and z % 8 == 0:
                    g.rod(path(z, edge, 5.2), path(z, -edge, 5.2), 0.12, IRON, 6)
        for a in (-4.21, 4.1):
            strip(a, a + 0.105, z, step, 0xF5E5C5, 0.005)
        if z % 8 < 4:
            strip(-0.07, 0.07, z, min(step, 3.8 - z % 8), GOLD, 0.009)
        z += step

    if detail < 0:
        yield g
        return
    if abs(centre) >= 256:
        landscape.wilderness(g, path, seed, index, column)
    if abs(centre) > 2304:
        yield g
        return
    yield from landscape.roadside(g, path, detail, seed, index, scenery(index, seed))
    for n in nearby(start + 128, route):
        x, y, z, k = stop(n, seed)
        if start <= z < start + 256:
            landscape.building(g, x, y, z - start, k)
    yield g
