"""Workshop fittings. Surfaces used for item placement stay clear."""

from math import cos, pi, sin

from .layout import BENCHES, CRATES, LEAVES, POSTS
from .mesh import BLACK, GOLD, IRON, IVORY, ORANGE, SEAL, SILVER, TEAL, WHITE, Geo


def windows(g, side):
    B = g.box
    x = side * 18
    for y, h in ((1.435, 2.87), (6.135, 1.73)):
        B(x, y, 0, 0.30, h, 26, 0xEBEDE7, 253)
    for z in (-12.8, -6, 0, 6, 12.8):
        B(x, 4.07, z, 0.30, 2.40, 0.4 if abs(z) > 12 else 0.8, 0xEBEDE7, 253)
    for z in (-9, -3, 3, 9):
        B(x, 2.87, z, 0.5, 0.124, 5.53, IRON)
        B(x, 5.235, z, 0.43, 0.099, 5.38, IRON)
        B(x, 4.07, z, 0.15, 0.084, 5.2, IRON)
        for k in range(-2, 3):
            B(x, 4.07, z + k * 1.288, 0.156, 2.396, 0.075, IRON)
        g.face(
            [(x, 2.92, z - 2.58), (x, 2.92, z + 2.58), (x, 5.2, z + 2.58), (x, 5.2, z - 2.58)], 0xA4CDDD, 251
        )


def bench(g, x, z):
    i = 1 if x > 0 else -1
    B, C, R = g.box, g.chamfer, g.rod
    B(x, 0.954, z, 1.48, 0.132, 3.65, 0x9C7655, 242)
    B(x, 0.851, z, 1.42, 0.079, 3.60, TEAL)
    for u in (-0.61, 0.61):
        for v in (-1.64, 1.64):
            B(x + u, 0.439, z + v, 0.125, 0.826, 0.125, IRON)
            B(x + u, 0.037, z + v, 0.172, 0.066, 0.174, BLACK)
    B(x, 0.208, z, 1.32, 0.082, 3.4, TEAL)
    for j in (-1, 1):
        C(x, 0.468, z + j, 1.052, 0.436, 0.82, 0.051, 0x8F3E27)
        B(x, 0.657, z + j, 1.072, 0.037, 0.846, BLACK)
        B(x - i * 0.536, 0.49, z + j, 0.029, 0.085, 0.29, SILVER, 247)
    # Tool rail faces the open aisle. No props cover the two loose part locations.
    u = x + i * 0.674
    B(u, 1.58, z, 0.084, 1.18, 3.58, 0x2D454A)
    for y in (1.19, 1.61, 2.06):
        B(u - i * 0.054, y, z, 0.033, 0.03, 3.51, 0x566667, 247)
    for k in range(7):
        v = z - 1.53 + 0.224 * k
        y = 1.92 - 0.038 * k
        a = u - i * 0.091
        B(a, y - 0.143, v, 0.022, 0.249 + 0.011 * k, 0.036, SILVER, 247)
        B(a, y - 0.026, v, 0.035, 0.039, 0.103, SILVER, 247)
        for j in (-1, 1):
            B(a, y + 0.012, v + j * 0.046, 0.026, 0.064, 0.021, SILVER, 247)
        R((a, y - 0.285 - 0.006 * k, v), (a - i * 0.029, y - 0.285 - 0.006 * k, v), 0.047, SILVER, 8, 247)
        R(
            (a - i * 0.029, y - 0.285 - 0.006 * k, v),
            (a - i * 0.032, y - 0.285 - 0.006 * k, v),
            0.028,
            BLACK,
            6,
        )
    for k in range(5):
        v = z + 0.12 + k * 0.213
        a = u - i * 0.096
        B(a, 1.572, v, 0.041, 0.256, 0.038, SILVER, 247)
        R((a, 1.694, v), (a, 1.90, v), 0.046, ORANGE if k % 2 == 0 else GOLD, 6)
    B(u - i * 0.12, 1.36, z + 1.322, 0.189, 0.236, 0.56, 0xA44829)
    for j in (-1, 1):
        B(u - i * 0.215, 1.396, z + 1.32 + j * 0.168, 0.024, 0.091, 0.055, SILVER, 247)
    B(u - i * 0.185, 2.185, z, 0.475, 0.092, 3.65, TEAL)
    B(u - i * 0.268, 2.132, z, 0.093, 0.038, 2.71, WHITE, 252)
    # Bench vise, central so the randomized items never overlap it.
    R((x - i * 0.486, 1.02, z), (x - i * 0.486, 1.126, z), 0.169, IRON, 12)
    B(x - i * 0.491, 1.175, z, 0.38, 0.123, 0.161, TEAL)
    for j in (-1, 1):
        B(x - i * 0.489 + j * 0.099, 1.25, z, 0.084, 0.168, 0.209, TEAL)
        B(x - i * 0.489 + j * 0.099, 1.33, z, 0.091, 0.037, 0.215, SILVER, 247)
    R((x - i * 0.639, 1.161, z), (x - i * 0.784, 1.161, z), 0.029, IRON)
    R((x - i * 0.782, 1.063, z - 0.017), (x - i * 0.782, 1.267, z + 0.02), 0.016, SILVER, 6, 247)


def furnishings(g):
    B, C, R = g.box, g.chamfer, g.rod
    for x, z in BENCHES:
        bench(g, x, z)
    for x, z in CRATES:
        if abs(x) == 4:
            i = 1 if x > 0 else -1
            for side in (-1, 1):
                B(x, 0.728, z + side * 0.583, 1.98, 0.136, 0.068, IRON)
                for a in (-0.889, 0.889):
                    R((x + a, 0.01, z + side * 0.554), (x + a, 0.875, z + side * 0.554), 0.039, IRON)
            C(x, 0.866, z, 1.974, 0.231, 1.154, 0.074, 0xA3B6AE, 241)
            C(x + i * 0.643, 1.047, z, 0.529, 0.156, 0.931, 0.061, IVORY, 241)
            C(x - i * 0.451, 1.014, z, 0.989, 0.074, 1.164, 0.025, 0x376269, 241)
            for j in range(3):
                B(x - i * (0.13 + 0.046 * j), 1.055, z, 0.022, 0.008, 1.138, IVORY)
            continue
        for j in (-1, 0, 1):
            B(x, 0.175 + 0.287 * (j + 1), z, 1.996, 0.278, 1.235, 0xA27A4E, 242)
        B(x, 0.885, z, 2, 0.057, 1.25, 0xC49762, 242)
        for u in (-0.87, 0.87):
            B(x + u, 0.461, z, 0.087, 0.92, 1.28, IRON)
            for v in (-1, 1):
                for y in (0.134, 0.741):
                    R((x + u, y, z + v * 0.635), (x + u, y, z + v * 0.659), 0.023, SILVER, 6, 247)
        B(x, 0.468, z - 0.621, 0.574, 0.278, 0.015, IVORY)
        g.lettering("PARTS", x, 0.47, z - 0.631, 0.023, BLACK, True)
    for x in (-11, 11):
        # Both cabinets are hollow. At rest each drawer sits just inside the runners.
        h = 2.18 if x < 0 else 1.06
        B(x, h / 2, 3.328, 1.4, h, 0.064, TEAL)
        B(x, 0.076, 3.007, 1.37, 0.127, 0.622, IRON)
        B(x, h - 0.033, 3.009, 1.418, 0.066, 0.705, TEAL)
        for u in (-0.676, 0.676):
            B(x + u, h / 2, 3.022, 0.056, h - 0.043, 0.625, TEAL)
        if x < 0:
            for y in (0.565, 1.082, 1.576):
                B(x, y, 3.023, 1.338, 0.043, 0.57, SILVER, 247)
                for j in (-1, 1):
                    C(x + j * 0.301, y + 0.148, 3.023, 0.361, 0.242, 0.34, 0.021, 0x8E533B)
                    B(x + j * 0.301, y + 0.15, 2.851, 0.211, 0.096, 0.013, IVORY)
        else:
            for y in (0.242, 0.467):
                B(x, y, 2.707, 1.31, 0.202, 0.107, TEAL)
                B(x, y, 2.641, 0.426, 0.05, 0.08, SILVER, 247)
            for u in (-0.628, 0.628):
                B(x + u, 0.716, 3.012, 0.028, 0.044, 0.547, IRON)


def details(g):
    B, C, R = g.box, g.chamfer, g.rod
    for side in (-1, 1):
        # Recessed wheel tracks, chamfered ramps, drain slots and locating bolts.
        for z in (-2, 2):
            x = side * 2.294
            C(x, 0.071, z, 0.438, 0.128, 1.113, 0.042, IRON, 247)
            B(x, 0.136, z, 0.319, 0.018, 0.894, BLACK)
            for k in range(-4, 5):
                B(x, 0.15, z + 0.086 * k, 0.285, 0.014, 0.027, 0x51585A)
        x = side * 1.73
        B(x, 0.012, -1.6, 0.255, 0.008, 7.6, BLACK)
        for k in range(38):
            B(x, 0.019, -5.3 + k * 0.20, 0.239, 0.009, 0.093, 0x697273, 247)
        for x, z in POSTS:
            if side * x < 0:
                continue
            for i in (-1, 1):
                for j in (-1, 1):
                    R(
                        (x + 0.287 * i, 0.153, z + 0.287 * j),
                        (x + 0.287 * i, 0.191, z + 0.287 * j),
                        0.039,
                        SILVER,
                        6,
                        247,
                    )
            B(x, 6.552, z, 0.681, 0.734, 0.521, IRON)
            B(x, 6.209, z, 0.703, 0.067, 0.551, TEAL)
        # Brackets, junction boxes and conduit follow the walls, not the walkable floor.
        x = side * 4.582
        B(x, 1.424, -12.768, 0.482, 0.698, 0.182, IRON)
        B(x, 1.424, -12.663, 0.403, 0.624, 0.039, 0x7B8D8A)
        for j, tint in enumerate((0x4CBA6F, 0xD34323)):
            R((x, 1.549 - j * 0.22, -12.632), (x, 1.549 - j * 0.22, -12.564), 0.071, tint, 12)
        R((x, 1.74, -12.786), (x, 5.641, -12.786), 0.036, SILVER, 6, 247)
        # Extractor fans in both front bays.
        x = side * 12.65
        B(x, 4.34, -12.824, 2.02, 1.92, 0.11, IRON)
        R((x, 4.34, -12.77), (x, 4.34, -12.699), 0.834, SEAL, 24)
        for j in range(8):
            a = j * pi / 4
            g.face(
                [
                    (x + u * cos(a + v), 4.34 + u * sin(a + v), -12.684)
                    for u, v in ((0.112, 0), (0.751, 0.19), (0.74, 0.56), (0.112, 0.53))
                ],
                SILVER,
                247,
            )
        R((x, 4.34, -12.684), (x, 4.34, -12.613), 0.143, TEAL, 12)
        for j in range(-4, 5):
            B(x, 4.34 + j * 0.184, -12.598, 1.76, 0.027, 0.027, BLACK)
        x = side * 10
        B(x, 3.745, -17, 10.22, 0.069, 6.22, IVORY)
        B(x, 3.583, -20.016, 10.11, 0.072, 0.076, ORANGE)
        for z in (-19, -14):
            B(side * 14, 0.188, z, 0.331, 0.376, 0.331, IRON)
            R((side * 14, 2.776, z), (side * 13.13, 3.535, z), 0.077, IRON, 6)
            B(x, 3.442, z, 2.509, 0.067, 0.148, WHITE, 252)
    for j in (-1, 1):
        R((16 + j * 0.254, 0.09, 18.972), (16 + j * 0.254, 5.23, 18.972), 0.031, IRON)
    for k in range(15):
        R((15.727, 0.283 + k * 0.33, 18.972), (16.273, 0.283 + k * 0.33, 18.972), 0.024, SILVER, 6, 247)
    g.cable(
        [
            (16, 4.662, 17),
            (16, 5.618, 17),
            (15.715, 5.815, 17),
            (14.131, 5.815, 17),
            (13.78, 5.562, 17),
            (13.78, 5.562, 12.96),
        ],
        0.091,
        IRON,
        8,
        247,
    )
    g.lettering("DUSTBOUND", 0, 5.936, -13.172, 0.181, IVORY, True)
    for i in (-1, 1):
        B(i * 10.841, 2.58, -13.195, 6.023, 0.193, 0.086, ORANGE)
        g.lettering("SERVIS", i * 10.841, 3.716, -13.211, 0.171, TEAL, True)


def door_geo(k):
    g = Geo()
    w = abs(LEAVES[k][2])
    h = 4.691 if w == 4 else 3.191 if w == 2 else 2.12 if k == "locker" else 0.38
    B, R = g.box, g.rod
    hinge = -1 if k != "right" else 1
    if w < 2:
        y = 0.785 if k == "drawer" else h / 2 + 0.022
        B(0, y, 0, w - 0.029, h, 0.112, 0x457578)
        B(0, y, -0.061, w - 0.12, h - 0.093, 0.015, TEAL)
        B(0, y, -0.107, 0.424, 0.052, 0.058, SILVER, 247)
        for j in (-1, 1):
            B(j * 0.179, y, -0.082, 0.055, 0.062, 0.094, IRON)
        if k == "drawer":
            B(0, 0.629, 0.321, 1.204, 0.041, 0.549, IRON)
            B(0, 0.743, 0.592, 1.204, 0.243, 0.028, TEAL)
            for i in (-1, 1):
                B(i * 0.595, 0.737, 0.321, 0.024, 0.245, 0.546, TEAL)
            for j in range(-3, 4):
                R((j * 0.123, 0.673, 0.205), (j * 0.123, 0.673, 0.393), 0.021, SILVER, 8, 247)
                R((j * 0.123, 0.673, 0.383), (j * 0.123, 0.673, 0.51), 0.035, ORANGE, 8)
        else:
            for y in (0.319, 1.811):
                for j in range(-2, 3):
                    B(0, y + j * 0.055, -0.08, 0.75, 0.026, 0.039, IRON)
        return g
    # Separate rails around an actual pane, with the handle opposite its hinge.
    lower = h * 0.548
    upper = h * 0.769
    B(0, lower / 2 + 0.007, 0, w - 0.023, lower, 0.141, TEAL)
    B(0, (upper + h) * 0.5, 0, w - 0.023, h - upper, 0.141, TEAL)
    for j in (-1, 1):
        B(j * w * 0.437, (lower + upper) / 2, 0, w * 0.126 - 0.023, upper - lower, 0.141, TEAL)
        B(j * w * 0.369, (lower + upper) / 2, 0, 0.065, upper - lower, 0.156, BLACK)
    for y in (lower, upper):
        B(0, y, 0, w * 0.762, 0.062, 0.158, BLACK)
    g.face(
        [
            (u, y, 0)
            for u, y in ((-w * 0.369, lower), (w * 0.369, lower), (w * 0.369, upper), (-w * 0.369, upper))
        ],
        0x9AB6BF,
        251,
    )
    if w == 4:
        for j in (-1, 0, 1):
            B(j * 0.74, (lower + upper) * 0.5, 0, 0.035, upper - lower, 0.086, IRON)
    for i in (-1, 1):
        B(0, h * 0.294, i * 0.08, w * 0.874, h * 0.388, 0.031, 0x34595A)
        for j in range(-3, 4):
            B(j * w * 0.111, h * 0.303, i * 0.101, 0.033, h * 0.339, 0.013, TEAL)
        B(0, 0.137, i * 0.086, w - 0.143, 0.207, 0.044, IRON, 247)
        x = -hinge * w * 0.409
        y = 1.32 if w == 4 else 1.144
        for dy in (-0.235, 0.235):
            R((x, y + dy, i * 0.069), (x, y + dy, i * 0.202), 0.027, IRON, 8, 247)
        R((x, y - 0.251, i * 0.201), (x, y + 0.251, i * 0.201), 0.036, SILVER, 10, 247)
        if w == 4:
            for j in range(-4, 5):
                B(j * 0.387, 0.668, i * 0.116, 0.241, 0.102, 0.023, GOLD)
    for y in (0.495, h * 0.48, h - 0.384):
        x = hinge * (w * 0.5 - 0.024)
        R((x, y - 0.156, -0.083), (x, y + 0.156, -0.083), 0.049, IRON, 8, 247)
        B(x - hinge * 0.13, y, -0.089, 0.27, 0.138, 0.031, IRON, 247)
    return g
