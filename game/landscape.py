"""Low-poly sandstone, roadside plants and the six service stops."""

from math import cos, pi, sin
from random import Random

from .mesh import BLACK, GOLD, IRON, IVORY, RUBBER, SILVER, WHITE


def rock(g, rng, x, y, z, size, tint):
    count = 6
    scales = [rng.uniform(0.69, 1.14) for _ in range(count)]
    shift = rng.uniform(-0.34, 0.34)
    tall = rng.uniform(0.52, 1.01)

    def ring(h, r):
        return [
            (
                x + size * (shift * h + s * r * sin(j * pi / 3)),
                y + size * h * (tall + 0.15 * sin(3.61 * j)),
                z + size * s * r * cos(j * pi / 3),
            )
            for j, s in enumerate(scales)
        ]

    a, b, c = ring(-0.35, 1.04), ring(0.39, 0.879), ring(0.79, 0.48)
    g.bridge(a, b, tint, 240, False)
    g.bridge(b, c, tint, 240, False)
    g.face(c, 0xD19B67, 240)


def mesa(g, rng, x, y, z, size):
    count = rng.choice((7, 8, 10))
    angles = [j * 2 * pi / count + rng.uniform(-0.095, 0.095) for j in range(count)]
    scales = [rng.uniform(0.72, 1.17) for _ in angles]
    stretch = rng.uniform(0.55, 1.18)
    high = rng.uniform(0.58, 1.47)
    top = rng.uniform(0.16, 0.61)
    drift = rng.uniform(-0.18, 0.18)

    def level(h, r):
        return [
            (
                x + size * (s * r * sin(a) + drift * h),
                y + size * h * (high + 0.031 * sin(a * 4)),
                z + size * stretch * s * r * cos(a),
            )
            for a, s in zip(angles, scales)
        ]

    prev = level(-0.16, 1.056)
    for h, r, c in (
        (0.38, top + 0.16, 0xC98359),
        (0.49, top + 0.09, 0x995039),
        (0.79, top + 0.028, 0xB66041),
        (0.83, top + 0.055, 0x813B2D),
        (0.895, top, 0xB77047),
    ):
        nxt = level(h, r)
        g.bridge(prev, nxt, c, 240, False)
        prev = nxt
    g.face(prev, 0xD99E68, 240)


def cactus(g, rng, x, y, z, detailed):
    R = g.rod
    h = rng.uniform(1.38, 3.65)
    r = 0.12 + 0.02 * (h - 1.8)
    col = rng.choice((0x667942, 0x7A853D, 0x486C45))
    R((x, y, z), (x, y + h, z), r, col, 7, 255, 0.81 * r)
    R((x, y + h, z), (x, y + h + 0.113, z), r * 0.81, 0x768842, 7, 255, 0.044)
    for j in range(1 + int(detailed)):
        a = rng.random() * 1.8 + pi * j
        b, c = cos(a) * 0.473, sin(a) * 0.473
        v = y + h * (0.32 + 0.21 * j)
        R((x, v, z), (x + b, v + 0.194, z + c), 0.093, col, 6)
        R((x + b, v + 0.154, z + c), (x + b, v + 0.26 + h * 0.206, z + c), 0.098, col, 6, 255, 0.071)
        if detailed:
            R(
                (x + b, v + 0.26 + h * 0.206, z + c),
                (x + b, v + 0.319 + h * 0.206, z + c),
                0.071,
                0x90964A,
                6,
                255,
                0.042,
            )


def scrub(g, x, y, z, s):
    for j in range(7):
        a = j * 2.4
        dx, dz = 0.13 * s * sin(a), 0.13 * s * cos(a)
        g.face(
            [
                (x - dz, y, z + dx),
                (x + dz, y, z - dx),
                (x + dx * 3.2, y + s * (0.49 + 0.28 * sin(j * 2)), z + dz * 3.2),
            ],
            0x9E863D if j % 2 else 0xAD7136,
        )


def roadside(g, path, detail, seed, index, scenery):
    start = index * 256
    rng = Random(seed + index * 913)
    B, R = g.box, g.rod

    def pole(i):
        z = i * 38
        x, y, d = path(z, 7, 0)
        return x + (0 if i % 3 == 0 else sin(i * 7.44) * 1.35), y + 8, d

    for i in range(-(-start // 38), -(-(start + 256) // 38)):
        yield
        if not i:
            continue
        x, y, z = pole(i)
        base = path(i * 38, 7, -0.17)
        R(base, (x, y, z), 0.154, 0x684832, 7, 242, 0.084)
        B(x, y - 0.45, z, 2.85, 0.14, 0.16, 0x775137, 242)
        for j in (-1, 1):
            R((x + (base[0] - x) * 0.186, y - 1.47, z), (x + j * 0.902, y - 0.426, z), 0.033, IRON, 5)
            B(x + j * 1.19, y - 0.298, z, 0.088, 0.341, 0.088, IRON)
            for k in range(3 if detail else 1):
                yy = y - 0.32 + k * 0.058
                R((x + j * 1.19, yy, z), (x + j * 1.19, yy + 0.052, z), 0.105, 0x7BA197, 6, 247, 0.072)
            if i == -1:
                continue
            u, v, d = pole(i + 1)
            line = [
                (
                    x + (u - x) * t / 6 + j * 1.19,
                    y + (v - y) * t / 6 - 0.149 - sin(t * pi / 6) * 0.86,
                    z + (d - z) * t / 6,
                )
                for t in range(7)
            ]
            g.cable(line, 0.021, BLACK, 3)
        if i % 4 == 0:
            R((x + 0.442, y - 0.984, z), (x + 0.442, y - 0.55, z), 0.201, 0x798B83, 10, 247)
            B(x + 0.31, y - 0.973, z, 0.748, 0.082, 0.151, IRON)
    for d in range(0, 256, 32):
        z = start + d
        if abs(z) < 35:
            continue
        for side in (-1, 1):
            x, y, v = path(z, 5.679 * side, 0)
            B(x, y + 0.341, v, 0.098, 0.777, 0.114, IVORY)
            B(x, y + 0.561, v, 0.106, 0.189, 0.122, BLACK)
            B(x, y + 0.587, v, 0.085, 0.07, 0.135, 0xEA6B1C if side > 0 else WHITE, 250)
        if z % 512 == 0:
            x, y, v = path(z, 5.86, 0)
            B(x, y + 0.85, v, 0.073, 1.796, 0.074, IRON)
            B(x, y + 1.788, v, 0.986, 0.624, 0.063, IVORY)
            B(x, y + 1.788, v, 0.933, 0.576, 0.073, 0x14545B)
            g.lettering("KM", x, y + 1.92, v + 0.042, 0.032, WHITE)
            g.lettering(str(abs(z) // 1000), x, y + 1.674, v + 0.042, 0.04, WHITE)
    for i, z, u, s, tint in scenery:
        if i % 4 == 0:
            yield
        if i >= 85 + detail * 60:
            break
        x, y, d = path(z, u, -0.118)
        if not s:
            cactus(g, rng, x, y, d, detail and abs(u) < 70)
        else:
            rock(g, rng, x, y, d, s, tint)
        if abs(u) < 65 and detail:
            scrub(g, x - 1.16, y, d, 0.81)
    for i in range(12):
        x, y, d = path(rng.uniform(start, start + 256), rng.choice((-1, 1)) * rng.uniform(148, 397), -5)
        mesa(g, rng, x, y, d, rng.uniform(31, 93))
        yield


def building(g, x, y, d, k):
    B, R = g.box, g.rod
    color = (0xB4492D, 0x28616A, 0x784333, 0x934A36, 0x475965, 0x248076)[k]
    plaster = (0xDBC7A7, 0xB6AAA0, 0x926F53, 0xE4C4A3, 0x9AABA8, 0xF0DCA9)[k]
    # Slab and expansion joints sit on the same level pad as the parked vehicle.
    B(x, y - 0.096, d + 4, 15.3, 0.187, 18.9, 0xAD9E88, 248)
    for u in (-5.02, -2.54, 0, 2.54, 5.02):
        B(x + u, y - 0.001, d, 0.024, 0.002, 10.747, 0x63594C, 236)
    for j in (-1, 1):
        B(x + 3.191 * j, y + 0.0005, d, 0.084, 0.003, 8.905, 0xE9CC82, 236)
    B(x, y + 1.04, d + 9, 12, 5.51, 6, plaster)
    B(x, y - 0.224, d + 9, 12.14, 1.41, 6.14, color)
    B(x, y + 3.849, d + 9, 12.51, 0.286, 6.51, color)
    B(x, y + 3.713, d + 9, 12.56, 0.058, 6.55, IVORY)
    front = d + 5.891
    if k == 3:
        g.bridge(
            [(x - 6.41, y + h, d + z) for h, z in ((3.94, 5.52), (3.94, 12.48), (5.767, 9))],
            [(x + 6.41, y + h, d + z) for h, z in ((3.94, 5.52), (3.94, 12.48), (5.767, 9))],
            color,
            242,
        )
        B(x + 3.591, y + 5.106, d + 9.761, 0.627, 2.336, 0.651, 0x7B3C28)
        B(x + 3.591, y + 6.232, d + 9.761, 0.728, 0.163, 0.752, IRON)
    if k in (1, 4):
        width = 5.73 if k == 1 else 7.92
        B(x, y + 0.68, front, width, 4.26, 0.136, BLACK)
        for j in range(11):
            B(x, y + 0.113 + j * 0.249, front - 0.085, width - 0.213, 0.231, 0.072, 0x737D7D)
        for j in (-1, 1):
            B(x + j * width * 0.22, y + 1.895, front - 0.142, 1.09, 0.319, 0.084, 0x24414B)
    else:
        B(x, y + 0.985, front, 1.85, 3.321, 0.126, IRON)
        B(x, y + 1.213, front - 0.082, 1.628, 2.497, 0.067, color)
        B(x, y + 1.737, front - 0.128, 1.342, 1.11, 0.055, 0x436164, 247)
        B(x - 0.612, y + 1.082, front - 0.192, 0.069, 0.511, 0.091, SILVER, 247)
    for j in (-1, 1):
        width = 1.224 if k in (1, 4) else 2.94
        u = x + j * (4.927 if k in (1, 4) else 3.689)
        B(u, y + 1.66, front, width, 1.533, 0.127, IRON)
        for v in (-1, 1):
            B(u + v * width * 0.242, y + 1.664, front - 0.067, width * 0.451, 1.369, 0.037, 0x48737B, 247)
        B(u, y + 0.886, front - 0.061, width + 0.118, 0.128, 0.316, IVORY)
        B(u, y + 2.465, front - 0.19, width + 0.23, 0.121, 0.782, color)
        if k == 2:
            for a in (-1, 0, 1):
                B(u, y + 1.702 + a * 0.321, front - 0.145, width + 0.166, 0.138, 0.056, 0x926342, 242)
        if k in (0, 1, 5):
            B(x + 5 * j, y + 1.522, d, 0.35, 5.692, 0.35, color)
            B(x + 5 * j, y + 0.436, d, 0.508, 1.46, 0.48, IRON)
            R((x + 5 * j, y + 3.052, d), (x + 3.835 * j, y + 4.403, d), 0.077, color, 6)
        elif k == 2:
            for a in range(6):
                R(
                    (x + j * 5, y + a * 0.285 - 0.112, d),
                    (x + j * 5, y + a * 0.285 + 0.155, d),
                    0.51,
                    RUBBER,
                    12,
                    246,
                )
                R(
                    (x + j * 5, y + a * 0.285 + 0.154, d),
                    (x + j * 5, y + a * 0.285 + 0.167, d),
                    0.354,
                    BLACK,
                    12,
                )
        else:
            R((x + j * 5, y - 0.697, d), (x + j * 5, y + 0.968, d), 0.159, IRON, 8)
            B(x + j * 5, y + 0.796, d, 0.307, 0.129, 0.29, GOLD)
        B(x + 5.83 * j, y + 1.821, front, 0.132, 3.799, 0.156, color)
        B(x + 5.56 * j, y + 3.07, front - 0.119, 0.23, 0.167, 0.154, IVORY, 252)
    if k in (0, 1, 5):
        B(x, y + 4.559, d, 12, 0.382, 6.318, color)
        B(x, y + 4.617, d, 12.04, 0.066, 6.352, IVORY)
        for j in (-1, 1):
            B(x + 2.62 * j, y + 4.337, d, 3.476, 0.092, 0.238, WHITE, 252)
            for a in (-1, 1):
                B(x + 4.992 * j, y + 4.227, d + 1.444 * a, 0.156, 0.296, 3.07, IRON)
    if k == 0:
        for side in (-1, 1):
            u = x + side * 5
            B(u, y + 0.463, d, 0.79, 1.382, 0.644, 0xBD4727)
            B(u, y + 1.36, d, 0.84, 0.66, 0.69, IVORY)
            for j in (-1, 1):
                B(u, y + 1.407, d + j * 0.362, 0.631, 0.287, 0.042, BLACK)
                g.lettering("95", u, y + 1.408, d + j * 0.388, 0.034, 0xEEB638, j < 0, 250)
                B(u, y + 1.137, d + j * 0.362, 0.448, 0.092, 0.048, IRON)
            g.cable(
                [
                    (u + 0.413 * side, y + 1.478, d),
                    (u + 0.677 * side, y + 1.315, d),
                    (u + 0.717 * side, y + 0.337, d),
                    (u + 0.451 * side, y + 0.302, d - 0.223),
                    (u + 0.348 * side, y + 0.941, d - 0.33),
                ],
                0.027,
                BLACK,
            )
    if k == 5:
        for i in range(-9, 10):
            B(x + i * 0.574, y + 2.55, front - 0.314, 0.569, 0.206, 1.064, IVORY if i % 2 else color)
    if k == 4:
        for j in (-1, 1):
            for a in range(13):
                B(x + 6.04 * j, y + 1.966, d + 6.154 + a * 0.466, 0.126, 3.14, 0.079, IRON)
    B(x, y + 3.137, front - 0.088, 10, 0.864, 0.123, color)
    g.lettering(
        ("BENZIN", "SERVIS", "HURDA", "EV", "DEPO", "MOLA")[k],
        x,
        y + 3.138,
        front - 0.161,
        0.131,
        WHITE,
        True,
    )
