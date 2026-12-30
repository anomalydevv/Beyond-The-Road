"""Editable Yelkovan R4, built in Blender. Run with --background --factory-startup."""
import json
import sys
from math import cos, pi, sin, tau
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from game.layout import SLOTS
from game.mesh import Geo

assets = root / "assets"
bpy.ops.wm.read_factory_settings(use_empty=True)
red, dark, carbon = 0xF53924, 0x12171E, 0x252D35
metal, chrome, gold, pearl = 0x505C69, 0xB3C1CA, 0xF4A623, 0xFFF3DE
origins = {"frame": (0, 0, 0), "fork": (0, 0.946, -0.445), **SLOTS["bike"]}
pieces = {key: Geo() for key in origins}


def shell(g, rows, color, tag=255):
    """Sections run from the nose to the tail, with separate chine and crown."""
    previous = None
    for z, y, width, height in rows:
        ring = [(width*x, y+h*height, z) for x, h in (
            (-0.7, -1), (0.7, -1), (1, -0.18), (0.93, 0.46), (0.64, 0.89),
            (0, 1), (-0.64, 0.89), (-0.93, 0.46), (-1, -0.18))]
        if previous:
            g.bridge(previous, ring, color, tag, False)
        else:
            g.face(ring[::-1], color, tag)
        previous = ring
    g.face(ring, color, tag)


def wheel(key, radius, width, rear):
    g = pieces[key]
    _, y, z = origins[key]

    def rim(profile, tint, tag=247, count=40):
        rings = [[(x, y+r*cos(tau*j/count), z+r*sin(tau*j/count)) for j in range(count)] for x, r in profile]
        for a, b in zip(rings, rings[1:]+rings[:1]):
            g.bridge(a, b, tint, tag, False)

    rim([(width*u, radius-v) for u, v in [(-.82,.091),(-1,.061),(-.92,.033),(-.57,.009),
                                          (-.23,.001),(.23,.001),(.57,.009),(.92,.033),(1,.061),(.82,.091)]],
        0x1C1C21, 246, 48)
    rim([(-width*.8,.208),(-width*.85,.235),(width*.85,.235),(width*.8,.208)], carbon)
    for s in (-1, 1):
        d = s*width
        rim([(d*.85,.218),(d*.85,.23),(d*.91,.23),(d*.91,.218)], red)
        x = s*(.089 if rear else .082)
        r = .108 if rear else .151
        rim([(x-.004,r-.038),(x-.004,r),(x+.004,r),(x+.004,r-.038)], chrome)
        for j in range(20):
            a = j*tau/20
            u, v = (r-.014)*cos(a), (r-.014)*sin(a)
            g.rod((x,y+u,z+v),(x+s*.005,y+u,z+v),.005,dark,5)
        for j in range(5):
            a = tau*j/5
            g.rod((0,y+.043*cos(a),z+.043*sin(a)),(s*.035,y+.217*cos(a+.39),z+.217*sin(a+.39)),
                  .019,metal,6,247,.013)
            g.rod((x,y,z),(x,y+(r-.02)*cos(a),z+(r-.02)*sin(a)),.013,metal,6,247)
    g.rod((-.119,y,z),(.119,y,z),.037,carbon,16)
    g.rod((-.153,y,z),(.153,y,z),.018,chrome,8,247)


wheel("wheel_0", .315, .071, False)
wheel("wheel_1", .326, .106, True)
g = pieces["frame"]
shell(g, [(-.992,.814,.065,.023),(-.895,.857,.207,.074),(-.752,.871,.273,.145),
          (-.642,.864,.316,.172),(-.46,.815,.285,.13),(-.33,.782,.192,.077)], red, 254)
shell(g, [(-.899,.9,.047,.021),(-.762,1.018,.151,.042),(-.61,1.12,.147,.018),
          (-.52,1.149,.116,.007)], 0x365066, 251)
shell(g, [(-.426,.823,.103,.13),(-.294,.867,.21,.168),(-.139,.866,.224,.163),
          (-.023,.833,.179,.11),(.071,.786,.113,.051)], red, 254)
shell(g, [(-.31,.244,.208,.064),(-.12,.227,.245,.084),(.195,.227,.2,.054),
          (.329,.256,.096,.018)], carbon)
shell(g, [(.02,.732,.119,.045),(.26,.726,.178,.054),(.443,.8,.206,.083),
          (.71,.881,.161,.07),(.969,.954,.082,.03)], red, 254)
shell(pieces['seat_0'], [(.031,.787,.114,.028),(.165,.785,.151,.042),
                         (.325,.799,.164,.045),(.439,.866,.146,.038)], dark, 246)
shell(g, [(.464,.884,.148,.025),(.715,.952,.128,.034),(.813,.964,.094,.019)], carbon, 246)
g.rod((0,1.018,-.16),(0,1.035,-.16),.058,chrome,16,247)
g.rod((0,1.034,-.16),(0,1.038,-.16),.043,dark,16)
g.rod((-.083,.948,.968),(.083,.948,.968),.017,0xFF1528,10,244)
g.chamfer(0,.98,-.577,.218,.102,.06,.014,dark)
g.box(0,.982,-.543,.179,.066,.008,0x172E42)
for i in range(14):
    g.box(-.075+i*.011,.993,-.537,.006,.019,.005,0x64FEE7 if i<10 else red,252)
g.lettering("R4",0,.965,-.536,.005,pearl)
g.rod((0,.38,.385),(0,.716,.229),.043,metal,12,247)
g.cable([(.052*sin(i*.68),.39+i*.0044,.388-i*.002+.052*cos(i*.68)) for i in range(65)],.009,gold)
for j in range(8):
    pieces['radiator'].box(0,.413+.036*j,-.351,.312,.024,.052,metal)
pieces['battery'].chamfer(0,.623,.28,.224,.146,.132,.018,carbon)
pieces['battery'].box(0,.7,.28,.227,.022,.136,red)
engine = pieces['motor']
engine.chamfer(0,.449,-.04,.416,.285,.39,.048,metal,247)
for i in range(5):
    engine.box(0,.55+.026*i,-.089,.397,.012,.266,carbon)
for j in range(4):
    x = (j-1.5)*.075
    g.cable([(x,.582,-.205),(x,.469,-.302),(x,.274,-.256),(x,.197,.012),(.209,.206,.252)],
            .027,0xAA7952,9,247)
g.rod((.194,.208,.22),(.254,.394,.708),.074,carbon,14,247,.089)
for y,z,x in [(.239,.3,.204),(.365,.63,.245),(.392,.704,.254)]:
    g.rod((x,y,z),(x+.003,y+.009,z+.022),.088,chrome,14,247)
g.rod((.254,.393,.712),(.264,.417,.777),.056,metal,14,247)
g.rod((.264,.417,.777),(.265,.419,.78),.046,dark,14)
fork = pieces["fork"]
for i, s in enumerate((-1,1)):
    def tube(a,b,r,color,tag=247,group=g):
        group.rod((s*a[0],*a[1:]),(s*b[0],*b[1:]),r,color,10,tag)

    def flank(coords, tint, tag=255):
        poly=[(s*x,y,z) for x,y,z in coords]
        g.face(poly if s==1 else poly[::-1], tint, tag)

    # Perimeter frame, swingarm and foot controls.
    tube((.167,.392,.196),(.119,.88,-.48),.052,carbon)
    tube((.158,.401,.2),(.137,.719,.382),.037,metal)
    tube((.164,.391,.183),(.126,.324,.716),.042,metal)
    tube((.147,.531,.236),(.126,.324,.716),.026,carbon)
    tube((.168,.444,.23),(.237,.336,.271),.022,chrome)
    tube((.169,.327,.269),(.328,.327,.269),.021,carbon)
    tube((.176,.449,.015),(.244,.449,.015),.12,carbon,247,engine)
    tube((.229,.449,.015),(.25,.449,.015),.082,0x84542F,247,engine)
    for j in range(6):
        a = j*tau/6
        y,z=.449+.101*cos(a),.015+.101*sin(a)
        tube((.242,y,z),(.251,y,z),.009,chrome,247,engine)
    # Angular split fairing, vents, pinstripe and winglets.
    flank([(.285,.946,-.63),(.22,.761,-.128),(.231,.568,-.235),(.256,.313,-.28),(.204,.603,-.444)],red,254)
    flank([(.256,.313,-.28),(.256,.168,-.072),(.217,.224,.301),(.239,.361,-.03),(.232,.568,-.235)],red,254)
    flank([(.271,.857,-.586),(.239,.734,-.143),(.244,.658,-.238),(.251,.688,-.431)],pearl)
    flank([(.269,.663,-.433),(.248,.635,-.239),(.27,.419,-.287)],dark)
    flank([(.267,.304,-.243),(.228,.25,.228),(.259,.207,.043)],pearl)
    flank([(.256,.813,-.726),(.372,.745,-.722),(.35,.749,-.566),(.261,.773,-.516)],carbon)
    tube((.243,.915,-.65),(.35,1.032,-.589),.013,carbon)
    g.chamfer(s*.358,1.046,-.583,.122,.073,.069,.022,carbon)
    g.box(s*.358,1.051,-.543,.089,.042,.008,0x87ADBF,247)
    lamp=pieces[f'lamp_{i}']
    tube((.043,.824,-.974),(.229,.903,-.846),.032,dark,255,lamp)
    tube((.045,.828,-1.003),(.238,.922,-.859),.012,0xC3F7FA,245,lamp)
    tube((.046,.819,-1.002),(.147,.824,-.962),.01,0xC3F7FA,245,lamp)
    tube((.12,.92,-.46),(.119,.31,-.717),.03,chrome,247,fork)
    tube((.12,.936,-.462),(.12,.555,-.618),.038,gold,247,fork)
    tube((.119,.31,-.717),(.119,.427,-.664),.039,carbon,247,fork)
    fork.chamfer(.112*s,.375,-.604,.059,.127,.07,.021,red)
    tube((.029,.954,-.446),(.239,.98,-.406),.024,metal,247,fork)
    tube((.207,.978,-.419),(.368,.975,-.375),.023,dark,246,fork)
    tube((.212,.994,-.434),(.346,1.001,-.449),.009,chrome,247,fork)
    tube((.35,.976,-.378),(.375,.976,-.37),.025,gold,247,fork)
g.cable([(-.127,.496,.0),(-.127,.421,.71),(-.127,.25,.74),(-.127,.315,.041)],
            .011,metal,6,247)
shell(fork,[(-1.002,.548,.065,.012),(-.871,.648,.094,.021),(-.715,.669,.091,.02),
            (-.542,.628,.076,.016)],red,254)
# Each Blender object pivots at its game socket. Export the evaluated mesh so
# subsequent changes to materials and geometry remain editable in the source.
def xyz(v):
    return Vector((v[0],-v[2],v[1]))


materials = {}
panels = {}
for name, geo in pieces.items():
    origin = xyz(origins[name])
    verts, faces, palette, ids = {}, [], [], []
    for j in range(0,len(geo.v),9):
        col = tuple(geo.c[j//3*4:j//3*4+4])
        face = [verts.setdefault(tuple(xyz(geo.v[k:k+3])-origin),len(verts)) for k in range(j,j+9,3)]
        if len(set(face))!=3:
            continue
        faces.append(face)
        if col not in palette:
            palette.append(col)
        ids.append(palette.index(col))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(list(verts), [], faces)
    for col in palette:
        if col not in materials:
            mat = bpy.data.materials.new("R4 %02X%02X%02X • %s" % col)
            mat.diffuse_color = [*(pow(n/255,2.2) for n in col[:3]), .54 if col[3] == 251 else 1.]
            mat.metallic = .72 if col[3]==247 else .12
            mat.roughness = .3 if col[3] in (247,254) else .56
            mat["rgba"] = col
            materials[col] = mat
        mesh.materials.append(materials[col])
    mesh.polygons.foreach_set("material_index",ids)
    mesh.update()
    obj = bpy.data.objects.new(name,mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = origin

bpy.context.view_layer.update()
deps = bpy.context.evaluated_depsgraph_get()
for obj in bpy.context.scene.objects:
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    vertices = [[round(i,5) for i in (v.co.x,v.co.z,-v.co.y)] for v in mesh.vertices]
    triangles = [[*tri.vertices,tri.material_index] for tri in mesh.loop_triangles if tri.area>1e-9]
    panels[obj.name] = [vertices,triangles,[list(m["rgba"]) for m in mesh.materials]]
    evaluated.to_mesh_clear()
for area in bpy.context.screen.areas:
    if area.type == 'VIEW_3D':
        space = area.spaces.active
        space.shading.color_type = 'MATERIAL'
        space.region_3d.view_distance = 3.45
        space.region_3d.view_location = (0,0,.64)
        space.region_3d.view_rotation = Vector((-3,4,-1.5)).to_track_quat('-Z','Y')
(assets / "bike.json").write_text(json.dumps(panels,separators=(",",":")),encoding="utf8")
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(assets / "YelkovanR4.blend"), compress=True)
print("Yelkovan R4",sum(len(p[1]) for p in panels.values()),"triangles")
