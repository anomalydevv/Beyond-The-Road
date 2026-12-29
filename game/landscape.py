"""Low-poly sandstone, roadside plants and the six service stops."""

from math import cos, pi, sin
from random import Random

from .layout import MARKETS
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
    if detailed:
        count = 20

        def ribbed(points, width):
            prev = None
            for cx, cy, cz, scale in points:
                ring = []
                for j in range(count):
                    a = j * 2 * pi / count
                    radius = width * scale * (0.84 if j % 2 else 1)
                    ring.append((cx + cos(a) * radius, cy, cz + sin(a) * radius))
                if prev:
                    for j in range(count):
                        g.face((prev[j - 1], ring[j - 1], ring[j], prev[j]), col if j % 2 else 0x546D3B)
                prev = ring
            g.face(prev[::-1], 0x9BA858)

        ribbed(
            [
                (x, y + h * t, z, s)
                for t, s in ((0, 0.9), (0.45, 1.08), (0.93, 0.91), (0.985, 0.61), (1, 0.15))
            ],
            r,
        )
        for side in (-1, 1):
            angle = rng.random() * 1.7
            u, v = side * cos(angle), side * sin(angle)
            base = y + h * (0.43 + 0.085 * side)
            arm = r * 0.72
            points = [(x, base, z)]
            for j in range(1, 6):
                a = j * pi / 10
                points.append((x + u * 0.41 * sin(a), base + 0.37 * (1 - cos(a)), z + v * 0.41 * sin(a)))
                R(points[-2], points[-1], arm, col, 10)
            cx, cy, cz = points[-1]
            top = cy + h * rng.uniform(0.13, 0.28)
            ribbed([(cx, cy - 0.045, cz, 1), (cx, top - 0.063, cz, 0.96), (cx, top, cz, 0.43)], arm)
            if rng.random() < 0.32:
                R((cx, top, cz), (cx, top + 0.066, cz), 0.024, 0xCF5637, 6, 255, 0.043)
        return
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


def wilderness(g, path, seed, index, column):
    for tile in range(column - 1, column + 2):
        rng = Random(seed + index * 1337 + tile * 70139)
        for i in range(25):
            offset = tile * 256 + rng.uniform(-128, 128)
            if abs(offset) < 155:
                continue
            x, y, z = path(index * 256 + rng.uniform(0, 256), offset, -0.16)
            if i % 4:
                rock(g, rng, x, y, z, rng.uniform(0.23, 1.34), 0xB2754D)
            else:
                cactus(g, rng, x, y, z, abs(tile - column) == 0)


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
        if i >= 0:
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
        if z > -35:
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


def market(g, x, y, d, color, plaster):
    b = g.box
    b(x, y + 1.85, d + 11.9, 12, 3.7, 0.2, plaster)
    for side in (-1, 1):
        b(x + side * 5.9, y + 1.85, d + 9, 0.2, 3.7, 6, plaster)
        b(x + side * 3.55, y + 1.85, d + 6, 4.9, 3.7, 0.2, plaster)
        b(x + side * 3.55, y + 1.55, d + 5.875, 3.8, 1.67, 0.06, 0x344D55, 247)
        b(x + side * 1.11, y + 1.36, d + 5.9, 0.12, 2.72, 0.21, color)
        for j in range(4):
            b(x + side * 4.85, y + 0.22 + j * 0.51, d + 9, 1, 0.075, 4, IRON)
            for k in range(7):
                b(
                    x + side * 4.74,
                    y + 0.43 + j * 0.51,
                    d + 7.48 + k * 0.5,
                    0.6,
                    0.34,
                    0.39,
                    (0xC74622, 0x327470, GOLD, IVORY)[(j + k) % 4],
                )
    b(x, y + 3.12, d + 6, 2.2, 1.18, 0.2, plaster)
    b(x, y + 0.46, d + 9.86, 4.2, 0.92, 0.76, color)
    b(x, y + 0.954, d + 9.86, 4.32, 0.08, 0.84, IVORY)
    b(x - 1.45, y + 1.14, d + 9.86, 0.57, 0.32, 0.39, BLACK)
    b(x - 1.45, y + 1.16, d + 9.658, 0.43, 0.15, 0.02, 0x8CDEAE, 252)
    for u in (-3, 0, 3):
        b(x + u, y + 3.64, d + 9, 1.84, 0.06, 0.38, IVORY, 252)
    # Shopkeeper faces the opening at negative Z.
    g.chamfer(x, y + 0.92, d + 10.68, 0.64, 0.86, 0.48, 0.14, 0x265254)
    g.rod((x, y + 1.38, d + 10.68), (x, y + 1.57, d + 10.68), 0.29, IVORY, 20, 255, 0.265)
    g.rod((x, y + 1.31, d + 10.68), (x, y + 1.38, d + 10.68), 0.215, IVORY, 20, 255, 0.29)
    g.rod((x, y + 1.57, d + 10.68), (x, y + 1.71, d + 10.68), 0.3, color, 20, 255, 0.21)
    b(x, y + 1.59, d + 10.4, 0.54, 0.047, 0.32, color)
    for side in (-1, 1):
        g.rod((x + 0.1 * side, y + 1.42, d + 10.41), (x + 0.1 * side, y + 1.52, d + 10.41), 0.035, BLACK, 10)
        g.rod(
            (x + 0.27 * side, y + 1.18, d + 10.65), (x + 0.45 * side, y + 1.04, d + 10.03), 0.089, IVORY, 12
        )
        g.rod((x + 0.16 * side, y + 0.04, d + 10.68), (x + 0.16 * side, y + 0.62, d + 10.68), 0.12, BLACK, 10)
    for side in (-1, 1):
        for row in range(4):
            b(x + side * 2.95, y + 0.59 + row * 0.55, d + 11.48, 3.6, 0.08, 0.61, 0x775033, 242)
            for j in range(8):
                u = x + side * (1.44 + 0.43 * j)
                tint = (0xB4492D, 0x3B787C, 0xE5B054, 0xC7D2BD)[(j + row) % 4]
                b(u, y + 0.82 + row * 0.55, d + 11.43, 0.35, 0.385, 0.38, tint)
                b(u, y + 0.85 + row * 0.55, d + 11.23, 0.26, 0.09, 0.015, IVORY)
    b(x, y + 2.51, d + 11.72, 2.46, 0.74, 0.09, IRON)
    g.lettering("MARKET", x, y + 2.51, d + 11.66, 0.091, IVORY, True, 252)
    b(x, y + 2.84, d + 11.64, 2.46, 0.04, 0.12, color)
    b(x, y + 0.75, d + 9.46, 4.18, 0.065, 0.02, IVORY)
    for j in range(3):
        b(x + 1.4 + j * 0.2, y + 1.11, d + 9.76, 0.14, 0.23, 0.17, (GOLD, IVORY, 0x397873)[j])


def building(g, x, y, d, k):
    B, R = g.box, g.rod
    if k in (6, 7):
        concrete = 0xAA9279 if k == 6 else 0x918F82
        B(x, y + 0.07, d + 9, 12, 0.14, 6, concrete)
        for level in range(1 if k == 6 else 3):
            h = y + level * 3.2
            for side in (-1, 1):
                B(x + side * 5.88, h + 1.62, d + 9, 0.23, 3.24, 6, concrete)
            B(x, h + 1.58, d + 11.94, 12, 3.16, 0.18, concrete)
            if k == 6:
                for j in range(12):
                    B(x - 5.5 + j, y + 0.52 + (j % 3) * 0.23, d + 6, 1, 1.04 + (j % 3) * 0.46, 0.32, 0xA36549)
                for j in range(15):
                    B(
                        x - 5 + j * 0.7,
                        y + 0.23,
                        d + 5 + (j % 4) * 0.21,
                        0.67,
                        0.46,
                        0.4,
                        concrete,
                        255,
                        j * 0.71,
                    )
                for j in (-4, -2, 0, 2, 4):
                    R((x + j, y + 3.1, d + 12), (x + j + 0.5, y + 1.36, d + 6), 0.112, 0x71402B, 6, 242)
            else:
                B(x, h + 3.19, d + 9, 12.4, 0.22, 6.3, concrete)
                B(x, h + 0.57, d + 6, 12, 1.14, 0.27, concrete)
                B(x, h + 1.72, d + 6.2, 11.85, 2.6, 0.12, BLACK)
                for j in range(-3, 4):
                    B(x + 2 * j, h + 1.8, d + 6, 0.24, 2.56, 0.28, concrete)
                    if j > -3 and j % 2 == level % 2:
                        B(x + 2 * j - 0.98, h + 1.95, d + 5.8, 1.98, 0.155, 0.09, 0x77553C, 242)
        return
    color = (0xB4492D, 0x28616A, 0x784333, 0x934A36, 0x475965, 0x248076, 0, 0, 0xAE3B37)[k]
    plaster = (0xDBC7A7, 0xB6AAA0, 0x926F53, 0xE4C4A3, 0x9AABA8, 0xF0DCA9, 0, 0, 0xF3F0DE)[k]
    # Slab and expansion joints sit on the same level pad as the parked vehicle.
    B(x, y - 0.096, d + 4, 15.3, 0.187, 18.9, 0xAD9E88, 248)
    for u in (-5.02, -2.54, 0, 2.54, 5.02):
        B(x + u, y - 0.001, d, 0.024, 0.002, 10.747, 0x63594C, 236)
    for j in (-1, 1):
        B(x + 3.191 * j, y + 0.0005, d, 0.084, 0.003, 8.905, 0xE9CC82, 236)
    if k in MARKETS:
        market(g, x, y, d, color, plaster)
    else:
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
    elif k not in MARKETS:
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
        ("BENZIN MARKET", "SERVIS", "HURDA", "EV", "DEPO", "MARKET", "", "", "KLINIK")[k],
        x,
        y + 3.138,
        front - 0.161,
        0.131,
        WHITE,
        True,
    )
