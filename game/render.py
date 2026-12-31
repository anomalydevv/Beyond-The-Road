from functools import lru_cache
from math import atan2, hypot, cos, pi, sin, tan
from random import Random
from pathlib import Path
from time import perf_counter

import pyray as r

from . import art, customs, haul, lighting, ragdoll, sport, survival, vehicles, weather
from .actors import BONE_ROWS, pose, rider_pose, segment, skin, soft_palette
from .interaction import attached, seat_eye
from .layout import (
    FACTORY,
    MODELS,
    PROFILE,
    ROOF,
    SLOTS,
    seat_base,
    service_lid,
    brake_lever,
    barricades,
    bike_transform,
    body_point,
    cabin,
    clamp,
    dist,
    ground,
    hinged_pose,
    hit,
    leaf,
    nearby,
    obstacles,
    part,
    road,
    rotate,
    stop,
    world,
)
from .mesh import Geo, unit
from .sim import sticker_preview
from .weapons import MUZZLE


@lru_cache(maxsize=48)
def fallen_skin(nodes):
    parts = list(ragdoll.fallen_pose(nodes))
    data = [v for row in soft_palette(parts) for v in row]
    return parts[1:3], data


def bike_contacts(c, seed):
    """Ground shadows in bike-local metres, based on the actual fork and tyre positions."""
    for slot in ("wheel_0", "wheel_1", "frame"):
        if slot == "frame":
            u, v, j = 0, 0.31, -0.04
            fade = 0.74
        elif slot in c["parts"]:
            u, v, j = SLOTS["bike"][slot]
            if slot == "wheel_0":
                u, j = rotate(u, j + .445, c["turn"])
                j -= .445
            # Contact at the tyre tread, not directly below the hub when leaning.
            v, fade = 0, .36
        else:
            yield OFF
            continue
        x, y, z = body_point(c, u, v, j)
        dx, dz = rotate(x - c["x"], z - c["z"], -c["a"])
        gap = max(0, y - ground(x, z, seed))
        yield dx, dz, clamp(1 - gap / fade, 0, 1), gap


def matrix(x, y, z, a=0, p=0, b=0):
    # Clockwise yaw, nose-up pitch, lateral roll.
    c, s = cos(a), sin(a)
    h, j = cos(p), sin(p)
    u, v = cos(b), sin(b)
    return r.Matrix(
        c * u - s * j * v,
        -c * v - s * j * u,
        -s * h,
        x,
        h * v,
        h * u,
        -j,
        y,
        s * u + c * j * v,
        -s * v + c * j * u,
        c * h,
        z,
        0,
        0,
        0,
        1,
    )


def upload(g):
    m = r.Mesh()
    m.vertexCount = len(g.v) // 3
    m.triangleCount = m.vertexCount // 3
    for field, data, ctype in [
        *(([("texcoords", g.uv, "float *")]) if hasattr(g, "uv") else []),
        ("vertices", g.v, "float *"),
        ("normals", g.n, "float *"),
        ("colors", g.c, "unsigned char *"),
    ]:
        size = len(data) * data.itemsize if field != "colors" else len(data)
        buf = r.mem_alloc(size)
        r.ffi.memmove(buf, r.ffi.from_buffer(data), size)
        setattr(m, field, r.ffi.cast(ctype, buf))
    r.upload_mesh(m, False)
    return m


def col(c, a=255):
    return r.Color(c >> 16, (c >> 8) & 255, c & 255, a)


def separate(g):
    """Only split meshes containing glass, and only on first upload."""
    if g.c and g.c[3] in (218, 219):
        return None, upload(g)
    if 251 not in g.c[3::4] and 226 not in g.c[3::4]:
        return upload(g), None
    solid, pane = Geo(), Geo()
    for j in range(0, len(g.v), 9):
        k = j // 3 * 4
        target = pane if g.c[k + 3] in (251, 226) else solid
        target.v.extend(g.v[j : j + 9])
        target.n.extend(g.n[j : j + 9])
        target.c.extend(g.c[k : k + 12])
    return upload(solid) if solid.v else None, upload(pane)


def resting(g):
    """Offset grip and floor position using the actual mesh bounds, including handles."""
    spans = [(min(g.v[i::3]), max(g.v[i::3])) for i in range(3)]
    (left, right), (bottom, top), (front, back) = spans
    return (
        (left + right) * 0.5,
        (top + bottom) * 0.5,
        (front + back) * 0.5,
        -bottom,
        right - left,
        back - front,
    )


def shader(vs, fs):
    obj = r.load_shader_from_memory(vs or r.ffi.NULL, fs)
    if obj.id == r.rl_get_shader_id_default() or not obj.id:
        raise RuntimeError("Işık programı ekran kartında derlenemedi")
    if vs:
        obj.locs[9] = r.get_shader_location(obj, "matModel")
    return obj


OFF = (0.0, 0.0, 0.0, 0.0)


def photo_texture(name):
    path = Path(__file__).resolve().parents[1] / "assets" / f"{name}.png"
    data = path.read_bytes()
    # Some supplied .png files contain JPEG bytes.
    image = r.load_image_from_memory(".jpg" if data.startswith(b"\xff\xd8") else ".png", data, len(data))
    if not image.data:
        raise ValueError(f"Çıkartma okunamadı • {path.name}")
    try:
        tex = r.load_texture_from_image(image)
        if not tex.id:
            raise ValueError(f"Çıkartma yüklenemedi • {path.name}")
        r.gen_texture_mipmaps(tex)
        r.set_texture_filter(tex, r.TEXTURE_FILTER_TRILINEAR)
        r.set_texture_wrap(tex, r.TEXTURE_WRAP_CLAMP)
        return tex
    finally:
        r.unload_image(image)


class Scene:
    def __init__(self):
        self.shader = shader(lighting.VS, lighting.FS)
        self.sky = shader(lighting.SKY_VS, lighting.SKY)
        self.rear = shader(lighting.VS, lighting.REAR)
        self.rear_material = r.load_material_default()
        self.rear_material.shader = self.rear
        self.rain = shader(lighting.RAIN_VS, lighting.RAIN_FS)
        self.rain_material = r.load_material_default()
        self.rain_material.shader = self.rain
        self.mirror = None
        self.wide_mirror = False
        self.last_view = None
        self.mirror_frame = 0
        self.shader.locs[r.SHADER_LOC_MAP_NORMAL] = r.get_shader_location(self.shader, "rearView")
        self.shader.locs[r.SHADER_LOC_MAP_ROUGHNESS] = r.get_shader_location(self.shader, "stickerMap")
        self.photos = {name: photo_texture(name) for name in customs.PHOTOS}
        self.depth = shader(lighting.VS, lighting.DEPTH)
        self.material = r.load_material_default()
        self.depth_material = r.load_material_default()
        self.material.shader = self.shader
        # A single small seamless lookup replaces four noise hashes per sample.
        raw = Random(78).randbytes(256 * 256)
        img = r.Image(r.ffi.from_buffer(raw), 256, 256, 1, r.PIXELFORMAT_UNCOMPRESSED_GRAYSCALE)
        self.grain = r.load_texture_from_image(img)
        r.set_texture_filter(self.grain, r.TEXTURE_FILTER_BILINEAR)
        r.set_texture_wrap(self.grain, r.TEXTURE_WRAP_REPEAT)
        self.material.maps[1].texture = self.grain
        self.shader.locs[r.SHADER_LOC_MAP_METALNESS] = r.get_shader_location(self.shader, "noiseMap")
        self.depth_material.shader = self.depth
        self.target = None
        self.surface = None
        self.prepass = r.load_material_default()
        self.previous_shadow = None
        self.mesh = {}
        self.paused_image = None
        self.scale_step = 0
        self.slow = 0
        self.fast = 0
        self.profile = None
        self.pending = None
        self.last_tile = None
        r.rl_set_clip_planes(0.045, 2400.0)
        self.bounds = {}
        self.origin = 0
        self.locs = {}

    def uniform(self, k, *v, program=None):
        prog = program if program is not None else self.shader
        key = prog.id, k
        if key not in self.locs:
            self.locs[key] = r.get_shader_location(prog, k)
        r.set_shader_value(prog, self.locs[key], r.ffi.new("float[]", v), 3)

    def bind_skin(self, mat, program):
        data = self.skins.get(id(mat))
        if data is not None:
            key = program.id, "bones[0]"
            if key not in self.locs:
                self.locs[key] = r.get_shader_location(program, key[1])
            r.set_shader_value_v(program, self.locs[key], data, r.SHADER_UNIFORM_VEC4, BONE_ROWS)

    def release(self, key):
        for mesh in self.mesh.pop(key):
            if mesh is not None:
                r.unload_mesh(mesh)

    def clear(self):
        for key in list(self.mesh):
            self.release(key)
        r.unload_material(self.prepass)
        if self.paused_image:
            r.unload_texture(self.paused_image[0])
        self.material.maps[1].texture = r.Texture()
        self.material.maps[3].texture = r.Texture()
        for tex in self.photos.values():
            r.unload_texture(tex)
        r.unload_texture(self.grain)
        if self.surface:
            r.unload_render_texture(self.surface)
        if self.target:
            self.material.maps[0].texture = r.Texture()
            r.unload_render_texture(self.target)
        if self.mirror:
            self.material.maps[2].texture = r.Texture()
            r.unload_render_texture(self.mirror)
        for mat in (self.material, self.depth_material, self.rear_material, self.rain_material):
            mat.shader = r.Shader()
            r.unload_material(mat)
        for p in (self.shader, self.sky, self.depth, self.rear, self.rain):
            r.unload_shader(p)

    def prepare(self, kind, args=()):
        key = kind, args
        if key not in self.mesh:
            g = kind(*args)
            if kind is art.component:
                self.bounds[args] = resting(g)
            self.mesh[key] = separate(g)
        return self.mesh[key]

    def draw(self, kind, args, x, y, z, a=0, p=0, b=0, parent=None, lights=OFF, cast=True):
        solid, pane = self.prepare(kind, args)
        m = matrix(x, y, z - (0 if parent is not None else self.origin), a, p, b)
        if parent is not None:
            m = r.matrix_multiply(m, parent)
        if solid is not None:
            if kind in (shadow, halo):
                self.decals.append((solid, m))
            else:
                self.opaque.append((solid, m, lights))
                if cast and self.res and abs(m.m12 - self.focus[0]) < 33 and abs(m.m14 - self.focus[2]) < 33:
                    self.casters.append((solid, m))
        if pane is not None:
            d = (self.eye[0] - m.m12) ** 2 + (self.eye[1] - m.m13) ** 2 + (self.eye[2] - m.m14) ** 2
            self.panes.append((d, pane, m))

    def camera(self, w, me, third, fov, shake):
        x, y, z, a, l = me["x"], me["y"] + me["height"], me["z"], me["a"], me["look"]
        if fall := me.get("fall"):
            # Look across the trajectory so the bike doesn't hide its rider.
            a -= fall["side"] * 1.21 * (1 - fall.get("stand", 0)**2)
            y, l = me["y"] + .78, -.35
            blocks = list(obstacles(w, z))
            for _ in range(16):
                nx, nz = x - sin(a)*.28, z + cos(a)*.28
                if any(hit(nx, nz, b, .12) for b in blocks):
                    break
                x, y, z = nx, max(y+.102, ground(nx, nz, w["seed"])+.4), nz
        follow = me["car"]
        if me.get("dead") and me.get("crash_until", 0) > w["tick"]:
            follow = me.get("last_car")
            third = True
        if follow and follow in w["cars"]:
            c = w["cars"][follow]
            if third or c.get("motion"):
                x, y, z = c["x"], c["y"] + 1.45, c["z"]
                if c.get("motion"):
                    x, y, z = body_point(c, 0, cabin(c["model"])[2]*.5, 0)
                    y += .7
                l = clamp(l - 0.26, -1.12, 0.18)
                blocks = list(obstacles(w, z))
                if c["model"] == "truck":
                    y += 0.62
                if me["seat"] == ROOF:
                    y = c["y"] + cabin(c["model"])[2] + 1.38
                steps = 43 if c.get("trailer") else 31 if c["model"] == "truck" else 16 if c["model"] == "bike" else 23
                for i in range(1, steps):
                    nx = x - sin(a) * cos(l) * 0.36
                    ny = y - sin(l) * 0.36
                    nz = z + cos(a) * cos(l) * 0.36
                    if any(hit(nx, nz, h, 0.15) for h in blocks) or ny < ground(nx, nz, w["seed"]) + 0.25:
                        break
                    x, y, z = nx, ny, nz
            else:
                x, y, z = seat_eye(c, me["seat"], me["look"])
                if c["model"] == "bike":
                    l += c.get("wheelie", 0.0) * 0.34 - 0.096
                if not me["hold"]:
                    l -= 0.054
                    if shake:
                        l += c["pitch"]
        aboard = w["cars"].get(me["car"] or me.get("cabin"))
        if aboard and shake and aboard.get("shake", 0) and not third and not me["hold"] and not aboard.get("motion"):
            kick = rocking(aboard)
            l += kick * 0.44
            x += cos(a) * kick * 0.36
            z += sin(a) * kick * 0.36
        self.origin = round(z / 256) * 256 if abs(z) > 512 else 0
        return r.Camera3D(
            (x, y, z - self.origin),
            (x + sin(a) * cos(l), y + sin(l), z - self.origin - cos(a) * cos(l)),
            (0, 1, 0),
            fov,
            0,
        ), l

    def sticker(self, name, model, panel):
        tex = self.photos[name]
        return (name, *customs.projection(model, panel, tex.width / tex.height))

    def car(self, c, range_to_car, hide_mirror=False, swivel=0):
        x, y, z, a = c["x"], c["y"], c["z"], c["a"]
        m = c["model"]
        _, w, l, *_ = MODELS[m]
        p, b = c["pitch"], c["roll"] + c["flip"] + rocking(c)
        lamps = (
            float(c["lights"]),
            1.0 if c["brake"] else 0.466 if c["lights"] else 0.0,
            float(c["running"] and c["gear"] < 0),
            c.get("rust", {}).get("body", 1.0),
        )
        if m == "bike":
            x, y, z, a, p, b = bike_transform(c)
            parent = matrix(x, y, z - self.origin, a, p, b)
            self.draw(art.chassis, (m,), 0, 0, 0, parent=parent, lights=lamps + customs.finish(c))
            fork = r.matrix_multiply(matrix(0, .946, -.445, c["turn"]), parent)
            self.draw(art.component, (m, "fork"), 0, 0, 0, parent=fork, lights=lamps + customs.finish(c))
            for slot in c["parts"]:
                u, v, j = SLOTS[m][slot]
                model = parent
                if slot == "wheel_0":
                    model, v, j = fork, v-.946, j+.445
                spin = c["spin"] if slot.startswith("wheel") else 0
                self.draw(art.component, (m, slot), u, v, j, p=spin, parent=model, lights=lamps)
            if c is not self.near_car and range_to_car < 55 and not c.get("motion"):
                for (dx, dz, strength, _), size in zip(bike_contacts(c, self.seed),
                                                      ((.29, .5), (.34, .52), (.68, 1.19))):
                    if strength > .25:
                        sx, _, sz = world(c, dx, 0, dz)
                        self.draw(shadow, size, sx, ground(sx, sz, self.seed), sz, a, c["pitch"], cast=False)
            return
        self.draw(
            art.chassis,
            (m,) if range_to_car < 43 else (m, False),
            x,
            y,
            z,
            a,
            p,
            b,
            lights=lamps + customs.finish(c),
        )
        parent = matrix(x, y, z - self.origin, a, p, b)
        if ROOF in c["parts"] and range_to_car < 100:
            self.draw(expedition, ("swivel",), *seat_base(m, ROOF), swivel, parent=parent)
        front = cabin(m)[0]
        waist = PROFILE[m][2]
        if range_to_car < 32:
            self.draw(vehicles.dome_lamp, (bool(c.get("dome")),), *vehicles.dome_position(m),
                      parent=parent, cast=False)
            if not hide_mirror:
                self.draw(vehicles.centre_mirror, (m,), *vehicles.mirror_position(m)[:3], parent=parent)
            pivot, angle, _ = brake_lever(c)
            self.draw(vehicles.parking_base, (), *pivot, parent=parent)
            self.draw(vehicles.parking_handle, (), *pivot, p=angle, parent=parent)
            steer = matrix(-0.43, waist - 0.121, front + 0.484, 0, -0.316)
            self.draw(
                vehicles.steering,
                (m in ("sport", "poyraz"),),
                0,
                0,
                0,
                0,
                0,
                -c["turn"] * 4,
                r.matrix_multiply(steer, parent),
            )
            for u, t in ((-0.516, min(1, abs(c["speed"]) / 56)), (-0.344, c["rpm"] / 7000)):
                self.draw(needle, (), u, waist + 0.025, front + 0.347, 0, 0, 2.25 - t * 4.5, parent)
        for s, (u, v, j) in SLOTS[m].items():
            k = part(s)
            if s not in c["parts"]:
                if k == "wheel" and range_to_car < 45:
                    self.draw(
                        vehicles.support, (-1 if u < 0 else 1, m == "truck"), u * 0.91, 0, j, parent=parent
                    )
                continue
            ang = tilt = 0
            if k == "door":
                ang = c["open"].get(s, 0) * (1.28 if u < 0 else -1.28)
            elif k in ("trunk", "hood", "rear"):
                u, v, j, tilt = hinged_pose(c, s)
            elif k == "wheel":
                v += c["travel"][int(s[-1])]
                tilt = c["spin"]
                if j < 0:
                    ang = c["turn"]
            elif (
                k in ("battery", "motor", "radiator")
                and (lid := service_lid(m, k)) in c["parts"] and c["open"].get(lid, 0) == 0
                and not c["flip"] and not (m == "poyraz" and k == "motor")
                or k == "seat"
                and range_to_car > 58
            ):
                continue
            tint = (
                *lamps[:2],
                float(int(s[-1])) * 3.128 if k == "door" else lamps[2],
                c.get("rust", {}).get(s, 1.0),
            )
            if k in ("door", "hood", "trunk", "rear"):
                photo = c.get("stickers", {}).get(s)
                tint += customs.finish(c, k == "door" and not photo)
                if photo in customs.PHOTOS:
                    tint += self.sticker(photo, m, s)
            kind = vehicles.road_wheel if k == "wheel" and range_to_car > 32 else art.component
            args = (c.get("engine_model", m), s, c.get("cylinders", FACTORY[m]), c.get("diesel", False)) if k == "motor" else (m, s)
            self.draw(kind, args, u, v, j, ang, tilt, 0, parent, lights=tint)
        if range_to_car < 54:
            facing = (self.eye[0] - x) * sin(a) - (self.eye[2] + self.origin - z) * cos(a)
            if c["lights"] and facing > l * 0.5 + 0.19:
                for slot in ("lamp_0", "lamp_1"):
                    if slot in c["parts"]:
                        sx, sy, sz = SLOTS[m][slot]
                        self.draw(halo, (False,), sx, sy, sz - 0.187, parent=parent)
            if lamps[1] > 0 and facing < -l * 0.5 - 0.18:
                for i in (-1, 1):
                    self.draw(
                        halo,
                        (True,),
                        i
                        * (0.856 if m == "truck" else w / 2 - (0.286 if m in ("sedan", "sport", "poyraz") else 0.125)),
                        0.674 if m == "truck" else 0.662 if m in ("sport", "poyraz") else 0.77,
                        l / 2 + 0.11,
                        parent=parent,
                    )
        if c.get("pop", 0) > 0 and range_to_car < 80:
            if m == "truck":
                for side in (-1, 1):
                    self.draw(flame, (True,), side * 0.982, 3.72, 1.689, parent=parent)
            else:
                self.draw(flame, (False,), -0.54, 0.28, l * 0.5 + 0.08, parent=parent)
        if c is not self.near_car and not c.get("motion"):
            self.draw(
                shadow, (w * 1.46, l * 1.27), x, ground(x, z, self.seed), z, a, p * 0.79, c["roll"] * 0.6
            )

    def encounters(self, w, me):
        time = w["tick"] / 60
        light = OFF
        for camp in w.get("camps", {}).values():
            if dist(camp, me) > 205:
                continue
            x, z, side = camp["x"], camp["z"], camp["side"]
            for u, v, _, _, angle in barricades(camp):
                self.draw(expedition, ("stakes",), u, ground(u, v, self.seed), v, angle)
            if camp["members"]:
                for offset in (-5, 4):
                    u, v = x + side * 1.71, z + offset
                    self.draw(expedition, ("standard",), u, ground(u, v, self.seed), v, -side * pi / 2)
            u, v = x + side * 4.92, z - 2.69
            y = ground(u, v, self.seed)
            self.draw(expedition, ("firepit",), u, y, v)
            if camp["members"]:
                light = u, y + 0.87, v - self.origin, 2.1 + 0.37 * sin(10 * time)
                for j in range(7):
                    a = j * 2.4
                    self.draw(flame, (True,), u + 0.25 * cos(a), y + 0.22 + 0.11 * sin(11 * time + a),
                              v + 0.25 * sin(a), a + time, sin(a + time * 6) * 0.45, cast=False)
        self.uniform("firepit", *light)
        t = w.get("tornado")
        if t and dist(t, me) < 380:
            x, z = t["x"], t["z"]
            y = ground(x, z, self.seed)
            for outer in (False, True):
                self.draw(funnel, (outer,), x, y, z, cast=False)
            for j in range(round(3 * t["strength"])):
                angle = time * t["side"] * (1.4 + j * 0.37)
                self.draw(debris, (), x, y + 1.2 * sin(angle) + j * 1.2, z, angle, cast=False)

    def items(self, w, me):
        for drop in w.get("cash_drops", {}).values():
            if dist(drop, me) < 55:
                y = drop["y"] + 0.29 + 0.055 * sin(w["tick"] * 0.044)
                self.draw(banknotes, (), drop["x"], y, drop["z"], w["tick"] * 0.022)
        carried = {p["hold"] for p in w["people"].values()}
        pours = {p["hold"]: p["pour"] for p in w["people"].values() if p.get("pour")}
        necks = {}
        for i, o in w["items"].items():
            if dist(o, me) > 65:
                continue
            if i == me["hold"] and o["slot"] in customs.STICKERS:
                continue
            args = o["model"], o["slot"]
            if "blast" in o:
                for j in range(8):
                    self.draw(flame, (False,), o["x"], o["y"], o["z"], j * 0.785, -0.4)
                continue
            if o.get("panel") and o.get("weld"):
                car = w["cars"].get(o["weld"][1])
                if car:
                    parent = matrix(car["x"], car["y"], car["z"] - self.origin, car["a"],
                                    car["pitch"], car["roll"] + car["flip"] + rocking(car))
                    if car["model"] == "bike":
                        x, y, z, a, pitch, roll = bike_transform(car)
                        parent = matrix(x, y, z-self.origin, a, pitch, roll)
                    scale = 0.38 if car["model"] == "bike" else 0.68
                    mount = matrix(*o["weld"][2:5])
                    local = r.matrix_multiply(r.matrix_scale(scale, scale, scale), mount)
                    self.draw(art.component, (*args, bool(o.get("on"))), 0, 0, 0,
                              parent=r.matrix_multiply(local, parent))
                    continue
            if o["slot"] in ("switch", "spot"):
                args += (bool(o.get("active") or o.get("on")),)
            if o.get("active") and o["slot"] in ("jet", "rocket"):
                self.draw(
                    flame,
                    (False,),
                    0,
                    0,
                    0.5,
                    parent=matrix(o["x"], o["y"], o["z"] - self.origin, o["a"], o.get("tilt", 0)),
                )
            if o["slot"] == "motor":
                args += (o.get("cylinders", FACTORY[o["model"]]),)
            if o.get("diesel"):
                args = (o["model"], o["slot"], o.get("cylinders"), True)
            self.prepare(art.component, args)
            u, v, j, dy, width, depth = self.bounds[args]
            x, y, z, a = o["x"], o["y"], o["z"], o["a"]
            tilt = o.get("tilt", 0)
            if (i in carried or o.get("weld")) and o["slot"] in survival.GUNS:
                owner = next((p for p in w["people"].values() if p["hold"] == i), None)
                if w["tick"] - (owner or o).get("shot", -100) < 3:
                    length = MUZZLE[o["slot"]]
                    self.draw(
                        flame,
                        (False,),
                        0,
                        0.014,
                        -length,
                        pi,
                        0,
                        0,
                        parent=matrix(x, y, z - self.origin, a, tilt),
                    )
                self.draw(art.component, args, x, y, z, a, tilt)
                continue
            roll = o.get("roll", 0)
            half_height = dy + v
            wheel = o["slot"].startswith("wheel")
            if wheel:
                v, j = rotate(v, j, tilt)
                u, v = rotate(u, v, roll)
            else:
                u, v = rotate(u, v, roll)
                v, j = rotate(v, j, tilt)
            y -= v
            if not (i in carried or o.get("weld") or o.get("stowed") or "launch" in o):
                if not o.get("cargo"):
                    self.draw(
                        shadow, (width * 1.20 + 0.29, depth * 1.21 + 0.29), x, ground(x, z, w["seed"]), z, a
                    )
                height = half_height * abs(cos(roll)) + width * 0.5 * abs(sin(roll))
                if not wheel:
                    height = height * abs(cos(tilt)) + depth * 0.5 * abs(sin(tilt))
                y += height + 0.007
            x, z = x - u * cos(a) + j * sin(a), z - j * cos(a) - u * sin(a)
            if pours and o["slot"] in ("fuel", "coolant", "oil"):
                cx, cy = rotate(0.122, 0.298, roll)
                cy, cz = rotate(cy, 0, tilt)
                cx, cz = rotate(cx, cz, a)
                necks[i] = x + cx, y + cy, z + cz
            parent = None
            if wheel and roll:
                # Spin around the axle even when the wheel is lying flat.
                parent = matrix(x, y, z - self.origin, a, 0, roll)
                x = y = z = a = roll = 0
            tint = (0.0, 0.0, 0.0, o.get("rust", 1.0))
            if o.get("paint") or o.get("sticker") in self.photos:
                tint += customs.finish(o)
            if o.get("sticker") in self.photos:
                tint += self.sticker(o["sticker"], o["model"], o["slot"])
            self.draw(art.component, args, x, y, z, a, tilt, roll, parent, lights=tint)
        for key, slot, ident, mode in pours.values():
            start = necks.get(ident)
            if not start or (mode in ("drain", "fill") and key not in w["cars"]):
                continue
            end = necks.get(key) if mode in ("send", "take") else attached(w["cars"][key], slot)
            if not end:
                continue
            if mode in ("drain", "take"):
                start, end = end, start
            dx, dy, dz = (b - a for a, b in zip(start, end))
            length = hypot(dx, dy, dz)
            if 0.01 < length < 1.6:
                x, y, z = start
                frame = matrix(x, y, z - self.origin, atan2(dx, -dz), -atan2(hypot(dx, dz), dy))
                parent = r.matrix_multiply(r.matrix_scale(1, length, 1), frame)
                self.draw(transfer_tube, (slot,), 0, 0, 0, parent=parent, cast=False)
                self.draw(transfer_tube, ("bubble",), 0, (w["tick"] % 24) / 24, 0, parent=parent, cast=False)

    def fallen(self, w, me):
        for body in w.get("bodies", {}).values():
            if dist(body, me) > 58:
                continue
            nodes = body["nodes"]
            age = (w["tick"] - body["born"]) / ragdoll.LIFETIME
            root = matrix(body["x"], body["y"], body["z"] - self.origin, body["a"])
            shaft = ragdoll.bone("club", nodes[12], nodes[11], 0.8)
            handle = ragdoll.mix(nodes[11], nodes[12], 0.13 / 0.8)
            local = r.quaternion_to_matrix(r.Quaternion(*shaft[2]))
            local.m12, local.m13, local.m14 = handle
            local.m13 -= 0.21 * clamp((age - 0.75) * 4, 0, 1)
            self.draw(club, (), 0, 0, 0, parent=r.matrix_multiply(local, root))
            eyes, data = fallen_skin(tuple(map(tuple, nodes)))
            self.draw(skin, (False, True), 0, 0, 0, parent=root)
            self.skins[id(self.opaque[-1][1])] = r.ffi.new("float[]", data + [age, 0, 0, 0])
            if age < 0.44 and dist(body, me) < 24:
                scale = min(1, (0.44 - age) * 8)
                for name, pos, rotation, _ in eyes:
                    local = r.matrix_multiply(
                        r.matrix_scale(scale, scale, scale), r.quaternion_to_matrix(r.Quaternion(*rotation))
                    )
                    local.m12, local.m13, local.m14 = pos
                    self.draw(segment, (name,), 0, 0, 0, parent=r.matrix_multiply(local, root))

    def trailer(self, w, t, near):
        x, y, z, a, p = t["x"], t["y"], t["z"], t["a"], t["pitch"]
        tow = w["cars"].get(t["tow"], {})
        self.draw(
            haul.enclosed if t.get("box") else haul.flatbed,
            (bool(tow), bool(t.get("vehicle"))) if t.get("box") else (bool(tow),),
            x,
            y,
            z,
            a,
            p,
            lights=(0.0, 1.0 if tow.get("brake") else 0.44 if tow.get("lights") else 0.0, 0.0, 0.0)
            + customs.finish(t),
        )
        parent = matrix(x, y, z - self.origin, a, p)
        if t.get("box"):
            if t["ramp"]:
                foot = t.get("foot_y", y)
                top = haul.deck_height(t, haul.HINGE, foot)
                drop = top - foot
                slope = atan2(drop, haul.RAMP_RUN)
                stretch = hypot(drop, haul.RAMP_RUN) / haul.RAMP_LENGTH
                hx, _, hz = world(t, 0, 0, haul.HINGE)
                hinge = matrix(hx, top, hz - self.origin, a)
                transform = r.matrix_multiply(r.matrix_scale(1, 1, stretch), matrix(0, 0, 0, 0, slope))
                self.draw(haul.ramp, (True,), 0, 0, 0, parent=r.matrix_multiply(transform, hinge),
                          lights=OFF + customs.finish(t))
            else:
                self.draw(haul.ramp, (False,), 0, haul.DECK, haul.HINGE, 0, -pi / 2, parent=parent,
                          lights=OFF + customs.finish(t))
        for side in (-1, 1):
            for j in (1.744, 2.869):
                self.draw(haul.tyre, (side, near), side * 1.075, 0.45, j, 0, t["spin"], 0, parent)
        self.draw(shadow, (3.34, 8.16), x, ground(x, z, w["seed"]), z, a, p)

    def rear_pass(self, c, level, sun, day, own, trailer, clouds):
        if not c or c["flip"]:
            self.uniform("mirrors", *OFF)
            self.mirror_frame = 0
            self.last_view = None
            return
        m = c["model"]
        self.uniform("mirrors", 1.0, vehicles.mirror_position(m)[3], PROFILE[m][2] - 0.413 + 0.119, 0.0)
        reverse = c["gear"] < 0
        mode = (c.get("trailer", ""), reverse, m, level, self.wide_mirror)
        self.mirror_frame = (self.mirror_frame + 1) % (
            (3, 2, 1)[level] if reverse or self.wide_mirror else (6, 3, 2)[level]
        )
        if self.mirror_frame and self.mirror and mode == self.last_view:
            return
        self.last_view = mode
        width, height = ((320, 100), (576, 180), (768, 240))[level]
        if self.mirror is None or self.mirror.texture.width != width:
            if self.mirror:
                self.material.maps[2].texture = r.Texture()
                r.unload_render_texture(self.mirror)
            self.mirror = r.load_render_texture(width, height)
            r.set_texture_filter(self.mirror.texture, r.TEXTURE_FILTER_BILINEAR)
            self.material.maps[2].texture = self.mirror.texture
        carrier = trailer or c
        heading = carrier["a"]
        tail = (haul.HINGE if trailer.get("box") else 3.57) if trailer else MODELS[m][2] * 0.5
        high = (2.56 if trailer.get("box") else 1.87) if trailer else PROFILE[m][2] + 0.46
        x, y, z = world(carrier, 0, high - tail * sin(carrier["pitch"]), tail + 0.23)
        z -= self.origin
        dip = (0.47 if reverse else 0.114) + sin(carrier["pitch"])
        fov = 51 if reverse else 34
        if reverse:
            width_m = haul.box(trailer)[2] if trailer else MODELS[m][1]
            self.parking = (high, dip, width_m, tan(fov * pi / 360))
        camera = r.Camera3D((x, y, z), (x - sin(heading), y - dip, z + cos(heading)), (0, 1, 0), fov, 0)
        r.begin_texture_mode(self.mirror)
        r.clear_background(col(0x101E35))

        def tint(clear, rain):
            return tuple(
                int((1 - clouds) * v * day + clouds * q * (0.18 + 0.82 * day)) for v, q in zip(clear, rain)
            )

        sky = tint((92, 145, 174), (66, 85, 104))
        sand = tint((232, 210, 169), (143, 168, 191))
        r.draw_rectangle_gradient_v(0, 0, width, int(height * 0.61), r.Color(*sky, 255), r.Color(*sand, 255))
        r.begin_mode_3d(camera)
        r.rl_disable_backface_culling()
        self.uniform("skySun", *sun, day, program=self.rear)
        last = None
        for i, (mesh, mat, lamps) in enumerate(self.opaque):
            if i in own or abs(mat.m14 - z) > 521:
                continue
            if last != lamps[0]:
                self.uniform("rearEye", x, y, z, lamps[0], program=self.rear)
                last = lamps[0]
            self.bind_skin(mat, self.rear)
            r.draw_mesh(mesh, self.rear_material, mat)
        r.rl_enable_backface_culling()
        r.end_mode_3d()
        r.end_texture_mode()

    def mirror_display(self, screen, car):
        width, height = screen
        size = min(width * 0.47, height * 0.816)
        if not self.wide_mirror:
            size *= 0.81
        x, y = (width - size) / 2, height * 0.039
        h = size / 3.2
        r.draw_rectangle_rec((x - 4, y - 4, size + 8, h + 8), col(0x10171B, 244))
        tex = self.mirror.texture
        r.draw_texture_pro(tex, (0, 0, -tex.width, -tex.height), (x, y, size, h), (0, 0), 0, r.WHITE)
        if car["gear"] < 0:
            # Project the rear edges onto a level road using the actual camera.
            high, dip, width_m, half_angle = self.parking
            focal = h / (2 * half_angle)
            for side in (-1, 1):
                points = []
                for dist_m in (3.2 * high, 2.12 * high, 1.54 * high, 1.13 * high):
                    depth = dist_m + high * dip
                    u = focal * width_m * 0.5 * (1 + dip * dip) ** 0.5 / depth
                    v = focal * (high - dist_m * dip) / depth
                    points.append((width * 0.5 + side * u, y + max(0.07 * h, min(0.95 * h, h * 0.5 + v))))
                for a, b, color in zip(points, points[1:], (0x9DFFD4, 0xFFCF69, 0xFF7854)):
                    r.draw_line_ex(a, b, 1.65, col(color, 193))
                    r.draw_line_ex(b, (b[0] - side * size * 0.021, b[1]), 2, col(color, 215))

    def rainfall(self, w, me, level, conditions, interior):
        if conditions.rain < 0.012:
            return
        x, y, z = self.eye
        shelter = 0.0, 0.0, -500.0, 0.0
        for n in nearby(me["z"], self.route):
            sx, sy, sz, _ = stop(n, self.seed)
            if abs(sz - me["z"]) < 28:
                shelter = sx, sz + 9, sy + 4.0, 0.0
        self.uniform("rainEye", x, y, z + self.origin, self.origin, program=self.rain)
        self.uniform("shelter", *shelter, program=self.rain)
        self.uniform(
            "rainFlow", conditions.time, conditions.rain, conditions.wind, self.day, program=self.rain
        )
        car = w["cars"].get(me["car"])
        vx, vz = rotate(car["side"], -car["speed"], car["a"]) if car else (0.0, 0.0)
        self.uniform("rainMotion", vx, 0.0, vz, 0.0, program=self.rain)
        self.uniform(
            "rainView",
            cos(me["a"]),
            sin(me["a"]),
            1.64 if interior else 0.38,
            conditions.drift,
            program=self.rain,
        )
        mesh, _ = self.prepare(rain_batch, (level,))
        r.draw_mesh(mesh, self.rain_material, r.matrix_identity())

    def shadow_pass(self, key):
        indoor = abs(self.focus[0]) < 17.9 and abs(self.focus[2] + self.origin) < 13.0
        if not self.res:
            self.uniform("centre", 0.0, 0.0, 0.0, 0.0)
            return
        if self.target is None or self.target.texture.width != self.res:
            if self.target is not None:
                r.unload_render_texture(self.target)
            self.previous_shadow = None
            self.target = r.load_render_texture(self.res, self.res)
            self.material.maps[0].texture = self.target.texture
        if indoor:
            key = unit((-0.42, 0.91, -0.26))
        size = 26 if indoor else 39
        # Follow the vehicle rather than the camera so orbiting does not move its shadow.
        centre = (*self.focus, 1 / size)
        axis = (*key, float(indoor))
        for prog in (self.depth, self.shader):
            self.uniform("centre", *centre, program=prog)
            self.uniform("keyLight", *axis, program=prog)
        if indoor and not self.skins:
            # Can reuse the static strip-light map while the player looks around.
            snapshot = (
                self.seed,
                centre,
                tuple((mesh.vaoId, bytes(r.ffi.buffer(r.ffi.addressof(mat)))) for mesh, mat in self.casters),
            )
            if self.previous_shadow == snapshot:
                return
            self.previous_shadow = snapshot
        else:
            self.previous_shadow = None
        eye = tuple(p + v * 52 for p, v in zip(self.focus, key))
        ortho = r.Camera3D(eye, self.focus, (0, 1, 0), size, r.CAMERA_ORTHOGRAPHIC)
        r.begin_texture_mode(self.target)
        r.clear_background(r.WHITE)
        r.begin_mode_3d(ortho)
        r.rl_disable_backface_culling()
        for mesh, mat in self.casters:
            self.bind_skin(mat, self.depth)
            r.draw_mesh(mesh, self.depth_material, mat)
        r.rl_enable_backface_culling()
        r.end_mode_3d()
        r.end_texture_mode()

    def terrain(self, z, distance, level, column=0):
        # Build one distant section in short slices while driving. On initial load
        # and on teleport the full visible corridor has to exist before drawing.
        tile = int(z // 256)
        indices = range(int((z - distance) // 256), int((z + distance) // 256) + 1)
        reset = self.last_tile is None or abs(tile - self.last_tile) > 1
        self.last_tile = tile
        for key in list(self.mesh):
            if key[0] is art.desert and (
                key[1][0] < indices.start - 1
                or key[1][0] > indices.stop
                or key[1][1:] != (self.seed, level, column, self.route)
            ):
                self.release(key)
        missing = [
            (i, self.seed, level, column, self.route)
            for i in indices
            if (art.desert, (i, self.seed, level, column, self.route)) not in self.mesh
        ]
        if reset or len(missing) > 1:
            self.pending = None
            for args in missing:
                self.prepare(art.desert, args)
        elif missing:
            args = missing[0]
            if self.pending is None or self.pending[0] != args:
                self.pending = (args, art.desert_steps(*args))
            end = perf_counter() + 0.0016
            while perf_counter() < end:
                section = next(self.pending[1])
                if section is not None:
                    self.mesh[art.desert, args] = separate(section)
                    self.pending = None
                    break
        return indices

    def adjust_quality(self, dt, settings):
        # Hysteresis avoids changing size after a single slow load or a single fast frame.
        if self.profile != settings["detail"] or not settings["adaptive"]:
            self.profile = settings["detail"]
            self.slow = self.fast = self.scale_step = 0
            return
        self.slow = max(0, self.slow + (1 if dt > 1 / 45 else -2))
        self.fast = max(0, self.fast + (1 if dt < 1 / 56 else -6))
        if self.slow >= 20 or self.fast >= 240:
            self.scale_step = clamp(self.scale_step + (1 if self.slow >= 20 else -1), 0, 2)
            self.fast = self.slow = 0

    def paint(self, w, me, third, settings, paused=False):
        self.seed = w["seed"]
        self.route = w.get("route", 1)
        cam, look = self.camera(w, me, third, settings["fov"], settings.get("shake", True))
        self.eye = x, y, z = cam.position.x, cam.position.y, cam.position.z
        width, height = r.get_screen_width(), r.get_screen_height()
        level = settings["detail"]
        screen = (width, height)
        if self.paused_image:
            shot, view = self.paused_image
            if paused and (shot.width, shot.height) == screen:
                r.draw_texture(shot, 0, 0, r.WHITE)
                return view
            r.unload_texture(shot)
            self.paused_image = None
        max_height = height
        if settings.get("adaptive", True):
            cap = (540, 720, 1440)[level]
            max_height = min(cap, max(432, round(min(height, cap) * (1, 0.84, 0.68)[self.scale_step])))
        if height > max_height:
            width, height = round(width * max_height / height), max_height
            if self.surface is None or (self.surface.texture.width, self.surface.texture.height) != (
                width,
                height,
            ):
                if self.surface:
                    r.unload_render_texture(self.surface)
                self.surface = r.load_render_texture(width, height)
                r.set_texture_filter(self.surface.texture, r.TEXTURE_FILTER_BILINEAR)
        theta = (w["clock"] - 6) * pi / 12
        sun = unit((cos(theta), 0.89 * sin(theta), -0.414))
        day = clamp(sun[1] * 2.5 + 0.36, 0, 1)
        dusk = 1.0 - clamp((sun[1] - 0.02) * 2.03, 0, 1)
        self.day = day
        conditions = weather.conditions(w["seed"], w["tick"])
        dust = weather.dust(w["seed"], w["tick"], me["x"], me["z"])
        t = w.get("tornado") or {}
        strength = t.get("strength", 0) if t and dist(t, me) < 380 else 0
        for program in (self.sky, self.shader, self.rear):
            self.uniform("climate", *conditions[:4], program=program)
            if program is not self.rear:
                self.uniform("hazard", dust, strength, t.get("side", 1), 0, program=program)
                self.uniform(
                    "squall",
                    conditions.time,
                    conditions.flash,
                    conditions.wind,
                    conditions.bearing,
                    program=program,
                )
        sy = height / (2 * tan(settings["fov"] * pi / 360))
        self.uniform("screen", width, height, sy, dusk, program=self.sky)
        self.uniform("direction", sin(me["a"]), cos(me["a"]), sin(look), cos(look), program=self.sky)
        self.uniform("skySun", *sun, day, program=self.sky)
        distance = (350, 540, 760)[level]
        horizon = (920, 1536, 2180)[level]
        station = OFF
        for num in nearby(me["z"], self.route):
            ex, ey, ez, kind = stop(num, w["seed"])
            if kind in (0, 1, 5) and abs(ez - me["z"]) < 54:
                station = (ex, ey + 4.285, ez - self.origin, 1.48 - day)
        self.uniform("stopLight", *station)
        self.res = ((0, 0, 0), (1024, 768, 512), (1536, 1024, 768))[level][self.scale_step]
        nearest = self.near_car = min(w["cars"].values(), key=lambda c: dist(c, me), default=None)
        if nearest:
            self.uniform(
                "carPose", nearest["x"], nearest["z"] - self.origin, cos(nearest["a"]), sin(nearest["a"])
            )
            _, cw, cl, *_ = MODELS[nearest["model"]]
            self.uniform(
                "carSize", cw * 0.5, cl * 0.5, 1 if nearest["brake"] else 0.28 if nearest["lights"] else 0,
                -1 if nearest.get("motion") else float(nearest["model"] == "bike")
            )
            if nearest["model"] == "bike" and not nearest.get("motion"):
                for j, patch in enumerate(bike_contacts(nearest, self.seed)):
                    self.uniform(f"contactPatch[{j}]", *patch)
        else:
            self.uniform("carSize", -100, -100, 0, 0)
        self.focus = (x, y, z)
        if nearest and dist(nearest, me) < 7:
            self.focus = (nearest["x"], nearest["y"] + 1, nearest["z"] - self.origin)
        self.uniform("eyeDay", x, y, z, day)
        self.uniform("sunDir", *sun, dusk)
        lit = [
            c
            for c in w["cars"].values()
            if c["lights"]
            and not c["flip"]
            and ("lamp_0" in c["parts"] or "lamp_1" in c["parts"])
            and dist(c, me) < 91
        ]
        lit.extend(
            o for o in w["items"].values() if o["slot"] == "spot" and o.get("active") and dist(o, me) < 91
        )
        sources = sorted(lit, key=lambda c: dist(c, me))[: (1, 2, 4)[level]]
        pitches = [0.0] * 4
        for j, c in enumerate(sources):
            if c.get("slot") == "spot":
                self.uniform(f"beams[{j}]", c["x"], c["y"], c["z"] - self.origin, sin(c["a"]))
                self.uniform(f"pairs[{j}]", 0, 1, 0, cos(c["a"]))
                pitches[j] = c.get("tilt", 0)
                continue
            sx, sy, sz = SLOTS[c["model"]]["lamp_1"]
            if c["model"] == "bike":
                bx, by, bz, yaw, pitch, roll = bike_transform(c)
                pt = r.vector3_transform((0, sy, sz - .14), matrix(bx, by, bz-self.origin, yaw, pitch, roll))
                hx, hy, hz = pt.x, pt.y, pt.z+self.origin
            else:
                hx, hy, hz = world(c, 0, sy - sz * sin(c["pitch"]), sz - 0.14)
            self.uniform(f"beams[{j}]", hx, hy, hz - self.origin, sin(c["a"]))
            self.uniform(
                f"pairs[{j}]", sx, int("lamp_0" in c["parts"]), int("lamp_1" in c["parts"]), cos(c["a"])
            )
            pitches[j] = c["pitch"] + c.get("wheelie", 0)
        self.uniform("pitches", *pitches)
        cabins = sorted((c for c in w["cars"].values() if c.get("dome") and dist(c, me) < 32),
                        key=lambda c: dist(c, me))[:4]
        for j, car in enumerate(cabins):
            model = car["model"]
            _, lamp_y, longitudinal = vehicles.dome_position(model)
            roll = car["roll"] + car["flip"] + rocking(car)
            base = car["y"]
            frame = matrix(car["x"], base, car["z"] - self.origin, car["a"], car["pitch"], roll)
            pos = r.vector3_transform((0, lamp_y, longitudinal), frame)
            self.uniform(f"domePos[{j}]", pos.x, pos.y, pos.z, MODELS[model][1] * 0.5)
            self.uniform(f"domeRight[{j}]", frame.m0, frame.m1, frame.m2, lamp_y - 0.32)
            self.uniform(f"domeBack[{j}]", frame.m8, frame.m9, frame.m10, longitudinal - cabin(model)[0])
        self.uniform("sunFog", len(sources), horizon, self.origin, len(cabins))
        self.skins = {}
        self.opaque, self.panes, self.casters, self.decals = [], [], [], []
        driven = w["cars"].get(me["car"])
        if driven and driven.get("motion"):
            third = True
        inside = driven if driven and me["seat"] != ROOF and driven["model"] != "bike" else None
        display_mirror = inside and not driven.get("motion") and (self.wide_mirror or driven["gear"] < 0)
        interior = inside if not third or display_mirror else None
        own = range(0)
        column = round((me["x"] - road(me["z"], self.seed)) / 256)
        indices = self.terrain(me["z"], distance, level, column)
        far = range(int((me["z"] - horizon) // 256), int((me["z"] + horizon) // 256) + 1)
        for key in list(self.mesh):
            if key[0] is art.horizon and (key[1][0] not in far or key[1][1:] != (self.seed, column)):
                self.release(key)
        for i in far:
            near = (art.desert, (i, self.seed, level, column, self.route)) in self.mesh and i in indices
            dz = i * 256 + 128 - z - self.origin
            if (
                not interior
                and abs(dz) > 249
                and dz * cos(me["a"]) > abs(dz) * 0.995
                and abs(look) < 0.45
                and settings["fov"] <= 72
            ):
                continue
            if near:
                self.draw(art.desert, (i, self.seed, level, column, self.route), 0, 0, i * 256, cast=False)
            else:
                self.draw(art.horizon, (i, self.seed, column), 0, 0, i * 256, cast=False)
            if self.res and -32 < self.focus[2] + self.origin - i * 256 < 288:
                self.casters.append(self.opaque[-1][:2])
        # Keep the building in the shadow pass even when facing away nearby.
        if abs(me["z"]) < distance and (
            interior
            or abs(me["z"]) < 65
            or (z + self.origin) * cos(me["a"]) > -0.95 * abs(z + self.origin)
            or abs(look) > 0.6
        ):
            self.draw(art.garage, (), 0, 0, 0)
            for k, t in w["doors"].items():
                dx, dz, a, _ = leaf(k, t)
                self.draw(art.door_geo, (k,), dx, 0, dz, a)
        preview = sticker_preview(w, me)
        for cid, c in w["cars"].items():
            if preview and preview[0] == cid:
                c = preview[1]
            distance_car = dist(c, me)
            if distance_car < min(distance, 265):
                first = len(self.opaque)
                swivel = next((q["a"] - c["a"] for q in w["people"].values()
                               if q["seat"] == ROOF and w["cars"][q["car"]] is c), 0) if ROOF in c["parts"] else 0
                self.car(c, distance_car, display_mirror and c is driven and not third, swivel)
                if c is interior:
                    own = range(first, len(self.opaque))
                age = (w["tick"] - c.get("blast_tick", -600)) / 60
                if distance_car < 100 and (c.get("runaway") or age < 2.4):
                    burst = age < 2.4
                    x, y, z = world(c, 0, 1.1, -MODELS[c["model"]][2] * 0.32)
                    for j in range(14):
                        t = (age - j * 0.045) / 1.8 if burst else (w["tick"] / 75 + j / 14) % 1
                        if 0 <= t < 1:
                            radius = (0.3 + t * 2.6) if burst else 0.52 * t
                            hot = burst and t < 0.27
                            size = int(5 * min(1 - t, t + 0.28)) + int(burst)
                            self.draw(plume, (size, hot, j % 2), x + cos(j * 4) * radius + t,
                                      y + t * (6 if burst else 3), z + sin(j * 4) * radius, j + t, t, cast=False)
        for t in w.get("trailers", {}).values():
            if dist(t, me) < 260:
                self.trailer(w, t, dist(t, me) < 35)
        self.encounters(w, me)
        self.items(w, me)
        self.fallen(w, me)
        for q in (*w["people"].values(), *w.get("zombies", {}).values()):
            if q.get("dead") or (q.get("enemy") and dist(q, me) > 95):
                continue
            first = q is me and not q.get("fall") and not (third and me["car"])
            if first and w["items"].get(q["hold"], {}).get("slot") in customs.STICKERS:
                continue
            riding = q["car"] and w["cars"][q["car"]]["model"] == "bike"
            if (first and not riding and look > -0.42 and not q.get("target")) or dist(q, me) > distance:
                continue
            wheel = None
            if fall := q.get("fall"):
                root = matrix(fall["x"], fall["y"], fall["z"]-self.origin, fall["a"])
                self.draw(shadow, (1.15, 1.0), q["x"], ground(q["x"], q["z"], self.seed), q["z"], q["a"])
            elif riding:
                c = w["cars"][q["car"]]
                bx, by, bz, yaw, pitch, roll = bike_transform(c)
                root = matrix(bx, by, bz-self.origin, yaw, pitch, roll)
            elif q["car"]:
                c = w["cars"][q["car"]]
                sx, sy, sz = seat_base(c["model"], q["seat"])
                if q["seat"] == "seat_0":
                    wheel = (cabin(c["model"])[0] + 0.484 - sz, -c["turn"] * 4)
                parent = matrix(
                    c["x"], c["y"], c["z"] - self.origin, c["a"], c["pitch"], c["roll"] + c["flip"] + rocking(c)
                )
                # Leave breathing room under low roofs even on the first frame of entry.
                base = sy - 0.43 if q["seat"] == ROOF else min(sy - 0.43, cabin(c["model"])[2] - 1.57)
                yaw = q["a"] - c["a"] if q["seat"] == ROOF or q["hold"] else 0
                root = r.matrix_multiply(matrix(sx, base, sz, yaw), parent)
            else:
                root = matrix(q["x"], q["y"], q["z"] - self.origin, q["a"])
                if q.get("champion"):
                    root = r.matrix_multiply(r.matrix_scale(1.25, 1.12, 1.18), root)
                self.draw(shadow, (0.83, 0.51), q["x"], q["y"], q["z"], q["a"])
            phase = q.get("stride", 0)
            sit = 1.0 if q["car"] and not riding else q.get("sit", 0.0)
            sit = sit * sit * (3 - 2 * sit)
            duck = 1.0 if q["car"] else clamp((1.65 - q["height"]) / 0.61, 0, 1)
            held = w["items"].get(q["hold"], {})
            gun = held.get("slot") in survival.GUNS
            parts = pose(
                sit,
                phase,
                q.get("carry", float(bool(q["hold"]))),
                duck,
                False,
                q.get("target"),
                q.get("grip", 0),
                gait=q.get("gait", float(bool(phase))),
                breath=sin(w["tick"] * 0.041),
                hand_side=q.get("hand_side", 0),
                wheel=wheel,
                pov=first,
                weapon=(held["slot"], held.get("tilt", 0)) if gun else None,
            )
            if fall:
                parts = ragdoll.fallen_pose(fall["nodes"])
            elif riding:
                parts = rider_pose(c, sit, sin(w["tick"] * 0.041))
            parts = list(parts)
            if q.get("wrench") and q.get("target"):
                self.draw(art.component, ("sedan", "wrench"), *q["target"], 0, -0.29, 0, parent=root)
            if q.get("enemy"):
                swing = clamp(1 - abs(q["attack"] - 1.0) * 3.8, 0, 1)
                self.draw(club, (), *q["target"], 0, -0.28 - 1.52 * swing, 0, parent=root)
            self.draw(skin, (first, bool(q.get("enemy")), bool(q.get("champion"))), 0, 0, 0, parent=root)
            transform = self.opaque[-1][1]
            self.skins[id(transform)] = r.ffi.new(
                "float[]", [v for row in soft_palette(parts) for v in row] + [0] * 4
            )
            for name, pos, rotation, scale in [] if first else parts[1:3]:
                local = r.matrix_multiply(
                    r.matrix_scale(*scale), r.quaternion_to_matrix(r.Quaternion(*rotation))
                )
                local.m12, local.m13, local.m14 = pos
                self.draw(segment, (name,), 0, 0, 0, parent=r.matrix_multiply(local, root))
        key = unit((sun[0], max(0.24, sun[1]), sun[2])) if day > 0.12 else tuple(-v for v in sun)
        trailer = w["trailers"].get(interior.get("trailer", "")) if interior else None
        self.rear_pass(interior, level, sun, day, own, trailer, conditions.clouds)
        self.shadow_pass(key)
        if screen != (width, height):
            r.begin_texture_mode(self.surface)
        r.clear_background(r.BLACK)
        r.begin_mode_3d(cam)
        r.rl_disable_backface_culling()
        # Reject covered pixels before paying for material noise and reflections.
        r.rl_color_mask(False, False, False, False)
        for mesh, mat, _ in self.opaque:
            if id(mat) not in self.skins:
                r.draw_mesh(mesh, self.prepass, mat)
        r.rl_color_mask(True, True, True, True)
        r.end_mode_3d()
        r.rl_enable_depth_test()
        r.begin_shader_mode(self.sky)
        r.draw_rectangle(0, 0, width, height, r.WHITE)
        r.end_shader_mode()
        r.begin_mode_3d(cam)
        r.rl_disable_backface_culling()
        state = None
        for mesh, mat, lamps in self.opaque:
            if lamps != state:
                self.uniform("lamps", *lamps[:4])
                if len(lamps) > 4 or (state and len(state) > 4):
                    self.uniform("finish", *(lamps[4:8] or OFF))
                if len(lamps) > 8:
                    self.material.maps[3].texture = self.photos[lamps[8]]
                    self.uniform("stickerUV", *lamps[9:])
                elif state and len(state) > 8:
                    self.material.maps[3].texture = r.Texture()
                    self.uniform("stickerUV", *OFF)
                state = lamps
            self.bind_skin(mat, self.shader)
            r.draw_mesh(mesh, self.material, mat)
        if state and len(state) > 8:
            self.material.maps[3].texture = r.Texture()
            self.uniform("stickerUV", *OFF)
        r.rl_disable_depth_mask()
        for mesh, mat in self.decals:
            r.draw_mesh(mesh, self.material, mat)
        self.rainfall(w, me, level, conditions, interior and not third)
        for _, mesh, mat in sorted(self.panes, key=lambda v: v[0], reverse=True):
            r.draw_mesh(mesh, self.material, mat)
        r.rl_enable_depth_mask()
        r.rl_enable_backface_culling()
        r.end_mode_3d()
        if screen != (width, height):
            r.end_texture_mode()
            # The scaled frame already contains composited glass and raindrops.
            # Copy its RGB without blending the old window contents through it.
            r.rl_disable_color_blend()
            r.draw_texture_pro(
                self.surface.texture, (0, 0, width, -height), (0, 0, *screen), (0, 0), 0, r.WHITE
            )
            r.rl_draw_render_batch_active()
            r.rl_enable_color_blend()
        if display_mirror:
            self.mirror_display(screen, driven)
        if paused:
            r.rl_draw_render_batch_active()
            frame = r.load_image_from_screen()
            self.paused_image = (r.load_texture_from_image(frame), cam)
            r.unload_image(frame)
        return cam


def banknotes():
    g = Geo()
    g.chamfer(0, 0, 0, 0.35, 0.092, 0.18, 0.009, 0x568252)
    for y in (-0.025, 0, 0.025):
        g.box(0, y, 0, 0.352, 0.005, 0.181, 0xD4E5A6)
    g.box(0, 0, 0, 0.077, 0.101, 0.185, 0xFFCC44, 252)
    g.rod((0, 0.092, 0), (0, 0.196, 0), 0.08, 0xFFBF32, 16, 252, 0.0)
    return g


def transfer_tube(slot):
    g = Geo()
    if slot == "bubble":
        g.rod((0, 0, 0), (0, 0.06, 0), 0.014, 0xE6DBA4)
    else:
        tint = {"fuel": 0xE69A30, "coolant": 0x47C7C2, "oil": 0x452812}[slot]
        g.rod((0, 0, 0), (0, 1, 0), 0.013, tint)
        for y in (0, 0.92):
            g.rod((0, y, 0), (0, y + 0.08, 0), 0.02, 0x323432)
    return g


def expedition(name):
    return sport.panel(name, model="expedition")


def funnel(outer):
    g = Geo()
    rings = []
    for i in range(41):
        h = (i / 40) ** 1.65 * 118 - 2
        x = 1.75 * sin(h * 0.074) + h * 0.084
        radius = 3.2 + 0.143 * h + 0.000026 * h ** 3
        if outer:
            radius = radius * 1.29 + 9 * max(0, 1 - h / 13) ** 2
        ring = []
        for j in range(44):
            a = j * pi / 22
            r = radius * (1 + 0.042 * sin(a * 3 + h * 0.3) + 0.039 * cos(a * 5 - h * 0.32))
            ring.append((x + cos(a) * r, h, r * sin(a)))
        if rings:
            g.bridge(rings[-1], ring, 0x7B6553, 219 if outer else 218, False)
        rings.append(ring)
    return g


def debris():
    rng = Random(83)
    g = Geo()
    for _ in range(42):
        a, radius = rng.uniform(0, 2 * pi), rng.uniform(4, 12)
        size = rng.uniform(0.045, 0.32)
        g.box(radius * cos(a), rng.uniform(0.3, 11), radius * sin(a), size, size * 0.45,
              size * 1.66, rng.choice((0x775238, 0x392C23, 0x524840)), a=a)
    return g


def rain_batch(level):
    rng = Random(716)
    g = Geo()
    for _ in range((1300, 3050, 5440)[level]):
        pos = (rng.random(), rng.random(), rng.random())
        scale = rng.random()
        for u, v in ((-1, 0), (1, 0), (0, 1)):
            g.v.extend(pos)
            g.n.extend((u, v, scale))
            g.c.extend((255, 255, 255, 255))
    return g


def club():
    g = Geo()
    survival.equipment(g, "club")
    return g


def rocking(c):
    t = c.get("shake", 0)
    return c.get("kick", 0) * 0.021 * t * sin((0.46 - t) * 34)


def plume(size, hot, variant):
    g = Geo()
    color = (0xFF6114, 0xFFD853) if hot else (0x36393C, 0x505455)
    d = 0.25 + size * 0.39
    g.chamfer(0, 0, 0, d, d * 0.91, d, d * 0.29, color[variant], 252 if hot else 255)
    return g


def flame(vertical):
    g = Geo()
    for x, h, radius, color in (
        (0, 0.49, 0.068, 0xFF5914),
        (-0.032, 0.26, 0.049, 0xFFDA58),
        (0.074, 0.21, 0.028, 0xFF8724),
    ):
        tip = (x, h, 0) if vertical else (x, 0, h)
        g.rod((x, 0, 0), tip, radius, color, 8, 252, 0.005)
    return g


def needle():
    g = Geo()
    g.box(0, 0.023, 0, 0.004, 0.068, 0.004, 0xF2581F, 250)
    g.rod((0, 0, 0), (0, 0, 0.005), 0.009, 0xEAB883, 8, 247)
    return g


def halo(tail):
    g = Geo()
    radius = 0.43 if tail else 0.686
    g.face(
        [(i * radius, j * radius, 0) for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))],
        0xF22508 if tail else 0xFFE3A5,
        233,
    )
    return g


def shadow(w, l):
    g = Geo()
    g.face([(i * w * 0.5, 0.017, j * l * 0.5) for i, j in ((-1, -1), (-1, 1), (1, 1), (1, -1))], 0, 239)
    for k in range(0, len(g.v), 3):
        g.n[k] = g.v[k] * 2 / w
        g.n[k + 1] = g.v[k + 2] * 2 / l
        g.n[k + 2] = 0
    return g
