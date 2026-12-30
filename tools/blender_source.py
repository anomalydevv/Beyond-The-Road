"""Rebuild the editable library via Blender --background --factory-startup only."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from game import haul
from game.actors import person
from game.art import chassis, component, desert, door_geo, garage
from game.landscape import building
from game.layout import (
    CARS,
    FLUIDS,
    HATCH,
    LEAVES,
    MODELS,
    PROFILE,
    SLOTS,
    STOPS,
    cabin,
    leaf,
)
from game.mesh import Geo
from game.vehicles import centre_mirror, mirror_position, steering, support

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError("Use a fresh Blender background process")
bpy.ops.wm.read_factory_settings(use_empty=True)
materials = {}


def finish(rgba):
    if rgba in materials:
        return materials[rgba]
    mat = bpy.data.materials.new("Dust {:02x}{:02x}{:02x} / {}".format(*rgba))
    materials[rgba] = mat
    tag = rgba[3]
    color = tuple((v / 255.0) ** 2.2 for v in rgba[:3]) + (1.0,)
    mat.diffuse_color = (*color[:3], 0.29 if tag in (226, 251) else 1.0)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Metallic"].default_value = {229: 0.74, 247: 0.88, 254: 0.26, 245: 0.35}.get(tag, 0.025)
    bsdf.inputs["Roughness"].default_value = {
        226: 0.09,
        227: 0.08,
        228: 0.37,
        229: 0.32,
        247: 0.21,
        251: 0.09,
        253: 0.29,
        254: 0.36,
        246: 0.85,
    }.get(tag, 0.62)
    if tag in (226, 251):
        bsdf.inputs["Alpha"].default_value = 0.275
        bsdf.inputs["Transmission Weight"].default_value = 0.31
    elif tag in (250, 252):
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = 3.2 if tag == 252 else 0.81
    elif tag in (253, 254):
        coord = nodes.new("ShaderNodeTexCoord")
        coord.location = (-960, 335)
        noise = nodes.new("ShaderNodeTexNoise")
        noise.location = (-727, 335)
        noise.inputs["Scale"].default_value = 4.5 if tag == 254 else 0.74
        noise.inputs["Detail"].default_value = 5.0
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.location = (-467, 335)
        a, b = ramp.color_ramp.elements
        a.position = 0.567 if tag == 254 else 0.44
        a.color = color
        b.position = 0.647 if tag == 254 else 0.465
        b.color = (0.081, 0.024, 0.006, 1) if tag == 254 else tuple(x * 0.72 for x in color[:3]) + (1.0,)
        if tag == 253:
            ramp.color_ramp.elements.new(0.486).color = color
        links.new(coord.outputs["Object"], noise.inputs["Vector"])
        links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
        links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def axes(p):
    x, y, z = p
    return (x, -z, y)


def add(group, key, g, xyz=(0, 0, 0), pivot=(0, 0, 0)):
    # Weld coincident vertices, but keep separate objects and pivots for moving parts.
    ids = {}
    order = []
    for x, y, z in zip(*[iter(g.v)] * 3):
        p = axes((x - pivot[0], y - pivot[1], z - pivot[2]))
        order.append(ids.setdefault(p, len(ids)))
    faces = list(zip(*[iter(order)] * 3))
    mesh = bpy.data.meshes.new(key)
    mesh.from_pydata(list(ids), [], faces)
    mesh.update()
    obj = bpy.data.objects.new(key, mesh)
    group.objects.link(obj)
    obj.location = axes(tuple(v + d for v, d in zip(xyz, pivot)))
    local = {}
    for poly in mesh.polygons:
        i = poly.index * 12
        rgba = tuple(g.c[i : i + 4])
        if rgba not in local:
            local[rgba] = len(mesh.materials)
            mesh.materials.append(finish(rgba))
        poly.material_index = local[rgba]
    if mesh.validate(verbose=False):
        print("Validated topology", key)
    return obj


def group(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


salon = group("01 / Mermer servis")
add(salon, "Tamirhane", garage())
for k in LEAVES:
    x, z, _, _ = leaf(k, 0)
    pivot = -LEAVES[k][2] / 2 if k != "drawer" else 0.0
    add(salon, k, door_geo(k), (x, 0, z), (pivot, 0, 0))

for j, m in enumerate(CARS):
    c = group(f"0{j + 2} / {MODELS[m][0]}")
    body = add(c, m, chassis(m), ((j - 2) * 3.05, 0, -4.98))
    parts = {}
    for s, pos in SLOTS[m].items():
        obj = add(c, m + " / " + s, component(m, s), pos)
        obj.parent = body
        parts[s] = obj
    if m in HATCH:
        rear = parts["rear"]
        rear.location -= parts["trunk"].location
        rear.parent = parts["trunk"]
    add(c, m + " / Dikiz", centre_mirror(m), mirror_position(m)[:3]).parent = body
    wheel = add(
        c, m + " / Direksiyon", steering(m in ("sport", "poyraz")), (-0.43, PROFILE[m][2] - 0.121, cabin(m)[0] + 0.484)
    )
    wheel.rotation_euler[0] = -0.316
    wheel.parent = body

supplies = group("08 / Atölye malzemeleri")
for j, n in enumerate((4, 8, 12, 16)):
    add(supplies, "V" + str(n), component("truck", "motor", n), (-5.42 + j * 1.05, 0.29, -10))
for j, slot in enumerate(
    ("rifle", "smg", "pistol", "medkit", "food", "nitro", "jet", "rocket", "switch", "wrench", "spot")
):
    add(supplies, slot, component("sedan", slot), (8 + j * 0.55, 1.25, -10))
add(supplies, "Zımpara P120", component("truck", "sandpaper"), (-15.65, 1.053, -8))
box = add(supplies, "Beyaz araç taşıyıcı", haul.enclosed(False, False), (5, 0, -23))
add(supplies, "Yükleme rampası", haul.ramp(True), (5, haul.DECK, -17.89)).rotation_euler.x = math.atan2(haul.DECK, haul.RAMP_RUN)
for side in (-1, 1):
    for axle in (1.744, 2.869):
        add(supplies, "Taşıyıcı tekeri", haul.tyre(side, True), (5 + side * 1.075, 0.45, -23 + axle))
flatbed = add(supplies, "Dorse", haul.flatbed(False), (-4.9, 0, -21))
for side in (-1, 1):
    for z in (1.744, 2.869):
        wheel = add(supplies, "Dorse tekeri", haul.tyre(side, True), (side * 1.075, 0.45, z))
        wheel.parent = flatbed
for j, k in enumerate(FLUIDS):
    add(supplies, k, component("sedan", k), (j, 0.26, -10))
add(supplies, "Sehpa", support(1), (-0.57, 0, -10))
add(supplies, "Usta", person(False), (-1.41, 0, -10))
add(supplies, "Yolcu", person(True), (-2.16, 0, -10))
outside = group("09 / Yol ve çöl")
add(outside, "Kuzey yolu", desert(-1, 44, 1), (0, 0, -256))
add(outside, "Güney yolu", desert(0, 44, 1))
stops = group("10 / Yol tesisleri")
for k, name in enumerate(STOPS):
    g = Geo()
    building(g, 0, 0, 0, k)
    add(stops, name, g, (36, 0, 20 * k - 50))
rig = group("11 / Aydınlatma ve kamera")
for x in (-12, -4, 4, 12):
    for z in (-11, -6, -1, 4, 9):
        light = bpy.data.lights.new("Tavan", "AREA")
        light.energy = 480
        light.shape = "RECTANGLE"
        light.size = 3.46
        light.size_y = 0.53
        lamp = bpy.data.objects.new("Şerit", light)
        rig.objects.link(lamp)
        lamp.location = axes((x, 6.084, z))
sun = bpy.data.lights.new("Sabah", "SUN")
sun.energy = 3.35
obj = bpy.data.objects.new("Güneş", sun)
rig.objects.link(obj)
obj.rotation_euler = (0.49, -0.83, 0.38)
scene = bpy.context.scene
scene.world = bpy.data.worlds.new("Gökyüzü")
scene.world.color = (0.195, 0.279, 0.406)
camera = bpy.data.objects.new("Beş araç", bpy.data.cameras.new("Servis"))
rig.objects.link(camera)
camera.location = axes((-1.3, 3.35, -12.42))
camera.rotation_euler = (Vector(axes((0, 0.97, -4.97))) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 17
scene.camera = camera
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.shading.color_type = "MATERIAL"
        area.spaces.active.overlay.show_overlays = False
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(root / "assets" / "Dustbound.blend"), compress=True)
print("OBJECTS", len(bpy.data.objects), "MATERIALS", len(materials))
