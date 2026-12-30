"""Dustbound vehicle bodies and removable assemblies, in local metres. Front is -Z."""

from itertools import pairwise
from math import cos, pi, sin

from . import customs, haul
from .layout import FACTORY, HATCH, MODELS, PROFILE, SLOTS, cabin, part
from .mesh import (
    BLACK,
    GLASS,
    GOLD,
    IRON,
    IVORY,
    ORANGE,
    PAINT,
    RUBBER,
    SEAL,
    SILVER,
    Geo,
)

METAL = 247
PAINTED = 254
PANE = 251
TYRE = 246
LEATHER = 241
CHROME = 0xCCD0CA
LIVERY = {
    "poyraz": 0x21242A,
    "sport": 0x22232B,
    "truck": 0xF4DDB3,
    "sedan": 0xE5BA88,
    "wagon": 0xC9E4CD,
    "pickup": 0xD3BC82,
    "van": 0xFFF1CF,
}
PLATE = {
    "poyraz": "PZ 12",
    "sport": "SG 8",
    "truck": "BZ 630",
    "sedan": "DB 078",
    "wagon": "SH 084",
    "pickup": "TX 425",
    "van": "AT 808",
}


def extrude(g, xy, start, end, color, tag=255):
    g.bridge([(x, y, start) for x, y in xy], [(x, y, end) for x, y in xy], color, tag)


def stamped_side(g, m, sign, x, y, lo, hi, waist):
    """Rolled lower edge, waist crease, and the lip of the window opening."""
    paint = PAINT[m]
    points = [
        (-0.07, 0),
        (-0.014, 0),
        (0.008, 0.067),
        (0.024, 0.20),
        (0.029, waist - 0.155),
        (0.02, waist - 0.091),
        (-0.01, waist - 0.018),
        (-0.046, waist),
        (-0.082, waist),
        (-0.082, 0.075),
    ]
    extrude(g, [(sign * (x + u), y + v) for u, v in points][::sign], lo, hi, paint, PAINTED)
    trim(g, m, sign, x, y + waist, lo, hi, True)


def trim(g, m, side, x, waist, lo, hi, low):
    z = (lo + hi) * 0.5
    length = hi - lo
    g.box(side * (x + 0.020), waist - 0.095, z, 0.016, 0.021, length, CHROME, METAL)
    g.box(side * (x + 0.015), waist - 0.066, z, 0.012, 0.012, length, LIVERY[m])
    if low:
        g.box(side * (x + 0.029), 0.619 - 0.413, z, 0.022, 0.056, length, SEAL)
        g.box(side * (x + 0.042), 0.627 - 0.413, z, 0.007, 0.013, length, SILVER, METAL)
    if m in ("pickup", "van", "truck"):
        g.box(side * (x + 0.031), waist - 0.206, z, 0.011, 0.094, length, LIVERY[m])
        g.box(side * (x + 0.032), waist - 0.282, z, 0.008, 0.02, length, LIVERY[m])


def arch(g, m, i, j, detail=True):
    _, w, l, *_ = MODELS[m]
    f, _, _ = cabin(m)
    _, _, waist, span = PROFILE[m]
    x = w / 2
    z = j * 0.315 * l
    lo = -l / 2 + 0.04 if j < 0 else f + span * (1 if m == "pickup" else 2)
    hi = f if j < 0 else l / 2 - 0.04
    paint = PAINT[m]
    # Cross sections stop at the arch. There is no panel across the tyre.
    a = 0.421
    y = 0.36
    curve = (
        [(z - a, y - 0.039)]
        + [(z - a * cos(k * pi / 14), y + a * sin(k * pi / 14)) for k in range(15)]
        + [(z + a, y - 0.039)]
    )
    edge = [(lo, 0.321), *curve, (hi, 0.321)]
    for (z0, v), (z1, u) in pairwise(edge):
        if z0 != z1:
            g.face(
                [(i * x, v, z0), (i * x, 0.845, z0), (i * x, 0.845, z1), (i * x, u, z1)][::i], paint, PAINTED
            )
            g.face(
                [
                    (i * (x - 0.128), v, z0),
                    (i * (x - 0.128), 0.845, z0),
                    (i * (x - 0.128), 0.845, z1),
                    (i * (x - 0.128), u, z1),
                ][::-i],
                IRON,
            )
        g.face(
            [(i * x, v, z0), (i * x, u, z1), (i * (x - 0.132), u, z1), (i * (x - 0.132), v, z0)][::i], BLACK
        )
    for za, zb in [(lo, z - a), (z + a, hi)]:
        g.box(i * (x - 0.077), 0.578, (za + zb) * 0.5, 0.111, 0.514, zb - za, paint, PAINTED)
        if zb - za > 0.065:
            g.box(i * (x + 0.005), 0.619, (za + zb) * 0.5, 0.021, 0.056, zb - za, SEAL)
            g.box(i * (x + 0.018), 0.627, (za + zb) * 0.5, 0.008, 0.013, zb - za, CHROME, METAL)
    # Raised stamped lip, with a dark inner return and polished edge.
    rings = []
    for r, dx in ((0.454, -0.004), (0.442, 0.019), (0.411, 0.027), (0.404, -0.019), (0.405, -0.187)):
        rings.append([(i * (x + dx), y + r * sin(k * pi / 14), z - r * cos(k * pi / 14)) for k in range(15)])
    for k, (left, right) in enumerate(pairwise(rings)):
        c, t = [
            (paint, PAINTED),
            (IRON, 255) if m == "pickup" else (paint, PAINTED),
            (CHROME, METAL),
            (SEAL, 255),
        ][k]
        for q in range(14):
            g.face([left[q], left[q + 1], right[q + 1], right[q]][::i], c, t)
    xy = [
        (x - 0.15, 0.842),
        (x, 0.842),
        (x - 0.012, waist - 0.074),
        (x - 0.048, waist - 0.012),
        (x - 0.137, waist - 0.004),
        (x - 0.15, waist - 0.033),
    ]
    extrude(g, [(i * u, v) for u, v in xy][::i], lo, hi, paint, PAINTED)
    trim(g, m, i, x - 0.03, waist, lo, hi, False)
    g.box(i * (x - 0.19), 0.528, z, 0.049, 0.548, 0.82, SEAL)
    if not detail:
        return
    # Hub and shaft are still present when the wheel is removed.
    g.rod((i * 0.35, y, z), (i * (x - 0.094), y, z), 0.053, IRON, 8)
    g.rod((i * (x - 0.178), y, z), (i * (x - 0.119), y, z), 0.148, 0x77665B, 16, METAL)
    g.rod((i * (x - 0.124), y, z), (i * (x - 0.071), y, z), 0.066, SILVER, 12, METAL)
    for k in range(5):
        u, v = y + 0.048 * cos(k * 2 * pi / 5), z + 0.048 * sin(k * 2 * pi / 5)
        g.rod((i * (x - 0.078), u, v), (i * (x - 0.058), u, v), 0.009, BLACK, 6)
    g.box(
        i * (x + 0.004),
        waist - 0.17,
        j * (l * 0.5 - 0.213),
        0.028,
        0.06,
        0.152,
        0xE48023 if j < 0 else 0x9C2724,
    )


def fascia(g, m):
    _, w, l, *_ = MODELS[m]
    x = w / 2
    h = l / 2
    waist = PROFILE[m][2]
    paint = PAINT[m]
    B, C = g.box, g.chamfer
    C(0, (waist + 0.31) / 2, -h + 0.075, w - 0.03, waist - 0.31, 0.17, 0.054, paint, PAINTED)
    C(0, waist - 0.254, -h - 0.012, w - 0.116, 0.322, 0.061, 0.025, SEAL)
    # Centre grille is narrower on the twin round headlight car.
    gw = w - 1.043
    C(0, waist - 0.263, -h - 0.054, gw, 0.284, 0.059, 0.023, SILVER, METAL)
    B(0, waist - 0.263, -h - 0.086, gw - 0.035, 0.248, 0.012, SEAL)
    if m == "pickup":
        for j in range(-7, 8):
            B(j * (gw - 0.09) / 14, waist - 0.263, -h - 0.099, 0.023, 0.23, 0.031, IRON, METAL)
    else:
        for j in range(-2, 3):
            B(
                0,
                waist - 0.263 + j * 0.047,
                -h - 0.098,
                gw - 0.034,
                0.012,
                0.023,
                SILVER if m == "sedan" else IRON,
                METAL,
            )
    C(0, waist - 0.263, -h - 0.123, 0.108, 0.115, 0.046, 0.022, CHROME, METAL)
    B(0, waist - 0.263, -h - 0.149, 0.079, 0.086, 0.014, 0x223D47)
    g.lettering("D", 0, waist - 0.263, -h - 0.158, 0.012, IVORY, True)
    # A low sill leaves an actual opening beyond the tailgate.
    C(0, 0.431, h - 0.063, w - 0.05, 0.225, 0.155, 0.036, paint, PAINTED)
    if m == "sedan":
        C(0, 0.75, h - 0.071, w - 0.03, 0.48, 0.16, 0.037, paint, PAINTED)
        B(0, 0.778, h + 0.015, w - 0.11, 0.265, 0.046, SEAL)
        B(0, 0.777, h + 0.038, 0.86, 0.236, 0.018, paint, PAINTED)
        g.lettering("KESTREL", 0, 0.797, h + 0.049, 0.018, CHROME, False, METAL)
        B(0, 0.675, h + 0.049, 0.78, 0.009, 0.011, CHROME, METAL)
    for side in (-1, 1):
        # Wraparound bumpers with rubber end caps and overriders.
        C(0, 0.43, side * (h + 0.03), w + 0.044, 0.176, 0.229, 0.057, CHROME if m != "van" else IRON, METAL)
        B(0, 0.428, side * (h + 0.146), w - 0.092, 0.059, 0.016, BLACK)
        for i in (-1, 1):
            C(i * (x - 0.151), 0.416, side * (h + 0.129), 0.093, 0.223, 0.089, 0.032, BLACK)
            C(i * (x + 0.008), 0.438, side * (h - 0.14), 0.092, 0.181, 0.476, 0.034, BLACK)
            B(i * (x + 0.057), 0.474, side * (h - 0.143), 0.01, 0.026, 0.41, CHROME, METAL)
        B(0, 0.441, side * (h + 0.166), 0.506, 0.162, 0.041, SEAL)
        B(0, 0.441, side * (h + 0.189), 0.475, 0.133, 0.01, 0xEADDB7)
        g.lettering(PLATE[m], 0, 0.441, side * (h + 0.196), 0.017, BLACK, side < 0)
        for i in (-1, 1):
            B(i * 0.215, 0.446, side * (h + 0.196), 0.012, 0.012, 0.005, IRON)
    for i in (-1, 1):
        if m == "sedan":
            u = i * (x - 0.286)
            B(u, 0.783, h + 0.05, 0.422, 0.21, 0.027, CHROME, METAL)
            B(u, 0.783, h + 0.069, 0.397, 0.19, 0.02, BLACK)
            for a, c, t in [(-0.14, 0xCFCBB1, 232), (0, 0xBD2722, 244), (0.14, 0xE78727, 255)]:
                B(u + i * a, 0.783, h + 0.085, 0.09 if a else 0.174, 0.155, 0.022, c, t)
            for j in (-1, 1):
                B(u, 0.783 + 0.046 * j, h + 0.099, 0.387, 0.006, 0.008, SEAL)
        else:
            u = i * (x - 0.125)
            C(u, (waist + 0.48) / 2, h - 0.068, 0.219, waist - 0.46, 0.16, 0.036, paint, PAINTED)
            B(u, 0.767, h + 0.026, 0.183, 0.429, 0.053, SEAL)
            for y, col, tag in [(0.631, 0xC7C7AC, 232), (0.767, 0xBC2021, 244), (0.903, 0xEF8929, 255)]:
                B(u, y, h + 0.059, 0.157, 0.122, 0.032, col, tag)
                B(u, y, h + 0.077, 0.15, 0.008, 0.005, 0x6C3527)
        g.rod((i * 0.52, 0.26, h - 0.5), (i * 0.52, 0.26, h + 0.105), 0.049, IRON, 10, METAL)
        g.rod((i * 0.52, 0.26, h + 0.105), (i * 0.52, 0.26, h + 0.155), 0.053, CHROME, 12, METAL)
        g.rod((i * 0.52, 0.26, h + 0.155), (i * 0.52, 0.26, h + 0.158), 0.043, SEAL, 12)


def upper(g, m):
    _, w, l, *_ = MODELS[m]
    x = w / 2
    f, e, r = cabin(m)
    rake, back, y, span = PROFILE[m]
    paint = PAINT[m]
    a, b = f + rake, e - back
    cap = LIVERY[m] if m in ("van", "wagon") else paint
    C, B, R = g.chamfer, g.box, g.rod
    # The cant rails and seals meet the same rake points as the glass.
    C(0, r, (a + b) / 2, w - 0.244, 0.107, b - a + 0.143, 0.047, cap, PAINTED)
    C(0, r - 0.055, (a + b) / 2, w - 0.355, 0.037, b - a + 0.03, 0.014, 0x8F806E, LEATHER)
    for i in (-1, 1):
        R((i * (x - 0.077), y - 0.022, f), (i * (x - 0.162), r - 0.015, a), 0.047, paint, 8, PAINTED)
        R((i * (x - 0.077), y - 0.018, e), (i * (x - 0.162), r - 0.015, b), 0.054, paint, 8, PAINTED)
        R(
            (i * (x - 0.122), r - 0.018, a - 0.033),
            (i * (x - 0.122), r - 0.018, b + 0.033),
            0.015,
            CHROME,
            6,
            METAL,
        )
        end = f + span
        if m != "pickup":
            R((i * (x - 0.091), 0.394, end), (i * (x - 0.092), y, end), 0.048, SEAL, 6)
            R((i * (x - 0.092), y, end), (i * (x - 0.156), r - 0.034, end), 0.038, SEAL, 6)
            end += span

        # C pillar or the side glazing of the longer bodies.
        def at(z, t, i=i):
            return (i * (x - 0.075 - 0.082 * t), y + (r - y - 0.037) * t, z)

        if m in HATCH:
            R(at(end, 0), at(end, 1), 0.06, paint, 8, PAINTED)
            g.face([at(end, 0), at(e - 0.054, 0), at(b - 0.027, 1), at(end, 1)][::-i], GLASS, PANE)
            R(at(end, 0), at(e, 0), 0.029, SEAL, 6)
            if m == "van":
                R(at(end + 0.87, 0), at(end + 0.87, 1), 0.038, BLACK, 6)
                R(at(end, 0.67), at(e - 0.08, 0.67), 0.021, BLACK, 6)
                B(i * (x - 0.155), r - 0.124, (b + end) / 2, 0.082, 0.198, b - end, cap, PAINTED)
            for z in (a + 0.153, (a + b) / 2, b - 0.132):
                B(i * (x - 0.241), r + 0.086, z, 0.073, 0.098, 0.152, BLACK)
            R(
                (i * (x - 0.241), r + 0.135, a + 0.084),
                (i * (x - 0.241), r + 0.135, b - 0.071),
                0.028,
                IRON,
                8,
                METAL,
            )
        else:
            top = end - (0.102 if m == "sedan" else 0)
            g.face([at(end, 0), at(e, 0), at(b, 1), at(top, 1)][::-i], paint, PAINTED)
            R(at(end, 0), at(top, 1), 0.032, paint, 6, PAINTED)
    if m in HATCH:
        for z in (a + 0.33, b - 0.32):
            B(0, r + 0.142, z, w - 0.478, 0.037, 0.067, SILVER, METAL)
    if m == "van":
        for j in range(-2, 3):
            C(j * 0.312, r + 0.065, a + 0.049, 0.128, 0.061, 0.135, 0.023, 0xE4882E)
    if m == "pickup":
        B(0, 0.741, e - 0.038, w - 0.182, 0.653, 0.106, paint, PAINTED)
        B(0, 0.50, (e + l / 2) * 0.5, w - 0.263, 0.103, l / 2 - e, IRON)
        for j in range(-5, 6):
            B(j * 0.121, 0.562, (e + l / 2) * 0.5, 0.053, 0.032, l / 2 - e - 0.12, BLACK)
        for i in (-1, 1):
            R((i * 0.764, y, e + 0.207), (i * 0.764, r + 0.025, e + 0.207), 0.049, IRON, 10, METAL)
            R((i * 0.764, r - 0.045, e + 0.207), (i * 0.764, y, e + 1.093), 0.041, IRON, 10, METAL)
            C(i * (x - 0.222), 0.65, l * 0.315, 0.218, 0.346, 0.96, 0.072, IRON)
            B(i * (x - 0.087), y, (e + l / 2) / 2, 0.148, 0.035, l / 2 - e, BLACK)
        R((-0.81, r + 0.025, e + 0.207), (0.81, r + 0.025, e + 0.207), 0.05, IRON, 10, METAL)
        for j in (-1, 1):
            R((0.48 * j, r + 0.123, e + 0.24), (0.48 * j, r + 0.123, e + 0.134), 0.117, BLACK, 12)
            R((0.48 * j, r + 0.123, e + 0.134), (0.48 * j, r + 0.123, e + 0.122), 0.096, IVORY, 12, METAL)
    elif m == "sedan":
        B(0, 0.726, e - 0.017, w - 0.294, 0.574, 0.073, 0x47372C)
        B(0, 0.975, e - 0.14, w - 0.25, 0.054, 0.33, 0x64503E, LEATHER)
        for i in (-1, 1):
            R((i * 0.464, 0.995, e - 0.113), (i * 0.464, 1.014, e - 0.113), 0.096, SEAL, 16)


def dome_position(model):
    front, rear, roof = cabin(model)
    rake, back = PROFILE[model][:2]
    return 0, roof - 0.092, min(front + rake + 0.28, (front + rake + rear - back) * 0.5)


def dome_lamp(on):
    g = Geo()
    g.chamfer(0, 0.029, 0, 0.225, 0.054, 0.128, 0.014, SEAL)
    g.chamfer(-0.019, 0, 0, 0.162, 0.016, 0.098, 0.006, 0xFFE0A2 if on else 0x99978B, 252 if on else 255)
    g.box(0.081, 0, 0, 0.029, 0.017, 0.064, 0x494544)
    g.box(0.081, -0.009, -0.014 if on else 0.014, 0.016, 0.003, 0.008, IVORY)
    return g


def mirror_position(m):
    # Intersect a ray above the driver's line of sight with the sloping windshield.
    rake, _, waist, _ = PROFILE[m]
    front, _, roof = cabin(m)
    x, sy, sz = SLOTS[m]["seat_0"]
    eye = sy + 0.873
    slope = rake / (roof - 0.049 - waist)
    distance = (sz + 0.096 - front - 0.066 - (eye - waist) * slope) / (1.0 + 0.31 * slope)
    return x + 0.45 * distance, eye + 0.31 * distance, sz + 0.096 - distance, min(1.0, distance * 2.12)


def centre_mirror(m):
    g = Geo()
    size = mirror_position(m)[3]
    g.chamfer(0, 0, 0, 0.318 * size, 0.103 * size, 0.026, 0.007 * size, BLACK)
    g.rod((0, 0.056, -0.05), (0, 0.035 * size, 0), 0.008, BLACK)
    g.box(0, 0, 0.014, 0.278 * size, 0.079 * size, 0.006, 0x7E9EAD, 235)
    return g


def dashboard(g, m):
    f, _, _roof = cabin(m)
    dx = MODELS[m][1] / 2
    y = PROFILE[m][2]
    B, C, R = g.box, g.chamfer, g.rod
    C(0, y - 0.159, f + 0.148, dx * 2 - 0.20, 0.274, 0.363, 0.053, 0x332E2A, LEATHER)
    C(0, y - 0.016, f + 0.151, dx * 2 - 0.177, 0.067, 0.381, 0.023, 0x494239, LEATHER)
    B(0, y - 0.12, f + 0.331, dx * 2 - 0.27, 0.035, 0.02, 0x98613D, 242)
    B(0.405, y - 0.175, f + 0.335, 0.577, 0.165, 0.022, BLACK)
    B(0.405, y - 0.175, f + 0.349, 0.552, 0.145, 0.013, 0x50483F, LEATHER)
    B(0.405, y - 0.14, f + 0.36, 0.092, 0.021, 0.018, SILVER, METAL)
    for x in (-dx + 0.19, 0, dx - 0.19):
        B(x, y - 0.064, f + 0.34, 0.145, 0.084, 0.015, SEAL)
        for j in range(4):
            B(x, y - 0.092 + j * 0.019, f + 0.352, 0.128, 0.008, 0.018, IRON)
    B(0, y - 0.225, f + 0.253, 0.274, 0.315, 0.29, BLACK)
    B(0, y - 0.145, f + 0.404, 0.254, 0.081, 0.015, IRON)
    B(0, y - 0.144, f + 0.417, 0.167, 0.037, 0.018, SEAL)
    for i in (-1, 1):
        R((i * 0.106, y - 0.141, f + 0.403), (i * 0.106, y - 0.141, f + 0.437), 0.017, SILVER, 10, METAL)
    for j in (-1, 0, 1):
        R((j * 0.078, y - 0.24, f + 0.398), (j * 0.078, y - 0.24, f + 0.434), 0.032, IRON, 12, METAL)
        B(0.078 * j, y - 0.223, f + 0.438, 0.004, 0.014, 0.007, GOLD, 250)
    C(-0.43, y + 0.014, f + 0.222, 0.442, 0.198, 0.183, 0.036, 0x292728)
    for x in (-0.516, -0.344):
        R((x, y + 0.025, f + 0.30), (x, y + 0.025, f + 0.335), 0.081, SILVER, 24, METAL)
        R((x, y + 0.025, f + 0.335), (x, y + 0.025, f + 0.339), 0.074, 0x0C1318, 24)
        for j in range(31):
            t = -2.25 + j * 0.15
            a = 0.052 if j % 3 == 0 else 0.061
            R(
                (x + a * sin(t), y + 0.025 + a * cos(t), f + 0.341),
                (x + 0.068 * sin(t), y + 0.025 + 0.068 * cos(t), f + 0.341),
                0.0015 if j % 3 else 0.0024,
                0xF2E3BA if j < 26 else ORANGE,
                4,
                250,
            )
        g.lettering("KM" if x < -0.43 else "RPM", x, y - 0.009, f + 0.342, 0.0025, IVORY, tag=250)
        steps = 5 if x < -0.43 else 7
        for j in range(steps + 1):
            t = -2.25 + j * 4.5 / steps
            label = str(j * 40 if x < -0.43 else j)
            g.lettering(
                label, x + 0.042 * sin(t), y + 0.025 + 0.042 * cos(t), f + 0.342, 0.0018, IVORY, tag=250
            )
    for i in range(3):
        B(-0.55 + i * 0.123, y - 0.416, f + 0.292, 0.073, 0.126, 0.041, BLACK)
        for j in range(3):
            B(-0.55 + i * 0.123, y - 0.455 + j * 0.038, f + 0.315, 0.064, 0.011, 0.009, IRON)
    R((-0.43, y - 0.163, f + 0.216), (-0.43, y - 0.121, f + 0.487), 0.049, IRON)
    C(0, y - 0.463, f + 0.863, 0.231, 0.204, 0.755, 0.045, 0x302D29)
    R((0, y - 0.372, f + 0.808), (0, y - 0.305, f + 0.79), 0.084, BLACK, 10, 255, 0.039)
    R((0, y - 0.312, f + 0.79), (0, y - 0.174, f + 0.733), 0.014, SILVER, 8, METAL)
    C(0, y - 0.171, f + 0.733, 0.071, 0.072, 0.078, 0.026, 0x4A2F1D, 242)


def parking_base():
    g = Geo()
    g.chamfer(0, -0.061, -0.09, 0.099, 0.096, 0.299, 0.014, IRON)
    g.chamfer(0, -0.017, -0.087, 0.074, 0.016, 0.264, 0.006, SEAL)
    g.rod((-0.046, 0, 0), (0.046, 0, 0), 0.031, BLACK, 12)
    g.rod((-0.048, 0, 0), (0.048, 0, 0), 0.013, SILVER, 10, METAL)
    return g


def parking_handle():
    g = Geo()
    g.rod((0, 0, 0), (0, 0, -0.17), 0.019, IRON, 12, METAL)
    g.rod((0, 0, -0.14), (0, 0, -0.29), 0.028, 0x302924, 14, LEATHER)
    for depth in (0.142, 0.285):
        g.rod((0, 0, -depth), (0, 0, -depth - 0.009), 0.029, SILVER, 14, METAL)
    g.rod((0, 0, -0.292), (0, 0, -0.315), 0.016, ORANGE, 12)
    g.box(0, 0.028, -0.212, 0.003, 0.002, 0.118, 0xCD9761)
    return g


def steering(sport=False):
    g = Geo()
    n = 28

    def at(i):
        return (0.173 * sin(i * 2 * pi / n), 0.173 * cos(i * 2 * pi / n), 0)

    for i in range(n):
        g.rod(at(i), at(i + 1), 0.015, (0x20222B if sport else 0x342B24), 6, LEATHER)
    for x, y in ((-0.164, 0.019), (0.164, 0.019), (0, -0.166)):
        g.rod((0, 0, 0.011), (x, y, 0), 0.021, IRON, 6, METAL, 0.016)
    g.chamfer(0, 0, 0.022, 0.126, 0.068, 0.054, 0.021, BLACK)
    if sport:
        g.box(0, 0.172, 0.002, 0.018, 0.03, 0.031, 0xDC4725)
    g.lettering("GT" if sport else "D", 0, 0, 0.05, 0.008, IVORY)
    return g


def chassis(m, detail=True):
    if m == "bike":
        from .sport import panel

        return panel("frame", model=m)
    if m in ("sport", "poyraz"):
        from .sport import panel

        return panel("shell", "splitter", "cockpit", model=m) if detail else panel("shell", model=m)
    g = Geo()
    if m == "truck":
        haul.tractor(g, detail)
        return g
    B, R = g.box, g.rod
    _, w, l, *_ = MODELS[m]
    f, e, _ = cabin(m)
    _, _, y, _span = PROFILE[m]
    x = w / 2
    h = l / 2
    B(0, 0.355, 0, w - 0.535, 0.133, l - 0.145, BLACK)
    B(0, 0.418, (f + e) / 2, w - 0.389, 0.034, e - f, 0x483F36, LEATHER)
    B(0, 0.682, f + 0.008, w - 0.21, 0.614, 0.072, IRON)
    for i in (-1, 1):
        for j in (-1, 1):
            arch(g, m, i, j, detail)
        B(i * (x - 0.112), 0.351, 0, 0.206, 0.122, -f * 2, PAINT[m], PAINTED)
        B(i * (x - 0.018), 0.353, 0, 0.041, 0.067, -f * 2 - 0.043, SEAL)
        B(i * (x - 0.013), 0.362, 0, 0.044, 0.012, -f * 2, CHROME, METAL)
        B(i * 0.455, 0.29, 0, 0.098, 0.086, l - 0.341, IRON)
        R((i * 0.377, 0.28, -h + 0.797), (i * 0.52, 0.259, h - 0.255), 0.039, IRON, 8, METAL)
        if not detail:
            continue
        # Inner fenders, mounting towers and the hood stops.
        u = i * (x - 0.206)
        B(u, 0.602, (f - h) * 0.5, 0.12, 0.348, h + f - 0.159, IRON)
        R((u, 0.778, -h + 0.546), (u, 0.868, -h + 0.546), 0.102, IRON, 12)
        R((u, 0.868, -h + 0.546), (u, 0.889, -h + 0.546), 0.054, SILVER, 10, METAL)
        R((u, 0.888, -h + 0.546), (u, 0.908, -h + 0.546), 0.019, BLACK, 6)
        B(i * (x - 0.079), y - 0.047, (f - h) * 0.5, 0.081, 0.066, h + f - 0.134, SEAL)
        B(i * 0.346, 0.449, -h + 0.773, 0.12, 0.093, 0.429, IRON)
        if m in ("pickup", "van", "truck"):
            B(i * (x + 0.039), 0.278, 0, 0.178, 0.063, -f * 2 - 0.09, IRON, METAL)
            for j in (-0.054, 0, 0.054):
                B(i * (x + 0.039) + j, 0.312, 0, 0.02, 0.009, -f * 2 - 0.109, BLACK)
    B(0.54, 0.602, -h + 0.812, 0.374, 0.046, 0.264, SEAL)
    B(-0.555, 0.730, -h + 0.829, 0.187, 0.213, 0.21, 0xB9B391)
    R((-0.554, 0.83, -h + 0.83), (-0.554, 0.879, -h + 0.83), 0.044, GOLD, 10)
    g.cable(
        [(-0.555, 0.798, -h + 0.795), (-0.442, 0.721, -h + 0.601), (-0.446, 0.524, -h + 0.429)], 0.019, BLACK
    )
    fascia(g, m)
    upper(g, m)
    if detail:
        dashboard(g, m)
        fittings(g, m)
    return g


def fittings(g, m):
    # Locks, suspension, cowl louvers and trims are only resolved up close.
    _, w, l, *_ = MODELS[m]
    x, h = w / 2, l / 2
    f, e, _ = cabin(m)
    _, _, waist, span = PROFILE[m]
    B, C, R = g.box, g.chamfer, g.rod
    for i in (-1, 1):
        for j in (-1, 1):
            z = j * l * 0.315
            R((i * (x - 0.169), 0.366, z), (i * (x - 0.237), 0.663, z), 0.023, SILVER, 8, METAL)
            for k in range(4):
                r = 0.405 + k * 0.052
                R((i * (x - 0.204), r, z), (i * (x - 0.204), r + 0.016, z), 0.069, IRON, 8)
        # Door jambs, kick plates and rubber threshold. The upper side remains open.
        for slot in range(1 if m == "pickup" else 2):
            z = f + span * slot
            B(i * (x - 0.091), 0.41, z + span * 0.5, 0.122, 0.022, span - 0.047, SEAL)
            B(i * (x - 0.096), 0.426, z + span * 0.5, 0.082, 0.009, span - 0.089, SILVER, METAL)
            B(i * (x - 0.065), 0.707, z, 0.067, 0.563, 0.023, SEAL)
            for y in (0.52, 0.849):
                B(i * (x - 0.052), y, z, 0.045, 0.079, 0.062, IRON, METAL)
            R(
                (i * (x - 0.14), 0.782, z + span - 0.021),
                (i * (x - 0.087), 0.782, z + span - 0.021),
                0.015,
                CHROME,
                6,
                METAL,
            )
        # Upright cylinder and stone guards at the back of the wheel wells.
        B(i * (x - 0.091), 0.294, l * 0.315 + 0.443, 0.222, 0.244, 0.032, BLACK)
        B(i * (x - 0.091), 0.384, l * 0.315 + 0.465, 0.215, 0.036, 0.011, SILVER, METAL)
        B(i * (x - 0.108), waist - 0.038, -h + 0.261, 0.059, 0.03, 0.105, IRON)
        for j in range(5):
            B(i * (x - 0.114), waist + 0.001, f - 0.148 - j * 0.039, 0.049, 0.009, 0.018, BLACK)
        B(i * (x - 0.062), waist - 0.172, f + 0.036, 0.061, 0.046, 0.048, SILVER, METAL)
        if m in HATCH:
            C(i * (x - 0.241), 0.586, h * 0.63, 0.224, 0.384, 0.978, 0.072, 0x443F35, LEATHER)
            B(i * (x - 0.101), 0.875, e - 0.168, 0.102, 0.068, 0.197, IRON)
        if m == "pickup":
            for j in range(4):
                B(i * (x - 0.074), waist + 0.029, e + 0.234 + j * 0.523, 0.09, 0.037, 0.104, IRON)
    # Fuel flap belongs on the right rear quarter, clear of the wheel arch.
    z = h - 0.414
    R((x - 0.003, 0.784, z), (x + 0.009, 0.784, z), 0.086, SEAL, 16)
    R((x + 0.01, 0.784, z), (x + 0.016, 0.784, z), 0.077, PAINT[m], 16, PAINTED)
    B(x + 0.02, 0.784, z + 0.039, 0.009, 0.036, 0.01, SILVER, METAL)
    if m in HATCH:
        B(0, 0.455, h - 0.345, w - 0.53, 0.063, 0.54, 0x463F36, LEATHER)
        B(0, 0.493, h - 0.18, w - 0.61, 0.019, 0.12, IRON)
        for j in range(-5, 6):
            B(j * 0.105, 0.505, h - 0.182, 0.041, 0.008, 0.107, BLACK)


def door(g, m, s):
    i = -1 if int(s[-1]) % 2 == 0 else 1
    first = s[-1] in "01"
    rake, _, waist, span = PROFILE[m]
    y = waist - 0.413
    top = cabin(m)[2] - 0.461
    paint = PAINT[m]
    B, C, R = g.box, g.chamfer, g.rod
    stamped_side(g, m, i, 0, 0, 0.009, span - 0.009, y)
    end = span - 0.032

    def at(z, t):
        return (i * (-0.045 - 0.082 * t), y + (top - y) * t, z)

    v0, v1 = at(0.048 if first else 0.026, 0), at(end, 0)
    v2, v3 = at(end - (0.09 if not first and m == "sedan" else 0), 1), at(rake + 0.044 if first else 0.026, 1)
    g.face([v0, v1, v2, v3][::-i], GLASS, PANE)
    for a, b in ((v0, v1), (v1, v2), (v2, v3), (v3, v0)):
        R(a, b, 0.026, SEAL, 8)
        R((a[0] + i * 0.018, a[1], a[2]), (b[0] + i * 0.018, b[1], b[2]), 0.013, CHROME, 6, METAL)
    if first:
        R(at(0.112, 0), (i * 0.144, y + 0.102, 0.104), 0.021, BLACK, 6)
        C(i * 0.196, y + 0.119, 0.126, 0.204, 0.127, 0.107, 0.039, paint, PAINTED)
        B(i * 0.196, y + 0.119, 0.181, 0.185, 0.109, 0.012, SEAL)
        B(i * 0.196, y + 0.119, 0.189, 0.169, 0.092, 0.009, 0x91B7C1, 234)
    B(i * 0.031, y - 0.146, span - 0.208, 0.017, 0.059, 0.212, SEAL)
    C(i * 0.058, y - 0.143, span - 0.207, 0.034, 0.026, 0.189, 0.009, CHROME, METAL)
    for z in (span - 0.295, span - 0.123):
        B(i * 0.043, y - 0.149, z, 0.056, 0.04, 0.025, CHROME, METAL)
    R((i * 0.027, y - 0.209, span - 0.2), (i * 0.041, y - 0.209, span - 0.2), 0.019, SILVER, 8, METAL)
    B(i * 0.042, y - 0.209, span - 0.2, 0.006, 0.019, 0.005, BLACK)
    R((i * -0.061, y - 0.019, span - 0.102), (i * -0.061, y + 0.049, span - 0.102), 0.009, SEAL, 6)
    # Moulded inner card, pocket, pull and window crank.
    C(-i * 0.084, y * 0.48, span * 0.5, 0.052, y * 0.842, span - 0.12, 0.022, 0x473B30, LEATHER)
    B(-i * 0.113, y * 0.71, span * 0.5, 0.013, 0.026, span - 0.167, 0xAC8259, 242)
    C(-i * 0.139, y * 0.48, span * 0.56, 0.082, 0.065, 0.42, 0.024, BLACK)
    B(-i * 0.132, y * 0.2, span * 0.58, 0.061, 0.096, 0.481, 0x302820)
    R((-i * 0.115, y * 0.49, 0.212), (-i * 0.14, y * 0.561, 0.145), 0.012, CHROME, 6, METAL)
    R((-i * 0.14, y * 0.561, 0.145), (-i * 0.175, y * 0.561, 0.145), 0.019, SEAL, 8)
    for yy in (0.121, y - 0.132):
        R((0, yy - 0.043, 0.014), (0, yy + 0.043, 0.014), 0.024, IRON, 8, METAL)


def glass(g, m, front):
    _, w, *_ = MODELS[m]
    rake, back, y, _ = PROFILE[m]
    rise = cabin(m)[2] - 0.049 - y
    u = w / 2 - 0.082
    v = w / 2 - 0.159
    dz = rake if front else -back
    points = [(-u, 0, 0), (u, 0, 0), (v, rise, dz), (-v, rise, dz)]
    g.face(points[::-1] if front else points, GLASS, 226 if front else PANE)
    for a, b in zip(points, points[1:] + points[:1]):
        g.rod(a, b, 0.022, SEAL, 8)
    if not front and m == "pickup":
        for x in (-0.241, 0.241):
            g.rod((x, 0, 0), (x, rise, dz), 0.013, SEAL, 6)


def lid(g, m, front):
    _, w, l, *_ = MODELS[m]
    a, b, roof = cabin(m)
    _, back, y, _ = PROFILE[m]
    x = w / 2
    paint = PAINT[m]
    B, C, R = g.box, g.chamfer, g.rod
    if not front and m == "truck":
        C(0, 0, 0.36, 1.353, 0.08, 0.73, 0.023, paint, PAINTED)
        B(0, -0.019, 0.724, 0.191, 0.064, 0.043, BLACK)
        return
    if front or m in ("sedan", "sport", "poyraz"):
        d = (l * 0.5 + a if front else l * 0.5 - b) - 0.027

        # A shallow stamped crown, two creases and the return under the skin.
        def section(t):
            z = (-1 if front else 1) * (0.012 + d * t)
            o = x - 0.137 - 0.014 * t * t
            r = 0.023 - (0.034 if front else 0.009) * t * t
            line = [
                (-o, -0.061),
                (-o, -0.017),
                (-o + 0.053, r - 0.018),
                (-o * 0.72, r - 0.015),
                (-o * 0.65, r),
                (0, r + 0.008),
                (o * 0.65, r),
                (o * 0.72, r - 0.015),
                (o - 0.053, r - 0.018),
                (o, -0.017),
                (o, -0.061),
            ]
            return [(u, v, z) for u, v in line][:: 1 if front else -1]

        for i in range(4):
            g.bridge(section(i / 4), section((i + 1) / 4), paint, PAINTED, False)
        for t, sign in ((0, -1), (1, 1)):
            contour = section(t)
            # Close the shallow creases as strips instead of a concave triangle fan.
            for a, b in pairwise(contour[1:-1]):
                g.face([a, b, (b[0], -0.061, b[2]), (a[0], -0.061, a[2])][::sign], paint, PAINTED)
        if front:
            for i in (-1, 1):
                for j in range(7):
                    B(i * (0.149 + 0.041 * j), 0.032, -0.155, 0.024, 0.011, 0.116, SEAL)
                R((i * 0.616, -0.067, -0.136), (i * 0.098, -0.067, -d + 0.101), 0.021, IRON, 6)
            B(0, -0.084, -d + 0.12, 0.103, 0.046, 0.049, IRON)
        else:
            B(0, -0.018, d + 0.012, w - 0.287, 0.037, 0.036, CHROME, METAL)
        return
    # A pickup rolls down about its bottom hinge, a hatch swings up from the roof.
    height = y - 0.552
    center = height / 2 if m == "pickup" else (y + 0.552) / 2 - (roof - 0.05)
    z = 0 if m == "pickup" else back
    C(0, center, z, w - 0.465, height, 0.105, 0.034, paint, PAINTED)
    B(0, center, z + 0.056, w - 0.566, height - 0.156, 0.017, 0x303332)
    B(0, center - 0.014, z + 0.068, w - 0.598, height - 0.213, 0.017, paint, PAINTED)
    g.lettering(
        {"wagon": "SAHIL", "van": "ATLAS", "pickup": "TOROS"}[m], 0, center - 0.014, z + 0.08, 0.022, IVORY
    )
    B(0, center + height * 0.352, z + 0.067, 0.246, 0.071, 0.044, BLACK)
    B(0, center + height * 0.362, z + 0.093, 0.214, 0.025, 0.022, CHROME, METAL)
    for i in (-1, 1):
        if m in HATCH:
            R(
                (i * (x - 0.21), center + height * 0.5, z),
                (i * (x - 0.235), 0.004, 0),
                0.038,
                paint,
                8,
                PAINTED,
            )
            B(i * (x - 0.142), center + height * 0.5, z, 0.164, 0.067, 0.102, paint, PAINTED)
        else:
            B(i * 0.533, 0.011, 0, 0.149, 0.052, 0.125, IRON)
    if m in HATCH:
        B(0, 0.008, 0, w - 0.399, 0.074, 0.101, paint, PAINTED)
        B(0, -0.022, 0.053, 0.327, 0.036, 0.018, 0xB01F16, 244)


def wheel(g, m, s):
    i = -1 if int(s[-1]) % 2 == 0 else 1
    count = 28
    # Revolve the cross section, including the shoulder, sidewall and rim lips.
    profile = [
        (-0.107, 0.205),
        (-0.124, 0.278),
        (-0.098, 0.345),
        (-0.077, 0.36),
        (-0.033, 0.36),
        (-0.029, 0.353),
        (-0.023, 0.36),
        (0.023, 0.36),
        (0.029, 0.353),
        (0.033, 0.36),
        (0.078, 0.36),
        (0.103, 0.347),
        (0.123, 0.314),
        (0.128, 0.268),
        (0.122, 0.244),
        (0.119, 0.222),
        (0.131, 0.217),
        (0.129, 0.198),
        (0.102, 0.189),
        (0.093, 0.137),
    ]

    def ring(x, r):
        return [(i * x, r * cos(k * 2 * pi / count), r * sin(k * 2 * pi / count)) for k in range(count)][::i]

    rings = [ring(x, r) for x, r in profile]
    for k, (a, b) in enumerate(pairwise(rings)):
        if k < 15:
            c = 0x171A1D if k in (4, 5, 7, 8, 13) else 0x2C2C2C if k < 11 else 0x242526
            g.bridge(a, b, c, TYRE, False)
        else:
            g.bridge(a, b, (SILVER, CHROME, IRON, SEAL)[k - 15], METAL, False)
    g.face(rings[0][::-1], IRON)
    g.face(rings[-1], 0x0F1418)

    def disc(x, x1, r, c, n=16):
        g.rod((i * x, 0, 0), (i * x1, 0, 0), r, c, n, METAL)

    disc(0.083, 0.123, 0.105, IRON)
    disc(0.124, 0.137, 0.071, CHROME)
    disc(0.133, 0.149, 0.044, SEAL)
    disc(0.147, 0.153, 0.025, SILVER, 10)
    spokes = {"poyraz": 7, "sport": 5, "truck": 10, "pickup": 6, "sedan": 8, "wagon": 10, "van": 12}[m]
    for k in range(spokes):
        a = k * 2 * pi / spokes

        def point(r, angle, a=a):
            return (r * cos(a + angle), r * sin(a + angle))

        pts = [point(0.087, -0.21), point(0.193, -0.095), point(0.193, 0.095), point(0.087, 0.21)]
        g.bridge(
            [(i * 0.10, y, z) for y, z in pts][::i],
            [(i * 0.122, y, z) for y, z in pts][::i],
            CHROME if m != "pickup" else 0x848680,
            METAL,
        )
    for k in range(5):
        t = k * 2 * pi / 5
        y, z = 0.084 * cos(t), 0.084 * sin(t)
        g.rod((i * 0.119, y, z), (i * 0.14, y, z), 0.012, CHROME, 6, METAL)


def scale(g, factor):
    for j in range(len(g.v)):
        g.v[j] *= factor


def road_wheel(m, s):
    """Silhouette and hub at a distance, with no sub-pixel spoke or lug geometry."""
    g = Geo()
    side = -1 if int(s[-1]) % 2 == 0 else 1
    g.rod((-0.108, 0, 0), (0.108, 0, 0), 0.36, RUBBER, 16, TYRE)
    g.rod((side * 0.108, 0, 0), (side * 0.128, 0, 0), 0.212, SILVER, 12, METAL)
    g.rod((side * 0.128, 0, 0), (side * 0.139, 0, 0), 0.148, IRON, 10, METAL)
    g.rod((side * 0.139, 0, 0), (side * 0.146, 0, 0), 0.072, SILVER, 8, METAL)
    if m == "truck":
        scale(g, 0.49 / 0.36)
    return g


def engine(g, cylinders):
    B, C, R = g.box, g.chamfer, g.rod
    C(0, -0.220, 0, 0.382, 0.119, 0.534, 0.046, 0x2E3333, METAL)
    C(0, -0.055, 0, 0.456, 0.32, 0.612, 0.046, 0x595D60, METAL)
    C(0, 0.111, 0, 0.487, 0.09, 0.648, 0.024, SILVER, METAL)
    C(0, 0.193, 0, 0.371, 0.11, 0.609, 0.033, 0xAA3820, PAINTED)
    for side in (-1, 1):
        for j in range(-2, 3):
            R((side * 0.204, 0.132, 0.128 * j), (side * 0.204, 0.169, 0.128 * j), 0.012, IRON, 6, METAL)
        for j in (1, 2):
            B(0.058 * j * side, 0.249, 0, 0.019, 0.015, 0.551, CHROME, METAL)
        count = cylinders // 2
        g.rod((side * 0.165, 0.135, -0.309), (side * 0.165, 0.135, 0.312), 0.082, IRON, 8, METAL)
        for j in range(count):
            z = -0.238 + j * 0.476 / (count - 1)
            R((side * 0.115, 0.177, z), (side * 0.198, 0.246, z), 0.027, 0xCC6F2E, 8, METAL)
            R((side * 0.198, 0.246, z), (side * 0.211, 0.261, z), 0.021, SILVER, 8, METAL)
            g.cable(
                [
                    (side * 0.203, 0.064, z),
                    (side * 0.291, 0.044, z),
                    (side * 0.334, -0.031, z + 0.035),
                    (side * 0.297, -0.174, 0.15 + z * 0.38),
                ],
                0.032,
                0x987A61 if side < 0 else SILVER,
                8,
                METAL,
            )
            g.cable(
                [
                    (side * 0.056, 0.258, z),
                    (side * 0.077, 0.28, z + 0.013),
                    (side * 0.188, 0.261, 0.028 + z * 0.617),
                    (side * 0.246, 0.135, 0.115),
                ],
                0.009,
                BLACK,
            )
        R((side * 0.303, -0.155, 0.005), (side * 0.303, -0.155, 0.328), 0.047, IRON, 10, METAL)
    for x, y, r in ((0, -0.118, 0.094), (-0.184, 0.043, 0.062), (0.104, 0.101, 0.048)):
        R((x, y, -0.301), (x, y, -0.351), r, SEAL, 16)
        R((x, y, -0.352), (x, y, -0.36), r * 0.75, SILVER, 12, METAL)
        R((x, y, -0.357), (x, y, -0.371), 0.016, IRON, 6)
    g.cable(
        [
            (-0.067, -0.192, -0.347),
            (-0.24, 0.0, -0.347),
            (-0.202, 0.101, -0.347),
            (0.107, 0.149, -0.347),
            (0.152, 0.101, -0.347),
            (0.089, -0.158, -0.347),
        ],
        0.013,
        RUBBER,
    )
    R((0, 0.236, 0.242), (0, 0.294, 0.242), 0.048, BLACK, 10)
    B(0, 0.296, 0.242, 0.059, 0.008, 0.014, GOLD)
    B(0, 0.162, -0.319, 0.186, 0.091, 0.015, BLACK)
    accent = {4: 0x298CA5, 8: 0xD0B242, 12: 0xB34A27, 16: 0x752E25}[cylinders]
    B(0, 0.2495, 0, 0.078, 0.005, 0.378, accent)
    g.lettering("V" + str(cylinders), 0, 0.162, -0.33, 0.012, IVORY, True)


def accessory(g, k):
    B, C, R = g.box, g.chamfer, g.rod
    if k == "radiator":
        B(0, 0, 0, 0.806, 0.432, 0.062, SEAL)
        for j in range(-14, 15):
            B(j * 0.026, 0, 0, 0.009, 0.422, 0.071, IRON, METAL)
        for j in range(-5, 6):
            B(0, j * 0.036, 0, 0.761, 0.008, 0.076, SILVER, METAL)
        for i in (-1, 1):
            C(0, i * 0.234, 0, 0.867, 0.064, 0.106, 0.019, 0x383B39)
            B(i * 0.415, 0, 0, 0.032, 0.452, 0.094, SILVER, METAL)
            R((i * 0.372, i * 0.176, 0), (i * 0.452, i * 0.176, 0.092), 0.028, RUBBER)
        R((-0.232, 0.252, 0), (-0.232, 0.285, 0), 0.036, IRON)
        R((-0.232, 0.285, 0), (-0.232, 0.301, 0), 0.046, GOLD, 10)
    elif k == "battery":
        C(0, -0.004, 0, 0.324, 0.248, 0.227, 0.018, BLACK)
        B(0, 0.108, 0, 0.334, 0.054, 0.242, 0xD0A036)
        B(0, 0.143, 0, 0.314, 0.023, 0.218, SEAL)
        for i in (-1, 1):
            R((0.112 * i, 0.151, -0.025), (0.112 * i, 0.186, -0.025), 0.023, SILVER, 10, METAL)
            B(0.112 * i, 0.156, 0.042, 0.057, 0.014, 0.044, ORANGE if i > 0 else 0x44779C)
            B(0.112 * i, 0.164, 0.042, 0.035, 0.004, 0.006, IVORY)
            B(0, -0.007, 0.116 * i, 0.246, 0.111, 0.011, IVORY)
            g.lettering("12V", 0, -0.007, 0.123 * i, 0.015, SEAL, i < 0)
        B(0.112, 0.164, 0.042, 0.006, 0.004, 0.034, IVORY)
        for j in range(6):
            R((0, 0.151, -0.083 + j * 0.033), (0, 0.163, -0.083 + j * 0.033), 0.013, IRON, 8)
    else:
        color = {"diesel": 0xE1AF28, "oil": 0x334253, "coolant": 0x368697}.get(k, 0x497C46)
        C(0, -0.017, 0, 0.386, 0.47, 0.228, 0.054, color)
        C(0, -0.226, 0, 0.39, 0.049, 0.232, 0.017, color)
        for z in (-0.042, 0.042):
            g.cable(
                [
                    (-0.151, 0.164, z),
                    (-0.151, 0.278, z),
                    (-0.115, 0.315, z),
                    (0.012, 0.315, z),
                    (0.072, 0.185, z),
                ],
                0.028,
                color,
                8,
            )
        R((0.122, 0.207, 0), (0.122, 0.258, 0), 0.049, color, 12)
        R((0.122, 0.258, 0), (0.122, 0.298, 0), 0.056, SEAL, 12)
        for i in (-1, 1):
            B(0, 0, i * 0.115, 0.258, 0.181, 0.008, IVORY)
            B(0, 0.068, i * 0.121, 0.258, 0.037, 0.008, BLACK)
            B(0, -0.067, i * 0.121, 0.258, 0.019, 0.008, BLACK)
            g.lettering("D" if k == "diesel" else "L", 0, -0.005, i * 0.122, 0.016, SEAL, i < 0)
            for j in (-1, 1):
                g.cable(
                    [(j * 0.147, -0.158, i * 0.099), (j * 0.08, -0.097, i * 0.111), (0, -0.096, i * 0.111)],
                    0.01,
                    color,
                    5,
                )


def lamp(g, m, s):
    i = -1 if s == "lamp_0" else 1
    B, C, R = g.box, g.chamfer, g.rod
    C(0, 0, -0.029, 0.451, 0.287, 0.152, 0.034, BLACK)
    C(0, 0, -0.097, 0.432, 0.252, 0.052, 0.014, CHROME, METAL)
    B(0, 0, -0.123, 0.415, 0.233, 0.009, SEAL)
    if m in ("sedan", "pickup"):
        for x in (-0.102, 0.102):
            R((x, 0, -0.121), (x, 0, -0.145), 0.101, CHROME, 20, METAL)
            R((x, 0, -0.145), (x, 0, -0.151), 0.092, 0x55534B, 20, METAL)
            R((x, 0, -0.151), (x, 0, -0.168), 0.083, 0xCCCDBA, 20, 245, 0.068)
            for j in (-2, -1, 0, 1, 2):
                B(x + 0.024 * j, 0, -0.169, 0.004, 0.123 - abs(j) * 0.023, 0.004, 0x959D94, 245)
    else:
        C(-i * 0.045, 0, -0.133, 0.302, 0.18, 0.06, 0.016, 0xCCD3CB, 245)
        B(i * 0.151, 0, -0.143, 0.075, 0.18, 0.04, 0xEA8B21)
        for j in range(-5, 6):
            B(-i * 0.045 + j * 0.024, 0, -0.164, 0.004, 0.162, 0.004, 0xA3A49A, 245)


def seat(g, m):
    cloth = {
        "poyraz": 0x171F26,
        "sport": 0x282730,
        "truck": 0x445965,
        "sedan": 0x865D45,
        "pickup": 0x504A3A,
        "van": 0x685144,
        "wagon": 0x416066,
    }[m]
    C, B, R = g.chamfer, g.box, g.rod
    C(0, 0.108, 0, 0.464, 0.168, 0.473, 0.044, 0x382E25, LEATHER)
    C(0, 0.201, -0.02, 0.467, 0.113, 0.465, 0.037, cloth, LEATHER)
    C(0, 0.464, 0.204, 0.471, 0.506, 0.131, 0.044, cloth, LEATHER)
    for i in (-1, 1):
        B(i * 0.184, 0.033, 0, 0.038, 0.066, 0.457, IRON, METAL)
        C(i * 0.201, 0.463, 0.143, 0.079, 0.491, 0.128, 0.031, cloth, LEATHER)
        R((i * 0.086, 0.694, 0.208), (i * 0.086, 0.779, 0.208), 0.009, CHROME, 6, METAL)
        C(i * 0.213, 0.223, -0.027, 0.074, 0.111, 0.406, 0.022, cloth, LEATHER)
    C(0, 0.842, 0.213, 0.312, 0.156, 0.117, 0.042, cloth, LEATHER)
    for j in range(5):
        B(0, 0.316 + j * 0.08, 0.133, 0.341, 0.007, 0.014, 0x3B3429)
        B(0, 0.257, -0.181 + j * 0.068, 0.351, 0.013, 0.006, 0x3B3429)


def component(m, s, cylinders=None, diesel=False):
    if m == "bike" and (s == "fork" or s in SLOTS[m]):
        from .sport import panel

        return panel(s, model=m)
    g = Geo()
    k = part(s)
    if m in ("sport", "poyraz") and k in ("door", "glass", "rear", "hood", "trunk", "lamp", "wheel", "seat"):
        from .sport import panel

        if k == "wheel":
            s = f"wheel_{int(s[-1]) % 2}"
        elif k == "seat":
            s = "seat_0"
        return panel(s, model=m)
    if k == "wheel":
        wheel(g, m, s)
        if m == "truck":
            scale(g, 0.49 / 0.36)
    elif k in ("switch", "jet", "rocket", "spot", "wrench"):
        from .devices import equipment

        equipment(g, k, bool(cylinders))
    elif k in ("food", "medkit", "nitro", "pistol", "smg", "rifle", "club"):
        from .survival import equipment

        equipment(g, k)
    elif k in customs.SPRAYS or k in customs.STICKERS:
        customs.equipment(g, k)
    elif k == "sandpaper":
        g.chamfer(0, 0, 0, 0.259, 0.057, 0.163, 0.01, 0xB58657)
        g.chamfer(0, 0.035, 0, 0.247, 0.024, 0.154, 0.008, 0x6A4335, 246)
        g.box(0, 0.048, 0, 0.079, 0.004, 0.145, GOLD)
        g.box(0, 0.004, 0.084, 0.162, 0.051, 0.006, IVORY)
        g.lettering("P120", 0, 0.003, 0.089, 0.007, BLACK)
    elif k == "motor":
        engine(g, cylinders or FACTORY[m])
        if m == "poyraz" and (cylinders or FACTORY[m]) == 12:
            for side in (-1, 1):
                g.chamfer(0.29 * side, 0.185, 0, 0.103, 0.109, 0.562, 0.032, 0x143F49, METAL)
                for j in range(6):
                    z = -0.224 + 0.09 * j
                    g.rod((0.19 * side, 0.19, z), (0.295 * side, 0.238, z), 0.026, CHROME, 8, METAL)
            g.rod((0, 0.261, 0.242), (0, 0.309, 0.242), 0.045, GOLD, 12)
        if diesel:
            g.box(0, 0.295, 0, 0.31, 0.024, 0.16, GOLD)
            for side in (-1, 1):
                g.rod((0.21 * side, 0.22, -0.22), (0.21 * side, 0.22, 0.22), 0.035, GOLD, 10)
        if m in ("truck", "pickup") and (cylinders or FACTORY[m]) == 8:
            # Two cylinder banks, charge pipes and twin intake plenums.
            for side in (-1, 1):
                x = side * 0.128
                g.chamfer(
                    x, 0.283, 0.012, 0.147, 0.068, 0.49, 0.019, 0x176B79 if m == "truck" else 0xAA3820, METAL
                )
                for j in range(4):
                    g.box(x, 0.321, -0.15 + 0.105 * j, 0.122, 0.011, 0.019, SILVER, METAL)
                g.rod((side * 0.274, 0.175, -0.18), (side * 0.274, 0.175, -0.068), 0.074, IRON, 14, METAL)
                g.cable(
                    [(side * 0.274, 0.175, -0.12), (side * 0.25, 0.289, -0.19), (x, 0.292, -0.22)],
                    0.027,
                    SILVER,
                    9,
                    METAL,
                )
    elif k == "door":
        door(g, m, s)
    elif k in ("glass", "rear"):
        glass(g, m, k == "glass")
    elif k in ("hood", "trunk"):
        lid(g, m, k == "hood")
    elif k == "lamp":
        lamp(g, m, s)
    elif k == "seat":
        seat(g, m)
    else:
        accessory(g, "diesel" if diesel and k == "fuel" else k)
    return g


def support(sign, truck=False):
    """Axle stand in place of a missing wheel."""
    g = Geo()
    g.chamfer(0, 0.023, 0, 0.291, 0.045, 0.289, 0.015, BLACK)
    g.rod((0, 0.034, 0), (0, 0.194, 0), 0.138, ORANGE, 4, 255, 0.061)
    g.rod((0, 0.194, 0), (0, 0.283, 0), 0.042, IRON, 8, METAL)
    g.box(0, 0.29, 0, 0.119, 0.039, 0.139, ORANGE)
    g.rod((0, 0.19, 0), (sign * 0.137, 0.235, 0), 0.016, SEAL, 6)
    if truck:
        scale(g, 1.34)
    return g
