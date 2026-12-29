"""Build the editable character and its game meshes in a fresh Blender session."""

import json
import sys
from math import cos, pi, sin
from pathlib import Path

import bpy
from mathutils import Vector

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Requires a fresh Blender background session")
bpy.ops.wm.read_factory_settings(use_empty=True)
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
scene = bpy.context.scene
library = {}
meshes = {}


def material(name, rgb, roughness):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = mat.diffuse_color
    shader.inputs["Roughness"].default_value = roughness
    return mat


white = material("Porselen", (1.0, 1.0, 1.0), 0.55)
black = material("Göz", (0.006, 0.005, 0.009), 0.29)


def segment(name, profile, count=16):
    verts = [
        (w * cos(2 * pi * i / count), d * sin(2 * pi * i / count), h)
        for h, w, d in profile
        for i in range(count)
    ]
    faces = [tuple(reversed(range(count))), tuple(range(len(verts) - count, len(verts)))]
    for j in range(0, len(verts) - count, count):
        for i in range(count):
            a, b = j + i, j + (i + 1) % count
            faces.append((a, b, b + count, a + count))
    mesh = meshes[name] = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    mesh.materials.append(black if name == "eye" else white)
    for f in mesh.polygons:
        f.use_smooth = True
    mesh.calc_loop_triangles()

    def game(v):
        return [round(x, 6) for x in (v.x, v.z, -v.y)]

    library[name] = [
        [game(v.co) for v in mesh.vertices],
        [game(v.normal) for v in mesh.vertices],
        [i for t in mesh.loop_triangles for i in t.vertices],
    ]


def oval(w, h, d, stretch=0, steps=12):
    return [
        (h * sin(a) + (stretch if a > 0 else -stretch), w * cos(a), d * cos(a))
        for a in [pi * (i / steps - 0.5) for i in range(1, steps)]
        if not stretch or a
    ]


segment("head", oval(0.327, 0.326, 0.322, steps=24), 40)
segment("eye", oval(0.038, 0.036, 0.034, 0.03))
segment(
    "body",
    [
        (h, r, r * 0.91)
        for h, r in [
            (-0.399, 0.05),
            (-0.383, 0.147),
            (-0.34, 0.233),
            (-0.27, 0.296),
            (-0.19, 0.326),
            (-0.09, 0.332),
            (0.06, 0.316),
            (0.24, 0.294),
            (0.324, 0.284),
            (0.37, 0.255),
            (0.405, 0.175),
            (0.415, 0.08),
        ]
    ],
    28,
)
for name, r, l in [("leg", 0.108, 0.105), ("arm", 0.082, 0.17)]:
    segment(
        name,
        [
            (l * side + r * sin(a), r * cos(a), r * cos(a))
            for side in (-1, 1)
            for a in (side * pi * i / 10 for i in (range(4, -1, -1) if side < 0 else range(5)))
        ],
    )
segment("foot", oval(0.132, 0.108, 0.165))
segment("hand", oval(0.109, 0.086, 0.101))
segment("thumb", oval(0.075, 0.049, 0.059))

from game.actors import pose

scene.render.fps = 30
scene.frame_end = 150
objects = []
for frame, label in [(1, "Referans"), (16, "Yürü"), (76, "Otur"), (101, "Kavra"), (126, "Uzan")]:
    scene.timeline_markers.new(label, frame=frame)


def ease(x):
    t = max(0, min(1, x))
    return t * t * (3 - 2 * t)


for f in range(1, 151):
    walk = ease((f - 8) / 8) * ease((76 - f) / 8)
    sit = ease((f - 75) / 11) * ease((106 - f) / 10)
    hold = ease((f - 104) / 8) * ease((128 - f) / 7)
    reach = ease((f - 127) / 10) * ease((150 - f) / 7)
    for i, (name, (x, y, z), (a, b, c, d), (u, v, w)) in enumerate(
        pose(
            sit,
            (f - 16) * 0.6,
            hold,
            target=(1.58, 0.92, -0.72) if reach else None,
            grip=reach,
            spread=1 - ease((f - 1) / 14),
            gait=walk,
        )
    ):
        if f == 1:
            obj = bpy.data.objects.new(name, meshes[name])
            scene.collection.objects.link(obj)
            obj.rotation_mode = "QUATERNION"
            objects.append(obj)
        obj = objects[i]
        obj.location = (x, -z, y)
        obj.rotation_quaternion = (d, a, -c, b)
        obj.scale = (u, w, v)
        for prop in ("location", "rotation_quaternion", "scale"):
            obj.keyframe_insert(data_path=prop, frame=f)
# Fuse the capsules at rest, then bind the continuous surface to the two closest parts.
scene.frame_set(1)
bpy.context.view_layer.update()
verts = []
faces = []
for i, obj in enumerate(objects):
    if obj.data == meshes["eye"]:
        continue
    points = [obj.matrix_world @ v.co for v in obj.data.vertices]
    polygons = [list(f.vertices) for f in obj.data.polygons]
    faces.extend([[j + len(verts) for j in poly] for poly in polygons])
    verts.extend(points)
    obj.hide_render = True
    obj.hide_set(True)
mesh = bpy.data.meshes.new("Jel")
mesh.from_pydata(verts, [], faces)
mesh.materials.append(white)
body = bpy.data.objects.new("Jel", mesh)
scene.collection.objects.link(body)
bpy.context.view_layer.objects.active = body
body.select_set(True)
mesh.remesh_voxel_size = 0.018
bpy.ops.object.voxel_remesh()
smooth = body.modifiers.new("Birleştir", "SMOOTH")
smooth.factor = 0.78
smooth.iterations = 9
bpy.ops.object.modifier_apply(modifier=smooth.name)
dec = body.modifiers.new("Oyun", "DECIMATE")
dec.ratio = 0.35
bpy.ops.object.modifier_apply(modifier=dec.name)
mesh = body.data
for face in mesh.polygons:
    face.use_smooth = True
mesh.update()
mesh.calc_loop_triangles()
weights = []
for v in mesh.vertices:
    x, depth, h = v.co
    offset = 7 if x > 0 else 0
    u = abs(x)
    if h < 0.665:
        if h < 0.23:
            i, j, t = 6 + offset, 5 + offset, (h - 0.095) / 0.13
        elif h < 0.39:
            i, j, t = 5 + offset, 4 + offset, (h - 0.23) / 0.16
        else:
            i, j, t = 4 + offset, 3, (h - 0.39) / 0.22
    elif u > 0.35 or (0.245 < u and 0.94 < h < 1.205):
        if u < 0.46:
            i, j, t = 3, 7 + offset, (u - 0.265) / 0.145
        elif u < 0.754:
            i, j, t = 7 + offset, 8 + offset, (u - 0.48) / 0.25
        else:
            i, j, t = 8 + offset, 9 + offset, (u - 0.824) / 0.156
    else:
        i, j, t = 3, 0, (h - 1.08) / 0.15
    blend = ease(t)
    if blend > 0.5:
        i, j, blend = j, i, 1 - blend
    weights.append((i, j, round(blend, 5)))


def coords(v):
    return [round(x, 6) for x in (v.x, v.z, -v.y)]


library["skin"] = [
    [coords(v.co) for v in mesh.vertices],
    [coords(v.normal) for v in mesh.vertices],
    [i for t in mesh.loop_triangles for i in t.vertices],
    weights,
]
(root / "assets/mannequin.json").write_text(
    json.dumps({"skin": library["skin"], "eye": library["eye"]}, separators=(",", ":")), encoding="utf8"
)
basis = body.shape_key_add(name="Referans")
inverse = [o.matrix_world.inverted() for o in objects]
body.data.shape_keys.use_relative = False
for f in range(2, 151):
    scene.frame_set(f)
    matrices = [o.matrix_world @ inv for o, inv in zip(objects, inverse)]
    key = body.shape_key_add(name=f"Poz {f}", from_mix=False)
    for v, d, (i, j, t) in zip(basis.data, key.data, weights):
        d.co = (matrices[i] @ v.co).lerp(matrices[j] @ v.co, t)
for f in (1, 150):
    body.data.shape_keys.eval_time = (f - 1) * 10
    body.data.shape_keys.keyframe_insert(data_path="eval_time", frame=f)
for curve in body.data.shape_keys.animation_data.action.fcurves:
    for point in curve.keyframe_points:
        point.interpolation = "LINEAR"
body.select_set(False)
scene.frame_set(1)
print("Skin vertices", len(weights))
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        view = area.spaces.active
        view.shading.type = "MATERIAL"
        view.overlay.show_overlays = False
        view.region_3d.view_location = (0, 0, 0.87)
        view.region_3d.view_distance = 3.6
        view.region_3d.view_rotation = Vector((-2.5, -6, -1.15)).to_track_quat("-Z", "Y")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(root / "assets/Mannequin.blend"), compress=True)

# A separate studio setup for the preview only.
scene.world = bpy.data.worlds.new("Studio")
scene.world.color = (0.21, 0.22, 0.29)
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(material("Fon", (0.025, 0.026, 0.032), 0.8))
for loc, power, size in [((3, 2, 3), 260, 3), ((-2, -2, 3), 90, 2), ((-2, 3, 2), 30, 2)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    lamp = bpy.context.object
    lamp.data.energy = power
    lamp.data.size = size
    lamp.rotation_euler = (Vector((0, 0, 1)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
bpy.ops.object.camera_add(location=(2.5, 6, 2.05))
cam = scene.camera = bpy.context.object
cam.rotation_euler = (Vector((0, 0, 0.88)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "ORTHO"
cam.data.ortho_scale = 2.42
scene.render.engine = "CYCLES"
scene.cycles.samples = 12
scene.render.resolution_x = scene.render.resolution_y = 640
scene.render.filepath = str(root / "preview/karakter.png")
bpy.ops.render.render(write_still=True)
