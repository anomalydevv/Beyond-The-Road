"""blender --background --factory-startup --python tools/expedition.py"""

import json
from math import cos, pi, sin
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Use an isolated Blender background session")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
assets = Path(__file__).resolve().parents[1] / "assets"
steel, rubber, brass, canvas, leather = 0x56616A, 0x23252B, 0xD08C38, 0x42544B, 0x9D4728
wood, red, bone = 0x70432C, 0xB1261E, 0xE5CC94
paints = {}
groups = {}


def group(name, offset):
    global collection, centre
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    centre = Vector((offset, 0, 0))
    groups[name] = collection, centre


def put(bm, name, tint, point, radius=0):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    x, y, z = point
    obj.location = centre + Vector((x, -z, y))
    if tint not in paints:
        m = paints[tint] = bpy.data.materials.new(f"Dustbound {tint:06X}")
        m.use_nodes = True
        m.diffuse_color = (*[((tint >> i & 255) / 255) ** 2.2 for i in (16, 8, 0)], 1)
        shader = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        shader.inputs["Base Color"].default_value = m.diffuse_color
        shiny = tint in (steel, brass)
        shader.inputs["Metallic"].default_value = 0.76 if shiny else 0
        shader.inputs["Roughness"].default_value = 0.34 if shiny else 0.84
        m["rgb"] = tint
    mesh.materials.append(paints[tint])
    if radius:
        bevel = obj.modifiers.new("Rounded seams", "BEVEL")
        bevel.width = radius
        bevel.segments = 2
    return obj


def block(name, color, pos, size, radius=0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    w, h, d = size
    bmesh.ops.scale(bm, verts=bm.verts[:], vec=(w, d, h))
    return put(bm, name, color, pos, radius)


def rod(name, color, a, b, width, top=None, sides=10):
    bm = bmesh.new()
    u, v = Vector(a), Vector(b)
    x, y, z = v - u
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=width,
                          radius2=width if top is None else top, depth=(v - u).length)
    obj = put(bm, name, color, (u + v) / 2)
    obj.rotation_euler = Vector((x, -z, y)).to_track_quat("Z", "Y").to_euler()
    return obj


group("swivel", 0)
for h, r, tint in [(-0.305, 0.36, rubber), (-0.26, 0.33, steel), (-0.215, 0.26, brass),
                    (-0.175, 0.17, steel), (-0.045, 0.27, rubber)]:
    rod("Bearing", tint, (0, h, 0), (0, 0 if h == -0.045 else h + (0.13 if h == -0.175 else 0.045), 0),
        r, sides=24)
for j in range(12):
    a = j * pi / 6
    x, z = cos(a) * 0.299, sin(a) * 0.299
    rod("Hex bolt", brass, (x, -0.215, z), (x, -0.193, z), 0.018, sides=6)
block("Tray", steel, (0, 0.031, 0), (0.585, 0.064, 0.53), 0.02)
block("Seat", canvas, (0, 0.108, 0), (0.53, 0.142, 0.53), 0.05)
block("Back plate", rubber, (0, 0.45, 0.238), (0.57, 0.71, 0.11), 0.041)
for j in range(5):
    block("Quilt", canvas, (0, 0.24 + j * 0.12, 0.181), (0.49, 0.119, 0.119), 0.033)
block("Headrest", leather, (0, 0.862, 0.21), (0.39, 0.175, 0.154), 0.047)
for s in (-1, 1):
    x = s * 0.307
    block("Side bolster", leather, (0.79 * x, 0.174, -0.015), (0.092, 0.124, 0.49), 0.04)
    rod("Grab rail", steel, (x, 0, -0.204), (x, 0.34, -0.204), 0.022)
    rod("Arm pad", rubber, (x, 0.34, -0.22), (x, 0.34, 0.211), 0.042)
    rod("Side brace", steel, (x, 0, 0.22), (x, 0.712, 0.22), 0.024)
    rod("Hinge", brass, (x * 0.87, 0.07, 0.2), (x * 1.11, 0.07, 0.2), 0.058)
    block("Webbing", leather, (x * 0.58, 0.45, 0.295), (0.057, 0.72, 0.02))
    block("Buckle", brass, (x * 0.58, 0.525, 0.314), (0.076, 0.081, 0.02))
    rod("Foot brace", steel, (x, 0, -0.122), (x, -0.221, -0.424), 0.023)
    block("Tread", rubber, (s * 0.185, -0.19, -0.393), (0.255, 0.041, 0.218), 0.012)

group("standard", 2)
for s in (-1, 1):
    rod("Prop", wood, (s * 0.61, -0.24, 0.26), (0, 1.94, 0.22), 0.08, 0.042)
    rod("Antler", bone, (s * 0.16, 3.26, 0), (s * 0.58, 3.64, 0), 0.079, 0.045)
    rod("Tip", bone, (s * 0.58, 3.64, 0), (s * 0.51, 3.99, 0), 0.046, 0.002)
rod("Mast", wood, (0, -0.32, 0.23), (0, 3.45, 0.23), 0.116, 0.066)
rod("Spar", wood, (-1.08, 3.1, 0.04), (1.08, 3.1, 0.04), 0.063)
for j in range(12):
    x = (j - 5.5) * 0.143
    h = 1.89 - abs(x) * 0.58 + sin(3.5 * j) * 0.13
    block("Torn pennant", red if j % 4 else 0x922016, (x, 3.1 - h / 2, 0.027 * sin(j)), (0.147, h, 0.046))
block("Brow", bone, (0, 2.56, -0.067), (0.76, 0.48, 0.076), 0.036)
for s in (-1, 1):
    block("Socket", rubber, (s * 0.191, 2.51, -0.12), (0.19, 0.142, 0.045)).rotation_euler.y = -s * 0.28
    rod("Crossbones", bone, (s * 0.55, 1.73, -0.099), (-s * 0.55, 2.19, -0.099), 0.044)
for j in range(4):
    block("Fang", bone, ((j - 1.5) * 0.106, 2.24, -0.08), (0.081, 0.23, 0.058))
for y in (0.26, 0.39, 0.52, 1.1):
    rod("Binding", leather, (0, y, 0.23), (0, y + 0.078, 0.23), 0.15)

group("stakes", 5)
for j in range(7):
    x = (j - 3) * 0.397
    h = 1.14 + sin(j * 7.8) * 0.36
    rod("Pike", wood, (x, -0.46, 0), (x * 1.22, h, 0.14), 0.115, 0.086, 7)
    rod("Point", bone, (x * 1.22, h, 0.14), (x * 1.26, h + 0.28, 0.16), 0.086, 0.003, 7)
    block("Lashing", red, (x * 1.15, 0.62, -0.023), (0.12, 0.156, 0.294))
rod("Beam", wood, (-1.53, 0.6, -0.077), (1.53, 0.6, -0.077), 0.093)
group("firepit", 8)
for i in range(10):
    a = i * pi / 5
    x, z = 0.58 * cos(a), 0.58 * sin(a)
    rock = block("Stone", steel if i % 3 else rubber, (x, 0.049, z), (0.275, 0.276, 0.37), 0.075)
    rock.rotation_euler.z = -a
    rod("Charred log", wood, (x * 0.72, 0.034, z * 0.72), (0, 0.5, 0), 0.079, 0.047, 7)
rod("Embers", 0xF35815, (0, -0.09, 0), (0, 0.106, 0), 0.49, sides=16)

bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
panels = {}
for name, (col, origin) in groups.items():
    vertices, triangles, colors = [], [], []
    for obj in col.objects:
        evaluated = obj.evaluated_get(deps)
        mesh = evaluated.to_mesh()
        rgb = mesh.materials[0]["rgb"]
        color = [rgb >> 16, rgb >> 8 & 255, rgb & 255, 247 if rgb in (steel, brass) else 255]
        if color not in colors:
            colors.append(color)
        base = len(vertices)
        for vertex in mesh.vertices:
            p = evaluated.matrix_world @ vertex.co - origin
            vertices.append([round(i, 5) for i in (p.x, p.z, -p.y)])
        mesh.calc_loop_triangles()
        for face in mesh.loop_triangles:
            if face.area > 1e-8:
                triangles.append([*(base + i for i in face.vertices), colors.index(color)])
        evaluated.to_mesh_clear()
    panels[name] = vertices, triangles, colors
    print(name, len(triangles), "triangles")
(assets / "expedition.json").write_text(json.dumps(panels, separators=(",", ":")), encoding="utf8")
bpy.ops.wm.save_as_mainfile(filepath=str(assets / "Expedition.blend"), compress=True)
