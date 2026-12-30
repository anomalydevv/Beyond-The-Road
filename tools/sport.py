"""Build the original Sirok GT in an isolated Blender session and export its game panels.

Coordinates passed to the modelling helpers are metres in game axes.
The origin of each Blender object is its hinge or service mounting point.
"""

import json
import sys
from itertools import pairwise
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from game import vehicles
from game.layout import SLOTS
from game.mesh import BLACK, GLASS, IRON, IVORY, PAINT, SILVER, Geo

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Start using blender --background --factory-startup")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
poyraz = sys.argv[-2:] == ["--", "poyraz"]
car = "poyraz" if poyraz else "sport"
paint = PAINT[car]
carbon = 0x151820
trim = 0x303842
metal = 247
clear = 251
panels = {}
materials = {}
slots = SLOTS[car]


def axes(x, y, z):
    return x, -z, y


def material(rgba):
    if rgba not in materials:
        name = "GT %02x%02x%02x / %d" % rgba
        m = materials[rgba] = bpy.data.materials.new(name)
        tag = rgba[3]
        m.diffuse_color = (*[(c / 255.0) ** 2.2 for c in rgba[:3]], 0.28 if tag in (226, 251) else 1.0)
        m.use_nodes = True
        p = next(node for node in m.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
        p.inputs["Base Color"].default_value = m.diffuse_color
        p.inputs["Metallic"].default_value = 0.76 if tag == metal else 0.39 if tag == 254 else 0.02
        p.inputs["Roughness"].default_value = 0.17 if tag in (metal, 254, 251, 226) else 0.54
        p.inputs["Alpha"].default_value = m.diffuse_color[3]
        if tag in (245, 250, 244):
            p.inputs["Emission Color"].default_value = m.diffuse_color
            p.inputs["Emission Strength"].default_value = 1.8
    return materials[rgba]


def model(name, g, bevel=0, export=True, offset=None):
    vertices = {}
    faces = []
    colors = []
    for j in range(0, len(g.v), 9):
        face = []
        for k in range(j, j + 9, 3):
            xyz = axes(*[round(v, 6) for v in g.v[k : k + 3]])
            face.append(vertices.setdefault(xyz, len(vertices)))
        if len(set(face)) == 3:
            faces.append(face)
            colors.append(tuple(g.c[j // 3 * 4 : j // 3 * 4 + 4]))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(list(vertices), [], faces)
    mesh.update()
    palette = list(dict.fromkeys(colors))
    for rgba in palette:
        mesh.materials.append(material(rgba))
    for poly, rgba in zip(mesh.polygons, colors):
        poly.material_index = palette.index(rgba)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = axes(*(offset if offset is not None else slots.get(name, (0, 0, 0))))
    if bevel:
        mod = obj.modifiers.new("Edge radii", "BEVEL")
        mod.width = bevel
        mod.segments = 2
        mod.limit_method = "ANGLE"
        mod.angle_limit = 0.67
        mod.use_clamp_overlap = True
    if not export:
        return
    bpy.context.view_layer.update()
    result = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    final = result.to_mesh()
    try:
        final.calc_loop_triangles()
        pts = [[round(v.co.x, 6), round(v.co.z, 6), round(-v.co.y, 6)] for v in final.vertices]
        triangles = []
        for tri in final.loop_triangles:
            if tri.area > 1.0e-8:
                triangles.append([*tri.vertices, tri.material_index])
        panels[name] = (pts, triangles, palette)
    finally:
        result.to_mesh_clear()


def patch(g, rows, c=paint, tag=254):
    for a, b in pairwise(rows):
        for i in range(len(a) - 1):
            g.face([a[i], b[i], b[i + 1], a[i + 1]], c, tag)


def section(z):
    samples = [
        (-2.28, 0.852, 0.658),
        (-2.11, 0.936, 0.704),
        (-1.83, 0.977, 0.807),
        (-1.46, 0.995, 0.879),
        (-1.23, 0.979, 0.884),
        (-0.963, 0.94, 0.862),
        (0.718, 0.945, 0.862),
        (1.21, 1.004, 0.924),
        (1.55, 1.013, 0.932),
        (1.98, 0.973, 0.886),
        (2.28, 0.895, 0.837),
    ]
    if poyraz:
        samples = [
            (-2.28, 0.91, 0.62), (-2.02, 0.995, 0.697), (-1.56, 1.018, 0.86),
            (-1.22, 0.997, 0.913), (-0.963, 0.95, 0.862), (0.718, 0.963, 0.862),
            (1.08, 1.042, 0.99), (1.52, 1.045, 1.015), (2.28, 0.969, 0.856),
        ]
    for (za, xa, ya), (zb, xb, yb) in pairwise(samples):
        if z <= zb + 0.00001:
            f = (z - za) / (zb - za)
            return xa + (xb - xa) * f, ya + (yb - ya) * f
    return samples[-1][1:]


def belt(z):
    return (
        0.862 - 0.207 * ((-0.963 - z) / 1.317) ** 1.33
        if z < -0.963
        else 0.862 - 0.028 * max(0, (z - 1.31) / 0.97)
    )


def shell():
    g = Geo()
    B, C, R = g.box, g.chamfer, g.rod
    B(0, 0.208, 0, 1.51, 0.085, 4.24, carbon)
    B(0, 0.264, 0.147, 1.74, 0.057, 2.13, 0x39322E, 241)
    B(0, 0.54, -0.933, 1.62, 0.59, 0.058, IRON)
    B(0, 0.55, 0.944, 1.62, 0.597, 0.081, 0x282529)
    B(0, 0.368, 1.672, 1.36, 0.064, 1.134, carbon)
    B(0, 0.276, -1.517, 1.34, 0.074, 1.34, IRON)
    B(0, 0.38, -2.164, 1.48, 0.264, 0.08, carbon)
    # Long front overhang, flared rear haunches and continuous wheel returns.
    for side in (-1, 1):
        for axle in (-1, 1):
            centre = axle * 1.4364
            lo, hi = (-2.28, -0.963) if axle < 0 else (0.718, 2.28)
            arc = [(centre - 0.412 * cos(j * pi / 22), 0.36 + 0.412 * sin(j * pi / 22)) for j in range(23)]
            edge = [
                (lo, 0.192),
                ((lo + arc[0][0]) * 0.5, 0.193),
                (arc[0][0] - 0.022, 0.196),
                *arc,
                (arc[-1][0] + 0.022, 0.196),
                ((hi + arc[-1][0] + 0.022) * 0.5, 0.193),
                (hi, 0.194),
            ]
            rows = []
            for z, y in edge:
                x, h = section(z)
                deck = 0.704 if z < -0.963 else 0.742
                rows.append(
                    [
                        (side * (x - 0.169), y, z),
                        (side * (x - 0.012), y, z),
                        (side * x, y + 0.027, z),
                        (side * x, h - 0.047, z),
                        (side * (x - 0.036), h, z),
                        (side * deck, belt(z), z),
                    ]
                )
            patch(g, rows)
            for (za, ya), (zb, yb) in pairwise(arc):
                R(
                    (side * (section(za)[0] - 0.006), ya + 0.014, za),
                    (side * (section(zb)[0] - 0.006), yb + 0.014, zb),
                    0.016,
                    paint,
                    6,
                    254,
                )
            patch(
                g, [[(side * 0.68, y - 0.004, z), (side * 0.94, y - 0.004, z)] for z, y in arc], carbon, 255
            )
            B(side * 0.718, 0.484, centre, 0.056, 0.411, 0.923, BLACK)
            R((side * 0.36, 0.36, centre), (side * 0.837, 0.36, centre), 0.069, IRON, 10)
        # Rocker scoops, narrow side intakes and exposed sill when the door swings.
        C(side * 0.891, 0.214, -0.08, 0.175, 0.147, 1.989, 0.031, paint, 254)
        B(side * 0.942, 0.154, -0.067, 0.14, 0.039, 2.013, carbon)
        B(side * 0.833, 0.335, -0.107, 0.118, 0.144, 1.767, BLACK)
        B(side * 0.862, 0.407, -0.11, 0.093, 0.012, 1.592, SILVER, metal)
        for z in (-0.952, 0.739):
            B(side * 0.857, 0.569, z, 0.129, 0.555, 0.045, carbon)
        g.face(
            [
                (side * 0.965, 0.298, 0.766),
                (side * 0.983, 0.704, 0.759),
                (side * 0.997, 0.738, 0.994),
                (side * 0.991, 0.599, 0.901),
            ],
            carbon,
        )
        for j in range(4):
            R(
                (side * 0.986, 0.519 + j * 0.05, 0.78),
                (side * 0.997, 0.544 + j * 0.05, 0.872 + j * 0.024),
                0.008,
                trim,
                6,
            )
        # Pillars follow the rake of each removable glass panel.
        R((side * 0.898, 0.852, -0.963), (side * 0.766, 1.354, -0.311), 0.042, paint, 10, 254)
        R((side * 0.758, 1.354, -0.311), (side * 0.757, 1.362, 0.672), 0.036, paint, 10, 254)
        R((side * 0.766, 1.352, 0.672), (side * 0.893, 0.859, 1.31), 0.048, paint, 10, 254)
        g.face(
            [
                (side * 0.913, 0.861, 0.712),
                (side * 0.761, 1.346, 0.531),
                (side * 0.761, 1.356, 0.69),
                (side * 0.9, 0.86, 1.31),
            ],
            paint,
            254,
        )
        g.face(
            [(side * 0.917, 0.886, 0.755), (side * 0.803, 1.239, 0.638), (side * 0.884, 0.886, 1.159)],
            0x203344,
            clear,
        )
        C(side * 0.691, 0.858, 1.009, 0.276, 0.026, 0.601, 0.009, paint, 254)
        C(side * 0.717, 0.847, -0.879, 0.185, 0.034, 0.172, 0.015, paint, 254)
        R((side * 0.676, 0.649, -1.967), (side * 0.676, 0.749, -1.195), 0.022, BLACK)
    # Slight crown in the roof, charcoal centre panel and machined rain channels.
    rows = []
    for j in range(11):
        z = -0.33 + j * 0.102
        rows.append(
            [
                (x * 0.077, 1.395 - 0.043 * (x / 10) ** 2 - 0.032 * ((j - 5) / 5) ** 2, z)
                for x in range(-10, 11)
            ]
        )
    patch(g, rows, carbon, 247)
    B(0, 1.339, 0.185, 1.499, 0.026, 0.998, BLACK)
    if poyraz:
        from tools.poyraz import body
        body(g, paint)
    else:
        sirok_fascia(g)
    model("shell", g)
    cockpit()


def sirok_fascia(g):
    B, C, R = g.box, g.chamfer, g.rod
    # Nose and cooling duct vanes.
    C(0, 0.428, -2.209, 1.75, 0.446, 0.145, 0.047, paint, 254)
    C(0, 0.345, -2.294, 1.047, 0.287, 0.059, 0.027, carbon)
    for j in range(-12, 13):
        B(0.037 * j, 0.354, -2.328, 0.012, 0.216, 0.013, trim)
    for j in range(4):
        B(0, 0.26 + 0.059 * j, -2.335, 0.931, 0.009, 0.009, IRON)
    C(0, 0.174, -2.238, 1.823, 0.069, 0.233, 0.026, carbon)
    C(0, 0.537, -2.292, 0.193, 0.047, 0.022, 0.009, BLACK)
    g.lettering("GT", 0, 0.537, -2.305, 0.007, IVORY, True)
    for i in (-1, 1):
        C(i * 0.698, 0.357, -2.281, 0.283, 0.224, 0.076, 0.03, carbon)
        for j in range(3):
            B(i * 0.697, 0.295 + j * 0.062, -2.322, 0.241, 0.013, 0.034, IRON)
        B(i * 0.845, 0.228, -2.257, 0.042, 0.14, 0.16, carbon)
        C(i * 0.7, 0.584, -2.18, 0.436, 0.151, 0.137, 0.044, carbon)
    # Recessed plate, full-width tail lights, diffuser strakes, twin outlets.
    C(0, 0.522, 2.214, 1.818, 0.615, 0.154, 0.053, paint, 254)
    C(0, 0.672, 2.295, 1.776, 0.153, 0.061, 0.026, carbon)
    B(0, 0.691, 2.327, 1.653, 0.019, 0.012, 0xAD1D12, 244)
    B(0, 0.476, 2.3, 0.52, 0.142, 0.025, IVORY)
    g.lettering("SG 8", 0, 0.476, 2.315, 0.017, BLACK)
    C(0, 0.255, 2.24, 1.774, 0.228, 0.198, 0.046, carbon)
    for j in range(-3, 4):
        B(j * 0.134, 0.188, 2.279, 0.016, 0.155, 0.253, trim)
    for i in (-1, 1):
        for j in range(6):
            B(i * (0.493 + 0.056 * j), 0.657, 2.336, 0.044, 0.045, 0.02, 0xE02111, 244)
        B(i * 0.405, 0.66, 2.328, 0.078, 0.041, 0.015, IVORY, 232)
        for j in (0, 1):
            x = i * (0.605 + j * 0.148)
            R((x, 0.251, 2.254), (x, 0.251, 2.384), 0.067, SILVER, 18, metal)
            R((x, 0.251, 2.385), (x, 0.251, 2.391), 0.055, BLACK, 18)
    R((0.973, 0.785, 1.866), (1.017, 0.785, 1.866), 0.062, carbon, 18)
    R((1.017, 0.785, 1.866), (1.023, 0.785, 1.866), 0.051, SILVER, 18, metal)


def cockpit():
    # Blender's live bevel modifier rounds the underside of the splitter.
    trim_mesh = Geo()
    trim_mesh.box(0, 0.144, -2.171, 1.839, 0.045, 0.392, 0x16191B)
    trim_mesh.box(0, 0.34, 0.988, 1.3, 0.048, 0.24, BLACK)
    model("splitter", trim_mesh, 0.014)
    cabin = Geo()
    vehicles.dashboard(cabin, car)
    recolor = {
        0x494239: 0x22242B,
        0x332E2A: 0x202029,
        0x98613D: 0xB73316,
        0x50483F: 0x313436,
        0x4A2F1D: 0x1B222B,
    }
    for j in range(0, len(cabin.c), 4):
        original = int.from_bytes(cabin.c[j : j + 3], "big")
        if original in recolor:
            cabin.c[j : j + 3] = recolor[original].to_bytes(3, "big")
    for side in (-1, 1):
        cabin.rod((side * 0.695, 0.879, -0.647), (side * 0.225, 0.879, -0.647), 0.003, paint, 6)
    cabin.lettering("GT", 0.429, 0.719, -0.591, 0.01, SILVER)
    model("cockpit", cabin)


def deck(front):
    name = "hood" if front else "trunk"
    g = Geo()
    _, height, base = slots[name]
    if poyraz and not front:
        from tools.poyraz import engine_cover
        engine_cover(g, paint)
        model(name, g)
        return
    width = 0.701 if front else 0.739
    depth = -1.314 if front else 0.967

    def curve(x, z):
        crown = 0.046 * (1.0 - (x / width) ** 2) * sin(pi * z / depth)
        return belt(z + base) - height + crown

    # Form a closed skin, reinforcing flange and two parallel crease lines.
    rows = []
    for j in range(17):
        z = depth * (0.003 + 0.997 * j / 16)
        rows.append([(width * i / 10, curve(width * i / 10, z), z) for i in range(-10, 11)])
    patch(g, rows)
    patch(g, [[(x, y - 0.028, z) for x, y, z in row[::-1]] for row in rows], trim, 255)
    for edge in [rows[0], rows[-1], *[[row[i] for row in rows] for i in (0, -1)]]:
        patch(g, [edge, [(x, y - 0.028, z) for x, y, z in edge]])
    for side in (-1, 1):
        for a, b in pairwise(rows):
            col = 10 + side * 7
            g.rod(a[col], b[col], 0.007, paint, 6, 254)
        if front:
            for j in range(6):
                z = -0.327 - j * 0.043

                def lip(x, z):
                    return side * x, curve(x, z) + 0.006, z

                g.face([lip(0.248, z), lip(0.445, z), lip(0.445, z - 0.029), lip(0.248, z - 0.029)], carbon)
                g.rod(lip(0.248, z), lip(0.445, z), 0.005, trim, 6)
        else:
            g.chamfer(0.501 * side, 0.029, 0.782, 0.055, 0.129, 0.154, 0.02, trim)
    if not front:
        g.chamfer(0, 0.105, 0.798, 1.648, 0.05, 0.182, 0.024, carbon)
        for i in (-1, 1):
            g.chamfer(i * 0.82, 0.111, 0.798, 0.024, 0.095, 0.21, 0.01, paint, 254)
    model(name, g)


def door(side):
    g = Geo()
    C, B, R = g.chamfer, g.box, g.rod
    outline = [
        (-0.078, -0.117),
        (-0.029, -0.121),
        (0.002, -0.078),
        (-0.006, 0.025),
        (0.019, 0.328),
        (0.005, 0.431),
        (-0.035, 0.449),
        (-0.094, 0.436),
        (-0.108, 0.239),
        (-0.078, -0.117),
    ]
    rows = []
    for j in range(13):
        z = 0.007 + 1.666 * j / 12
        rows.append([(side * (x + 0.011 * sin(j * pi / 12)), y, z) for x, y in outline])
    patch(g, rows)
    for row in (rows[0], rows[-1]):
        g.face(row[:-1], carbon)
    glass = [
        (side * -0.043, 0.45, 0.036),
        (side * -0.044, 0.45, 1.66),
        (side * -0.192, 0.922, 1.485),
        (side * -0.187, 0.921, 0.658),
    ]
    g.face(glass, GLASS, clear)
    for a, b in pairwise(glass + [glass[0]]):
        R(a, b, 0.017, carbon, 8)
    C(side * 0.024, 0.349, 1.423, 0.025, 0.05, 0.212, 0.012, carbon)
    B(side * 0.042, 0.352, 1.421, 0.013, 0.018, 0.162, SILVER, metal)
    C(-side * 0.114, 0.226, 0.79, 0.064, 0.298, 1.427, 0.029, trim)
    C(-side * 0.152, 0.219, 0.792, 0.098, 0.074, 0.65, 0.027, carbon)
    B(-side * 0.174, 0.324, 0.419, 0.026, 0.038, 0.194, SILVER, metal)
    R((-side * 0.153, 0.371, 0.16), (-side * 0.153, 0.371, 1.389), 0.006, paint)
    R((-side * 0.017, 0.451, 0.157), (side * 0.168, 0.56, 0.132), 0.028, carbon, 10)
    C(side * 0.196, 0.568, 0.123, 0.222, 0.126, 0.122, 0.044, paint, 254)
    C(side * 0.196, 0.568, 0.177, 0.2, 0.108, 0.019, 0.009, carbon)
    B(side * 0.196, 0.568, 0.189, 0.169, 0.092, 0.009, 0x91B7C1, 234)
    B(side * 0.208, 0.559, 0.059, 0.151, 0.014, 0.011, 0xF49929)
    if poyraz:
        g.face([(side * 0.028, y, z) for y, z in ((-0.094, 0.14), (0.04, 1.51), (0.386, 1.65), (0.18, 1.22))], carbon)
        R((side * 0.031, -0.082, 0.15), (side * 0.031, 0.045, 1.51), 0.012, 0xFFB538, 6)
    model("door_" + str(int(side > 0)), g)


def light(side):
    g = Geo()
    if poyraz:
        g.chamfer(0, 0, -0.043, 0.463, 0.148, 0.151, 0.037, carbon)
        for h in (0.04, -0.008):
            g.rod((-side * 0.208, h - 0.047, -0.134), (side * 0.172, h, -0.134), 0.012, 0xCFFFFF, 8, 245)
            g.rod((side * 0.172, h, -0.134), (side * 0.2, h + 0.025, -0.134), 0.012, IVORY, 8, 245)
        model("lamp_" + str(int(side > 0)), g)
        return
    g.chamfer(0, 0, -0.043, 0.432, 0.155, 0.156, 0.043, carbon)
    for i in (-1, 0, 1):
        x = i * 0.111
        g.rod((x, -0.009, -0.112), (x, -0.009, -0.127), 0.047, SILVER, 14, metal)
        g.rod((x, -0.009, -0.127), (x, -0.009, -0.132), 0.038, 0x56697B, 14, metal)
        g.rod((x, -0.009, -0.133), (x, -0.009, -0.139), 0.029, IVORY, 12, 245)
    g.rod((side * -0.182, 0.039, -0.126), (side * 0.18, 0.057, -0.126), 0.009, 0xC4EFFF, 8, 245)
    g.rod((side * 0.18, 0.057, -0.126), (side * 0.189, -0.048, -0.126), 0.009, 0xFF972C, 8)
    model("lamp_" + str(int(side > 0)), g)


def wheels(side):
    g = Geo()
    n = int(side > 0)
    vehicles.wheel(g, car, "wheel_" + str(n))
    count = 7 if poyraz else 5
    for i in range(count):
        a = i * 2 * pi / count
        for j in (-1, 1):
            g.rod(
                (side * 0.123, 0.099 * cos(a), 0.099 * sin(a)),
                (side * 0.126, 0.207 * cos(a + j * 0.307), 0.207 * sin(a + j * 0.307)),
                0.009,
                0xE2AA49 if poyraz else 0x8A949E,
                6,
                metal,
            )
    for axle in (0, 2):
        model("wheel_" + str(n + axle), g, export=not axle)


def interior():
    g = Geo()
    vehicles.seat(g, car)
    for i in (-1, 1):
        x = 0.157 * i
        g.rod((x, 0.29, 0.108), (x, 0.693, 0.108), 0.006, paint)
        g.rod((x, 0.273, -0.202), (x, 0.273, 0.113), 0.005, paint)
        g.chamfer(i * 0.084, 0.617, 0.125, 0.12, 0.058, 0.055, 0.022, carbon)
    for name in ("seat_0", "seat_1"):
        model(name, g, export=name == "seat_0")
    for name in ("motor", "radiator", "battery"):
        model(name, vehicles.component(car, name), export=False)
    model(
        "mirror", vehicles.centre_mirror("sport"), export=False, offset=vehicles.mirror_position("sport")[:3]
    )
    model("steering", vehicles.steering(True), export=False, offset=(-0.43, 0.741, -0.479))
    for front in (True, False):
        g = Geo()
        z = 0.652 if front else -0.638
        points = [(-0.898, 0, 0), (0.898, 0, 0), (0.766, 0.474, z), (-0.766, 0.474, z)]
        g.face(points[::-1] if front else points, GLASS, 226 if front else clear)
        for a, b in pairwise(points + [points[0]]):
            g.rod(a, b, 0.019, carbon, 10)
        if not front:
            for j in range(1, 8):
                f = j / 8
                g.rod(
                    (-0.88 + 0.132 * f, 0.474 * f, z * f),
                    (0.88 - 0.132 * f, 0.474 * f, z * f),
                    0.0014,
                    0x4F4235,
                    4,
                )
        model("glass" if front else "rear", g)


shell()
for side in (-1, 1):
    door(side)
    light(side)
    wheels(side)
deck(True)
deck(False)
interior()
scene = bpy.context.scene
scene.world = bpy.data.worlds.new("Soft grey studio")
scene.world.color = (0.22, 0.26, 0.32)
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.render.resolution_x = 1440
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
for x, y, z, power in [(-4, 3, 6, 810), (4, -2, 4, 580), (2, 4, 2, 165)]:
    bpy.ops.object.light_add(type="AREA", location=(x, y, z))
    light_object = bpy.context.object
    light_object.data.energy = power
    light_object.data.size = 4
    light_object.rotation_euler = (
        (Vector((0, 0, 0.6)) - light_object.location).to_track_quat("-Z", "Y").to_euler()
    )
bpy.ops.object.camera_add(location=(-5.44, 6.8, 2.52))
camera = scene.camera = bpy.context.object
camera.data.lens = 56
camera.rotation_euler = (Vector((0, 0, 0.68)) - camera.location).to_track_quat("-Z", "Y").to_euler()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            space.overlay.show_overlays = False
            space.shading.color_type = "MATERIAL"
            space.region_3d.view_location = (0, 0, 0.65)
            space.region_3d.view_distance = 6
            space.region_3d.view_rotation = camera.rotation_euler.to_quaternion()
bpy.ops.object.select_all(action="DESELECT")
assets = ROOT / "assets"
(assets / f"{car}.json").write_text(json.dumps(panels, separators=(",", ":")), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(assets / ("PoyrazV12.blend" if poyraz else "SirokGT.blend")), compress=True)
print(car, len(panels), "panels", sum(len(t) for v, t, p in panels.values()), "triangles")
