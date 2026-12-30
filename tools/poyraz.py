"""Poyraz V12 bodywork in game coordinates, built by tools/sport.py -- poyraz."""

from game.mesh import BLACK, IRON, SILVER

CARBON = 0x131A21
GOLD = 0xFFB538


def body(g, paint):
    box, cut, rod = g.box, g.chamfer, g.rod
    cut(0, 0.418, -2.209, 1.85, 0.448, 0.153, 0.047, paint, 254)
    cut(0, 0.339, -2.294, 1.794, 0.284, 0.049, 0.023, CARBON)
    cut(0, 0.165, -2.254, 1.952, 0.06, 0.303, 0.025, CARBON)
    cut(0, 0.545, 2.213, 1.94, 0.6, 0.145, 0.058, paint, 254)
    cut(0, 0.591, 2.292, 1.876, 0.337, 0.064, 0.03, CARBON)
    cut(0, 0.276, 2.234, 1.887, 0.232, 0.22, 0.049, CARBON)
    box(0, 0.694, 2.327, 1.76, 0.025, 0.013, 0xFF253B, 244)
    box(0, 0.48, 2.33, 0.46, 0.115, 0.019, 0xFCECC2)
    g.lettering("PZ 12", 0, 0.48, 2.343, 0.016, BLACK)
    for j in range(-4, 5):
        box(j * 0.194, 0.205, 2.304, 0.022, 0.17, 0.203, IRON)
    for j in range(-13, 14):
        box(j * 0.062, 0.331, -2.324, 0.008, 0.205, 0.01, 0x373D46)
    for s in (-1, 1):
        def line(a, b, radius, color, tag=255):
            rod((s * a[0], *a[1:]), (s * b[0], *b[1:]), radius, color, 8, tag)

        # Carbon duct surrounds and the swept body-colour intake lips.
        g.face([(s*x,y,z) for x,y,z in ((0,0.405,-2.351),(0.47,0.498,-2.348),
                (0.46,0.552,-2.29),(0,0.526,-2.289))], paint, 254)
        line((0, 0.405, -2.356), (0.48, 0.49, -2.345), 0.022, paint, 254)
        line((0.51, 0.486, -2.33), (0.748, 0.186, -2.36), 0.045, paint, 254)
        line((0.01, 0.149, -2.409), (0.948, 0.149, -2.409), 0.011, GOLD)
        for j in range(3):
            box(s * 0.745, 0.283 + j * 0.063, -2.339, 0.256, 0.018, 0.039, IRON)
            line((0.57 + j * 0.11, 0.638, 2.333), (0.635 + j * 0.11, 0.549, 2.333), 0.019, 0xFE3420, 244)
        line((0.419, 0.546, 2.296), (0.419, 0.546, 2.389), 0.103, SILVER, 247)
        line((0.419, 0.546, 2.39), (0.419, 0.546, 2.395), 0.082, BLACK)
        line((0.74, 1.347, 0.48), (0.94, 0.923, 1.835), 0.05, paint, 254)
        g.face([(s*x,y,z) for x,y,z in ((0.739,1.347,0.49),(0.938,0.912,1.845),
                (0.955,0.961,1.21),(0.79,1.237,0.645))], paint, 254)
        line((0.88, 0.825, 1.856), (1.04, 0.825, 1.856), 0.061, CARBON)
        cut(s * 0.519, 0.571, 1.69, 0.227, 0.168, 0.663, 0.035, CARBON)
        for j in range(6):
            box(s * 0.52, 0.658, 1.45 + j * 0.091, 0.177, 0.018, 0.026, IRON)
        g.cable([(s * 0.515, 0.648, 1.39), (s * 0.424, 0.722, 1.29),
                 (s * 0.357, 0.735, 1.226), (s * 0.251, 0.668, 1.158)], 0.047, SILVER, 10, 247)
        line((0.745, 0.898, 1.37), (0.745, 0.83, 2.201), 0.021, IRON)
        cut(s * 0.959, 0.172, -0.1, 0.109, 0.066, 1.99, 0.022, CARBON)
        for j in range(3):
            line((1.018, 0.411 + j * 0.106, 0.78), (1.04, 0.609 + j * 0.106, 1.013), 0.021, CARBON)
    # Front luggage tray separated from the battery and radiator.
    box(0, 0.363, -1.413, 0.685, 0.079, 0.812, CARBON)
    for x in (-0.345, 0.345):
        box(x, 0.496, -1.413, 0.022, 0.26, 0.815, CARBON)


def engine_cover(g, paint):
    # Glass centre with louvres. Wing and uprights follow the service hinge.
    box, cut = g.box, g.chamfer
    box(0, 0.012, 0.475, 0.92, 0.016, 0.83, 0x647B89, 251)
    for z in (0.04, 0.912):
        box(0, 0, z, 1.475, 0.054, 0.105, paint, 254)
    for s in (-1, 1):
        cut(s * 0.592, 0, 0.47, 0.289, 0.067, 0.918, 0.028, paint, 254)
        for j in range(8):
            box(s * 0.58, 0.036, 0.17 + j * 0.078, 0.206, 0.02, 0.038, CARBON)
        g.rod((s * 0.55, 0.031, 0.593), (s * 0.55, 0.37, 0.846), 0.035, CARBON, 6)
        box(s * 0.954, 0.39, 0.84, 0.029, 0.176, 0.345, paint, 254)
    cut(0, 0.373, 0.838, 1.912, 0.062, 0.286, 0.026, CARBON)
    box(0, 0.409, 0.968, 1.891, 0.013, 0.041, GOLD)
