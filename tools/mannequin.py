"""Author the white articulated mannequin in a separate, empty Blender process."""

import json
from math import cos, pi, sin
from pathlib import Path

import bpy

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Requires a fresh Blender background session")
bpy.ops.wm.read_factory_settings(use_empty=True)
root = Path(__file__).resolve().parents[1] / "assets"
white = bpy.data.materials.new("Mat beyaz")
white.diffuse_color = (1.0, 1.0, 1.0, 1.0)
library = {}


def segment(name, profile, location, count=10):
    verts = [
        (width * cos(2 * pi * j / count), depth * sin(2 * pi * j / count), z)
        for z, width, depth in profile
        for j in range(count)
    ]
    faces = [tuple(reversed(range(count))), tuple(range(len(verts) - count, len(verts)))]
    for layer in range(len(profile) - 1):
        for i in range(count):
            j = (i + 1) % count
            start = layer * count
            faces.append((start + i, start + j, start + j + count, start + i + count))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(white)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    library[name.split(".")[0]] = [
        [[round(v.co.x, 5), round(v.co.z, 5), round(-v.co.y, 5)] for v in mesh.vertices],
        [list(poly.vertices) for poly in mesh.polygons],
    ]
    return obj


def oval(h, w, d):
    return [
        (h * z, w * r, d * r)
        for z, r in (
            (-0.5, 0.28),
            (-0.41, 0.66),
            (-0.24, 0.92),
            (0, 1.0),
            (0.24, 0.92),
            (0.41, 0.66),
            (0.5, 0.28),
        )
    ]


segment(
    "head",
    [
        (-0.135, 0.053, 0.072),
        (-0.083, 0.088, 0.103),
        (0.035, 0.108, 0.117),
        (0.105, 0.088, 0.093),
        (0.143, 0.036, 0.042),
    ],
    (0, 0, 1.599),
    12,
)
segment("neck", oval(0.176, 0.064, 0.064), (0, 0, 1.432))
segment(
    "chest",
    [
        (-0.25, 0.134, 0.094),
        (-0.182, 0.148, 0.107),
        (-0.129, 0.138, 0.093),
        (0.105, 0.198, 0.127),
        (0.184, 0.206, 0.107),
        (0.23, 0.086, 0.076),
    ],
    (0, 0, 1.185),
    12,
)
segment("pelvis", oval(0.24, 0.158, 0.114), (0, 0, 0.932))
for side in (-1, 1):
    suffix = ".L" if side < 0 else ".R"
    for name, h, w, d, x, z in (
        ("upper", 0.37, 0.069, 0.078, 0.24, 1.196),
        ("fore", 0.32, 0.054, 0.062, 0.24, 0.91),
        ("hand", 0.157, 0.044, 0.059, 0.24, 0.722),
        ("thigh", 0.485, 0.093, 0.104, 0.098, 0.698),
        ("leg", 0.476, 0.069, 0.076, 0.098, 0.295),
        ("foot", 0.127, 0.073, 0.133, 0.098, 0.066),
    ):
        segment(name + suffix, oval(h, w, d), (side * x, 0.057 if name == "foot" else 0, z), 8)
(root / "mannequin.json").write_text(json.dumps(library, separators=(",", ":")), encoding="utf8")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(root / "Mannequin.blend"), compress=True)
print("Segments", len(bpy.data.objects))
