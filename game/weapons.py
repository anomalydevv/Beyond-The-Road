"""Shared first-person and world meshes. The trigger hand is the local origin."""

from math import cos, sin, tau

from .mesh import BLACK, RUBBER

BLUE, EDGE, DARK, WOOD = 0x293443, 0x56616A, 0x10151A, 0x95502C
STEEL, WALNUT, OPTIC = 229, 228, 227
MUZZLE = {"pistol": 0.255, "rifle": 0.8, "smg": 0.49}


def build(g, kind):
    box, bevel, rod = g.box, g.chamfer, g.rod
    rifle = kind == "rifle"
    pistol = kind == "pistol"

    def tube(y, start, end, radius, color=BLUE, taper=None, tag=STEEL):
        rod((0, y, start), (0, y, end), radius, color, 20, tag, taper)

    def contour(sections, color, tag=STEEL):
        # Loft rounded cross sections for the grip, cheek rest and handguard.
        prev = None
        for z, y, width, height in sections:
            ring = []
            for j in range(12):
                a = tau * j / 12
                u, v = cos(a), sin(a)
                ring.append((width * u / (0.56 + 0.44 * abs(u)), y + height * v / (0.56 + 0.44 * abs(v)), z))
            if prev is None:
                g.face(ring[::-1], color, tag)
            else:
                g.bridge(prev, ring, color, tag, False)
            prev = ring
        g.face(prev, color, tag)

    def pin(x, y, z, r=0.005):
        rod((-x, y, z), (x, y, z), r, EDGE, 10, STEEL)
        rod((-x - 0.0006, y, z), (x + 0.0006, y, z), r * 0.5, DARK, 6)

    end = MUZZLE[kind]
    tube(0.014, -0.161, -end + 0.024, 0.016, BLUE, 0.012)
    tube(0.014, -end + 0.036, -end, 0.018, BLACK)
    tube(0.014, -end, -end - 0.001, 0.013, EDGE)
    tube(0.014, -end - 0.001, -end - 0.002, 0.009, 0x040506)
    # Trigger guard, curved trigger and sloped grip.
    g.cable(
        [
            (0, -0.023, 0.006),
            (0, -0.074, -0.008),
            (0, -0.075, -0.072),
            (0, -0.065, -0.083),
            (0, -0.023, -0.081),
        ],
        0.006,
        BLUE,
        8,
        STEEL,
    )
    g.cable([(0, -0.026, -0.043), (0, -0.05, -0.031), (0, -0.061, -0.037)], 0.004, EDGE, 8, STEEL)
    grip = WOOD if rifle else RUBBER
    contour(
        [
            (-0.016, -0.035, 0.016, 0.017),
            (0.011, -0.067, 0.024, 0.052),
            (0.044, -0.099, 0.026, 0.078),
            (0.072, -0.112, 0.024, 0.066),
            (0.09, -0.151, 0.018, 0.024),
        ],
        grip,
        WALNUT if rifle else 246,
    )
    for j in range(7):
        box(0, -0.081 - j * 0.014, 0.029 + j * 0.004, 0.053, 0.003, 0.052, DARK)
    bevel(0, -0.18, 0.057, 0.056, 0.014, 0.073, 0.004, BLACK)
    if pistol:
        bevel(0, -0.022, -0.074, 0.047, 0.035, 0.29, 0.006, BLACK)
        bevel(0, 0.015, -0.087, 0.05, 0.053, 0.312, 0.007, BLUE, STEEL)
        for j in range(8):
            box(0, 0.014, 0.053 - j * 0.007, 0.051, 0.039, 0.003, DARK)
        for j in range(4):
            box(0, 0.012, -0.185 - j * 0.011, 0.051, 0.032, 0.005, DARK)
        bevel(0, 0.038, -0.074, 0.031, 0.012, 0.082, 0.003, EDGE, STEEL)
        box(0.024, 0.023, -0.074, 0.004, 0.024, 0.082, EDGE, STEEL)
        box(-0.026, -0.012, 0.005, 0.01, 0.009, 0.045, EDGE, STEEL)
        for s in (-1, 1):
            box(s * 0.017, 0.049, 0.046, 0.014, 0.016, 0.022, DARK)
            rod((s * 0.017, 0.05, 0.057), (s * 0.017, 0.05, 0.058), 0.0035, 0xD6EBC5, 10)
        box(0, 0.049, -0.22, 0.008, 0.015, 0.02, DARK)
        box(0, 0.052, -0.209, 0.005, 0.006, 0.002, 0xFB8A32)
        pin(0.025, -0.021, -0.02)
        return

    bevel(0, -0.013, -0.081, 0.061, 0.071, 0.296, 0.009, BLUE, STEEL)
    tube(0.014, 0.062, -0.226, 0.029, BLACK)
    for z in (0.034, -0.048, -0.177):
        pin(0.032, -0.015, z)
    bevel(0, -0.056, -0.145, 0.058, 0.04, 0.084, 0.006, BLACK)
    depth = 0.115 if rifle else 0.247
    bevel(0, -depth * 0.5 - 0.064, -0.145, 0.049, depth, 0.069, 0.006, BLUE, STEEL)
    for j in range(3):
        box(0, -depth * 0.5 - 0.069, -0.164 + j * 0.019, 0.051, depth - 0.029, 0.008, DARK)
    box(0, -depth - 0.065, -0.145, 0.056, 0.012, 0.076, BLACK)
    for j in range(12):
        box(0, 0.047, 0.036 - j * 0.02, 0.047, 0.009, 0.012, EDGE, STEEL)
    if rifle:
        contour(
            [
                (0.04, -0.028, 0.029, 0.044),
                (0.112, -0.052, 0.025, 0.036),
                (0.167, -0.039, 0.031, 0.06),
                (0.235, -0.037, 0.037, 0.074),
                (0.324, -0.046, 0.039, 0.083),
            ],
            WOOD,
            WALNUT,
        )
        contour(
            [
                (-0.49, -0.006, 0.019, 0.019),
                (-0.455, -0.013, 0.032, 0.036),
                (-0.26, -0.015, 0.039, 0.044),
                (-0.208, -0.015, 0.034, 0.039),
            ],
            WOOD,
            WALNUT,
        )
        tube(0.014, -0.458, -0.475, 0.032)
        rod((0.02, 0.011, -0.016), (0.068, -0.018, 0.028), 0.007, EDGE, 10, STEEL)
        rod((0.065, -0.015, 0.024), (0.077, -0.023, 0.037), 0.015, BLACK, 14, STEEL)
        for z in (-0.018, -0.159):
            bevel(0, 0.069, z, 0.039, 0.046, 0.029, 0.005, BLUE, STEEL)
            tube(0.108, z + 0.013, z - 0.013, 0.029)
            pin(0.026, 0.067, z)
        # Tapered scope with mounting rings, adjustment turrets and recessed glass.
        tube(0.108, 0.05, -0.287, 0.02, DARK)
        tube(0.108, -0.182, -0.228, 0.021, BLACK, 0.041)
        tube(0.108, -0.228, -0.291, 0.041, BLACK)
        tube(0.108, 0.017, 0.046, 0.021, BLACK, 0.035)
        tube(0.108, 0.046, 0.118, 0.035, BLACK)
        for z in (0.052, 0.063, 0.074, 0.089, 0.105):
            tube(0.108, z, z + 0.004, 0.036, EDGE if z == 0.052 else BLUE)
        tube(0.108, 0.118, 0.12, 0.032, DARK)
        tube(0.108, 0.12, 0.121, 0.028, 0x184C59, tag=OPTIC)
        tube(0.108, -0.291, -0.292, 0.035, 0x183A4B, tag=OPTIC)
        for j in range(24):
            a = tau * j / 24
            box(0.035 * cos(a), 0.108 + 0.035 * sin(a), 0.092, 0.002, 0.002, 0.022, DARK)
        for j in range(4):
            rod(
                (0, 0.12 + j * 0.006, -0.09),
                (0, 0.126 + j * 0.006, -0.09),
                0.021,
                BLUE if j % 2 else DARK,
                16,
                STEEL,
            )
        pin(0.038, 0.108, -0.09, 0.016)
    else:
        for y in (-0.011, -0.083):
            rod((0, y, 0.054), (0, y, 0.31), 0.012, EDGE, 12, STEEL)
        bevel(0, -0.018, -0.295, 0.073, 0.079, 0.174, 0.01, BLACK, STEEL)
        for j in range(8):
            z = -0.229 - j * 0.019
            box(0, 0.002, z, 0.075, 0.016, 0.011, DARK)
            box(0, -0.041, z, 0.076, 0.032, 0.006, BLUE, STEEL)
        for j in range(5):
            tube(0.014, -0.395 - 0.016 * j, -0.402 - 0.016 * j, 0.024)
        for z in (0.022, -0.364):
            box(0, 0.044, z, 0.045, 0.04, 0.024, BLACK)
            for side in (-1, 1):
                box(side * 0.019, 0.072, z, 0.008, 0.032, 0.019, BLUE, STEEL)
            box(0, 0.07, z, 0.005, 0.024, 0.008, 0xE49947)
    bevel(0, -0.046, 0.324, 0.068, 0.163, 0.018, 0.006, RUBBER, 246)
