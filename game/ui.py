import math
import os
from pathlib import Path

import pyray as r

from . import devices, haul, survival, weather
from .interaction import cabin_target, ray, seat_eye, sockets
from .interaction import label as part_label
from .layout import (
    FLUIDS,
    MODELS,
    NAMES,
    STOPS,
    cabin,
    clamp,
    dist,
    leaf,
    missing,
    nearby,
    part,
    road,
    rotate,
    stop,
)
from .layout import PROFILE as DIMENSIONS
from .render import col
from .sim import aim, fault, hint, nearest
from .version import VERSION

AMBER = 0xFFB34C
INK = 0x10171B
PAPER = 0xFFF4DC
GRAY = 0xBFC6C5
MINT = 0x8CDFBA
DANGER = 0xFF7953
PROFILE = ("Düşük", "Orta", "Yüksek")
KEYS = {
    "gas": "W",
    "brake": "S",
    "left": "A",
    "right": "D",
    "run": "LEFT_SHIFT",
    "duck": "LEFT_CONTROL",
    "jump": "SPACE",
    "use": "E",
    "remove": "F",
    "enter": "B",
    "drop": "G",
    "fill": "R",
    "guide": "P",
    "ignition": "I",
    "lights": "L",
    "up": "UP",
    "down": "DOWN",
    "hand": "SPACE",
    "camera": "C",
    "reset": "T",
    "weld": "Z",
    "boost": "N",
    "ramp": "H",
    "winch": "Y",
    "snap": "V",
    "wrench": "X",
    "power": "Q",
    "map": "TAB",
    "mirror": "J",
}
LABELS = [
    "İleri / Gaz",
    "Geri / Fren",
    "Sol",
    "Sağ",
    "Koş",
    "Eğil",
    "Zıpla",
    "Etkileşim / Tak",
    "Parça sök",
    "Araca bin / İn",
    "Bırak",
    "Doldur / Dorse",
    "Parça rehberi",
    "Kontak",
    "Farlar",
    "Vites artır",
    "Vites düşür",
    "El freni",
    "Kamera",
    "Aracı düzelt",
    "Kaynak / Sök",
    "Nitro",
    "Dorse rampası",
    "Araç vinci",
    "Yüzeye hizala",
    "İngiliz anahtarı",
    "Araç şalteri",
    "Mini harita",
    "Geniş dikiz aynası",
]


def outlines(w, p, cam, origin, scale):
    # Project actual attachment planes, with a centre marker for the smaller hit radius.
    obj = w["items"][p["hold"]]
    for i, s, pos, miss, along, reason in sockets(w, p, obj):
        if (
            along < 0.42
            or miss > 8
            or reason in ("Aracın diğer tarafına geç", "Koltuğun olduğu tarafa geç", "Yuva engelin arkasında")
        ):
            continue
        c = w["cars"][i]
        m = c["model"]
        k = part(s)
        width, length = MODELS[m][1:3]
        f, _e, roof = cabin(m)
        rake, back, waist, span = DIMENSIONS[m]
        rad = 0.49 if m == "truck" else 0.36
        if k == "wheel":
            vertices = [
                (0, rad * math.cos(n * math.pi / 12), rad * math.sin(n * math.pi / 12)) for n in range(24)
            ]
        else:
            dims = {
                "door": (0, (roof - 0.413) / 2, span * 0.48),
                "glass": (width * 0.42, (roof - waist) * 0.46, rake * 0.5),
                "rear": (width * 0.42, (roof - waist) * 0.46, -back * 0.5),
                "hood": (width * 0.404, 0, (length / 2 + f) * 0.49),
                "motor": (0.33, 0.26, 0.32),
                "seat": (0.223, 0.384, 0.195),
                "battery": (0.167, 0.119, 0.107),
                "radiator": (0.397, 0.237, 0.04),
                "lamp": (0.153, 0.093, 0),
                "fuel": (0, 0.086, 0.086),
                "trunk": (0.654, 0, 0.209)
                if m == "truck"
                else (
                    width * 0.43,
                    0.277 if m not in ("sedan", "sport") else 0,
                    0.39 if m in ("sedan", "sport") else 0,
                ),
            }
            u, v, j = dims.get(k, (0.10, 0, 0.10))
            vertices = []
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                if k in ("glass", "rear"):
                    vertices.append((u * a, v * b, j * b))
                elif not u:
                    vertices.append((0, v * a, j * b))
                elif not v:
                    vertices.append((u * a, 0, j * b))
                else:
                    vertices.append((u * a, v * b, 0))
        points = []
        for x, y, z in vertices:
            u, j = rotate(x, z, c["a"])
            pt = (pos[0] + u, pos[1] + y, pos[2] + j)
            if ray(p, pt)[0] < 0.1:
                break
            points.append(r.get_world_to_screen((pt[0], pt[1], pt[2] - origin), cam))
        else:
            active = miss <= 1 and not reason
            color = col(MINT if active else AMBER if reason else 0xA9E6FF, 245 if active else 193)
            for n, pt in enumerate(points):
                r.draw_line_ex(points[n - 1], pt, max(2.0, 4.6 * scale), col(INK, 150))
                r.draw_line_ex(points[n - 1], pt, max(1.0, 2.36 * scale), color)
            mid = r.get_world_to_screen((pos[0], pos[1], pos[2] - origin), cam)
            r.draw_circle_lines(round(mid.x), round(mid.y), max(5.0, 9 * scale), color)


def defaults():
    return {
        "keys": {k: getattr(r, "KEY_" + v) for k, v in KEYS.items()},
        "auto": False,
        "detail": 1,
        "adaptive": True,
        "fov": 68,
        "sens": 1.0,
        "shake": True,
        "display": True,
        "video": True,
        "fullscreen": False,
        "res": 1,
    }


CODES = {getattr(r, k): k[4:] for k in dir(r) if k.startswith("KEY_") and isinstance(getattr(r, k), int)}


def keystr(k):
    return {
        r.KEY_UP: "Yukarı",
        r.KEY_DOWN: "Aşağı",
        r.KEY_SPACE: "Boşluk",
        r.KEY_LEFT_SHIFT: "Shift",
        r.KEY_LEFT_CONTROL: "Ctrl",
    }.get(k, CODES.get(k, str(k)).replace("LEFT_", "L.").replace("RIGHT_", "R."))


class Film:
    def __init__(self):
        self.tex = None
        self.idx = -1
        self.frames = []
        try:
            data = Path("assets/desert.mjpg").read_bytes()
            self.frames = [f + b"\xff\xd9" for f in data.split(b"\xff\xd9") if f.startswith(b"\xff\xd8")]
        except OSError as e:
            print("Video:", e)

    def draw(self, w, h, play):
        if self.frames:
            i = int(r.get_time() * 20) % len(self.frames) if play else 0
            if i != self.idx:
                data = self.frames[i]
                im = r.load_image_from_memory(".jpg", r.ffi.from_buffer(data), len(data))
                if im.data:
                    if self.tex:
                        r.update_texture(self.tex, im.data)
                    else:
                        self.tex = r.load_texture_from_image(im)
                        r.set_texture_filter(self.tex, 1)
                    r.unload_image(im)
                self.idx = i
        if self.tex:
            tw, th = self.tex.width, self.tex.height
            sc = max(w / tw, h / th)
            r.draw_texture_pro(
                self.tex,
                ((tw - w / sc) * 0.5, (th - h / sc) * 0.5, -w / sc, h / sc),
                (0, 0, w, h),
                (0, 0),
                0,
                r.WHITE,
            )
        else:
            r.draw_rectangle_gradient_v(0, 0, w, h, col(0x246780), col(0xFFB568))
            r.draw_rectangle(0, int(h * 0.56), w, h, col(0xB6753C))
            r.draw_triangle((0.65 * w, 0.56 * h), (0.43 * w, h), (0.88 * w, h), col(0x474748))
        r.draw_rectangle_gradient_h(0, 0, w, h, col(0x041116, 247), col(0x081721, 28))
        r.draw_rectangle_gradient_v(0, int(h * 0.60), w, int(h * 0.41), col(0x080E12, 0), col(0x080E12, 192))

    def close(self):
        if self.tex:
            r.unload_texture(self.tex)


class UI:
    def __init__(self):
        self.film = Film()
        self.fonts = []
        codes = (
            [i for i in range(32, 127) if i not in (123, 125)]
            + [176, 199, 214, 220, 215, 231, 246, 252]
            + list(map(ord, "ÇçĞğİıÖöŞşÜü•–’…"))
        )
        for f in ("segoeui", "segoeuib", "bahnschrift"):
            path = Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts" / (f + ".ttf")
            if not path.exists():
                path = path.with_name("arial.ttf")
            if not path.exists():
                path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")
            points = r.ffi.new("int[]", codes)
            font = r.load_font_ex(str(path), 96, r.ffi.cast("int *", points), len(codes))
            r.set_texture_filter(font.texture, 1)
            self.fonts.append(font)
        self.start()
        self.focus = 0
        self.oldmouse = (0, 0)
        self.count = 0

    def start(self):
        self.width = r.get_screen_width()
        self.height = r.get_screen_height()
        self.s = min(self.width / 1280, self.height / 720)
        self.x = (self.width - 1280 * self.s) * 0.5
        self.y = (self.height - 720 * self.s) * 0.5
        self.mouse = ((r.get_mouse_x() - self.x) / self.s, (r.get_mouse_y() - self.y) / self.s)
        self.count = 0

    def close(self):
        self.film.close()
        for f in self.fonts:
            r.unload_font(f)

    def rect(self, x, y, w, h, c, a=255):
        r.draw_rectangle_rec((self.x + x * self.s, self.y + y * self.s, w * self.s, h * self.s), col(c, a))

    def line(self, x, y, u, v, d, c):
        r.draw_line_ex(
            (self.x + x * self.s, self.y + y * self.s),
            (self.x + u * self.s, self.y + v * self.s),
            d * self.s,
            col(c),
        )

    def circle(self, x, y, rad, c):
        r.draw_circle(int(self.x + x * self.s), int(self.y + y * self.s), rad * self.s, col(c))

    def text(self, txt, x, y, size=23, c=PAPER, font=0, align=0, spacing=0, maxw=0):
        txt = str(txt)
        f = self.fonts[font]
        w = r.measure_text_ex(f, txt, size, spacing).x
        if maxw and w > maxw:
            size *= maxw / w
            spacing *= maxw / w
            w = maxw
        r.draw_text_ex(
            f,
            txt,
            (round(self.x + (x - w * align) * self.s), round(self.y + y * self.s)),
            size * self.s,
            spacing * self.s,
            col(c),
        )

    def logo(self, x, y):
        for j in range(7):
            half = math.sqrt(21**2 - (18 - j * 4) ** 2)
            self.rect(x + 21 - half, y + 3 + j * 4, half * 2, 2.9, AMBER)
        for i in (-1, 1):
            self.line(x + 21 + i * 4, y + 19, x + 21 + i * 16, y + 40, 3, PAPER)
        self.line(x + 21, y + 28, x + 21, y + 32, 2, PAPER)
        self.line(x + 21, y + 35, x + 21, y + 40, 2, PAPER)

    def navigation(self, n):
        if r.is_key_pressed(r.KEY_DOWN) or r.is_key_pressed(r.KEY_TAB):
            self.focus = (self.focus + 1) % n
        if r.is_key_pressed(r.KEY_UP):
            self.focus = (self.focus - 1) % n
        self.focus %= n
        self.mouse_moved = self.mouse != self.oldmouse and not any(
            r.is_key_pressed(k) for k in (r.KEY_ENTER, r.KEY_UP, r.KEY_DOWN, r.KEY_TAB)
        )
        self.oldmouse = self.mouse

    def button(self, label, x, y, w=390, h=48, value="", active=True):
        i = self.count
        self.count += 1
        mx, my = self.mouse
        hover = x <= mx < x + w and y <= my < y + h
        press = hover and r.is_mouse_button_pressed(0)
        if hover and (self.mouse_moved or press):
            self.focus = i
        on = self.focus == i
        if on:
            self.rect(x, y, w, h, AMBER if active else 0x535C5D)
            self.line(x + w - 29, y + h / 2 - 6, x + w - 23, y + h / 2, 2, INK)
            self.line(x + w - 23, y + h / 2, x + w - 29, y + h / 2 + 6, 2, INK)
        else:
            self.rect(x, y, w, h, INK, 124)
        self.text(
            label,
            x + 19,
            y + h / 2 - 14,
            24,
            INK if on else PAPER if active else 0x949D99,
            1,
            maxw=w * 0.57 if value else w - 55,
        )
        if value:
            self.text(value, x + w - 47, y + h / 2 - 13, 22, INK if on else AMBER, 2, 1, maxw=w * 0.35)
        return active and (press or on and r.is_key_pressed(r.KEY_ENTER))

    def backdrop(self, settings):
        self.film.draw(self.width, self.height, settings["video"])

    def title(self, screen):
        self.logo(74, 46)
        self.text("DUSTBOUND", 130, 49, 32, PAPER, 2, spacing=2)
        self.text(screen, 74, 110, 48, PAPER, 1)

    def home(self, exists):
        self.navigation(6)
        self.logo(78, 70)
        self.text("Ç Ö L   Y O L C U L U Ğ U", 138, 80, 19, AMBER, 1)
        self.text("DUSTBOUND", 69, 112, 111, PAPER, 1, spacing=-3)
        self.line(1101, 90, 1195, 90, 2, AMBER)
        self.circle(1101, 90, 4, AMBER)
        distance = max(
            (
                s.split(" /")[0]
                for _, s in exists.values()
                if s.split(" /")[0].removesuffix(" km").replace(".", "", 1).isdecimal()
            ),
            key=lambda k: float(k.split()[0]),
            default="0.0 km",
        )
        self.text(distance, 1195, 56, 20, PAPER, 2, 1, 2)
        buttons = ["Devam et", "Yeni oyun", "Yerel ağ", "Kayıtlar", "Ayarlar", "Çıkış"]
        if not exists and self.focus == 0:
            self.focus = 5 if r.is_key_pressed(r.KEY_UP) else 1
        for j, b in enumerate(buttons):
            if self.button(b, 80, 259 + j * 56, 361, 49, active=bool(j or exists)):
                return j
        self.text("YUKARI / AŞAĞI    Seç         ENTER    Onayla", 80, 648, 18, GRAY, 2)
        self.text(f"DUSTBOUND     /     {VERSION}", 1194, 648, 18, PAPER, 2, 1, 1)
        return -1

    def progress(self, info, t):
        self.rect(0, 0, 1280, 720, INK, 150)
        self.logo(77, 484)
        self.text("DUSTBOUND", 135, 480, 45, PAPER, 2, spacing=1)
        self.text(info, 80, 556, 27)
        self.rect(80, 610, 1120, 5, GRAY, 100)
        self.rect(80, 610, 1120 * t, 5, AMBER)
        self.text(str(round(t * 100)) + "%", 1200, 551, 31, AMBER, 2, 1)

    def toast(self, msg):
        if msg:
            self.rect(328, 474, 624, 54, INK, 240)
            self.rect(328, 474, 5, 54, AMBER)
            self.text(msg, 640, 485, 25, PAPER, 1, 0.5, maxw=580)

    def player_names(self, w, me, cam, origin):
        eye, target = cam.position, cam.target
        placed = []
        for pid, q in sorted(w["people"].items(), key=lambda row: dist(me, row[1])):
            if q is me or q.get("dead") or dist(me, q) > 70:
                continue
            if q["car"] and q["car"] == me["car"]:
                continue
            if q["car"]:
                x, y, z = seat_eye(w["cars"][q["car"]], q["seat"])
                y += 0.57
            else:
                x, y, z = q["x"], q["y"] + q["height"] + 0.28, q["z"]
            z -= origin
            depth = (
                (x - eye.x) * (target.x - eye.x)
                + (y - eye.y) * (target.y - eye.y)
                + (z - eye.z) * (target.z - eye.z)
            )
            if depth < 0.35:
                continue
            point = r.get_world_to_screen((x, y, z), cam)
            u, v = (point.x - self.x) / self.s, (point.y - self.y) / self.s
            if not (0 < u < 1280 and 0 < v < 720):
                continue
            size = max(17, 23 - depth * 0.12)
            width = min(224, r.measure_text_ex(self.fonts[1], q["name"], size, 0).x + 24)
            u = max(width / 2, min(1280 - width / 2, u))
            while any(abs(u - a) < (width + b) / 2 + 3 and abs(v - h) < 35 for a, h, b in placed):
                v -= 35
            if v < 33:
                continue
            placed.append((u, v, width))
            self.rect(u - width / 2, v - 32, width, 31, INK, 218)
            self.text(
                q["name"], u, v - 17 - size / 2, size, AMBER if pid == "0" else PAPER, 1, 0.5, maxw=width - 15
            )

    def minimap(self, w, p):
        # North remains up, even as the driver looks over a shoulder.
        car = w["cars"].get(p["car"])
        angle = car["a"] if car else p["a"]
        focus = car or p
        cx, cy = 154, 153
        radius = 540 if car else 270
        scale = 122 / radius

        def project(x, z):
            return cx + (x - focus["x"]) * scale, cy + (z - focus["z"]) * scale

        def inside(x, y):
            return abs(x - cx) < 115 and abs(y - cy) < 115

        self.rect(26, 25, 256, 258, INK, 235)
        self.rect(31, 30, 246, 246, 0x423E34, 240)
        r.begin_scissor_mode(
            round(self.x + 31 * self.s), round(self.y + 30 * self.s), round(246 * self.s), round(246 * self.s)
        )
        for n in range(-2, 3):
            self.line(cx + n * 50, 30, cx + n * 50, 276, 1, 0x514B3E)
            self.line(31, cy + n * 50, 277, cy + n * 50, 1, 0x514B3E)
        start = math.floor((focus["z"] - radius - 16) / 12) * 12
        path = [
            project(road(z, w["seed"]), z) for z in range(start, min(1, int(focus["z"] + radius + 21)), 12)
        ]
        for width, color in ((7, 0x262B2B), (3.4, 0xE9D6B0)):
            for a, b in zip(path, path[1:]):
                self.line(*a, *b, width, color)

        def marker(x, z, name, color, side):
            a, b = project(x, z)
            if not inside(a, b):
                return
            self.circle(a, b, 6, INK)
            self.circle(a, b, 4, color)
            side = 1 if a < 110 else -1 if a > 200 else side
            self.text(name, a + 10 * side, b - 9, 16, color, 1, 1 if side < 0 else 0, maxw=87)

        marker(0, 0, "Garaj", PAPER, 1)
        for n in nearby(focus["z"]):
            x, _, z, k = stop(n, w["seed"])
            marker(x, z, STOPS[k], AMBER, -1 if n % 2 else 1)
        for t in w["trailers"].values():
            if not t["tow"]:
                marker(
                    t["x"],
                    t["z"],
                    "Kapalı dorse" if t.get("box") else "Açık dorse",
                    MINT,
                    1 if t.get("box") else -1,
                )
        for c in w["cars"].values():
            if c is car or c.get("carrier"):
                continue
            x, y = project(c["x"], c["z"])
            if inside(x, y):
                self.rect(x - 3, y - 3, 6, 6, 0xF19854)
        for other in w["people"].values():
            if other is p or other.get("dead") or dist(p, other) < 3:
                continue
            x, y = project(other["x"], other["z"])
            if inside(x, y):
                self.circle(x, y, 4, 0x74D5FF)
        self.circle(cx, cy, 10, INK)
        for side in (-1, 1):
            dx, dz = rotate(5.6 * side, 5.5, angle)
            tx, tz = rotate(0, -8, angle)
            self.line(cx + dx, cy + dz, cx + tx, cy + tz, 3.6, 0x88FFE0)
        self.text("K", 261, 35, 16, PAPER, 2, 0.5)
        self.rect(41, 260, 100 * scale, 2, PAPER)
        self.text("100 m", 41, 238, 15, PAPER, 2)
        r.end_scissor_mode()
        self.rect(26, 282, 256, 53, INK, 227)
        t = w["clock"]
        self.text(
            f"{int(t):02d}:{int(t * 60) % 60:02d}   {weather.conditions(w['seed'], w['tick']).name}",
            39,
            285,
            18,
            PAPER,
            1,
        )
        self.text(
            f"{len(w['people'])}/{w['limit']}    {p.get('cash', devices.START)} TL    {p.get('total_km', 0):.2f} km",
            39,
            308,
            17,
            GRAY,
            2,
            maxw=232,
        )

    def hud(self, w, p, cam, origin, config, guide, third, map_open=False):
        def key(k):
            return keystr(config["keys"][k])

        if p.get("dead"):
            self.rect(0, 0, 1280, 720, INK, 198)
            self.text("Yeniden doğ", 640, 220, 44, PAPER, 2, 0.5)
            for j, label in enumerate(
                ("1    Son aracın yanı", "2    En yakın arkadaş", "3    Başlangıç evi")
            ):
                self.rect(447, 306 + j * 59, 386, 49, INK, 239)
                self.text(label, 473, 316 + j * 59, 24, AMBER, 2)
            return
        if map_open:
            self.minimap(w, p)
        hp, food = round(p.get("hp", 100)), round(p.get("food", 100))
        if map_open or min(hp, food) < 35 or (not p["car"] and hp < 100):
            y = 342 if map_open else 26
            self.rect(26, y, 256, 34, INK, 202)
            self.text(f"Can  {hp}", 40, y + 6, 18, DANGER if hp < 35 else MINT, 2)
            self.text(f"Tokluk  {food}", 153, y + 6, 18, DANGER if food < 35 else AMBER, 2)
        if p["car"]:
            c = w["cars"][p["car"]]
            driver = p["seat"] == "seat_0"
            if config["display"]:
                g = c["gear"]
                gear = "R" if g == -1 else "N" if g == 0 else str(g)
                self.rect(970, 593, 282, 100, INK, 213)
                self.text(f"{round(abs(c['speed']) * 3.6)}", 988, 597, 44, PAPER, 2)
                self.text("km/h", 1082, 617, 17, GRAY, 1)
                self.text(("A " if config["auto"] else "M ") + gear, 1234, 604, 29, AMBER, 2, 1)
                self.rect(988, 650, 246, 3, GRAY, 73)
                self.rect(988, 650, 246 * clamp(c["rpm"] / 7000, 0, 1), 3, AMBER)
                self.text(
                    f"{c['fuel']:.1f} L    {c['temp']:.0f} °C    {c['km']:.1f} km",
                    988,
                    662,
                    18,
                    DANGER if c["temp"] > 100 or c["fuel"] < 3 else PAPER,
                    2,
                    maxw=246,
                )
                status = []
                if c.get("handbrake"):
                    status.append("EL FRENİ")
                if c.get("slide", 0) > 0.25:
                    status.append("YANLAMA")
                if c.get("nitro", 0) > 0:
                    status.append(f"{key('boost')}  {c['nitro']:.1f} s")
                if status:
                    self.rect(970, 557, 282, 33, INK, 211)
                    self.text("  •  ".join(status), 1235, 563, 18, AMBER, 2, 1, maxw=248)
            if guide:
                from .physics import efficiency

                self.rect(26, 584, 468, 109, INK, 217)
                title = MODELS[c["model"]][0] + (f"  V{c['cylinders']}" if "motor" in c["parts"] else "")
                self.text(f"{title}    {c['rpm']:.0f} d/d", 42, 592, 21, PAPER, 2, maxw=436)
                self.text(
                    f"Motor %{c['health']:.0f}    Uyum %{100 * efficiency(c):.0f}    {key('mirror')} Ayna",
                    42,
                    626,
                    18,
                    GRAY,
                    2,
                    maxw=436,
                )
                self.text(
                    f"{key('ignition')} Kontak    {key('lights')} Far    {key('camera')} Kamera    {key('enter')} İn    {key('power')} Şalter"
                    if driver
                    else f"{key('hand')} El freni     {key('camera')} Kamera    {key('enter')} İn",
                    42,
                    656,
                    19,
                    MINT,
                    2,
                    maxw=434,
                )
            note = ""
            if driver and c["model"] == "truck":
                t = w["trailers"].get(c.get("trailer"))
                if t and t.get("ramp"):
                    note = "Önce rampayı kapat"
                elif t and abs(c["speed"]) < 0.5:
                    note = key("fill") + "  Dorseyi ayır"
                elif not t:
                    pin = min(
                        (haul.pin_distance(c, t) for t in w["trailers"].values() if not t["tow"]), default=999
                    )
                    if pin < 19:
                        note = f"Dorse pimi  {pin:.1f} m   •   " + (
                            key("fill") + "  Bağla" if pin <= 1.42 else "Geri yanaş"
                        )
            elif driver:
                note = haul.driver_tip(w, c, key("winch"))
            if note:
                self.rect(507, 635, 346, 40, INK, 218)
                self.text(note, 680, 643, 21, MINT, 2, 0.5, maxw=326)
            if not third and (p.get("drag_car") or cabin_target(c, p)):
                self.circle(640, 360, 3.7, INK)
                self.circle(640, 360, 2.35, PAPER)
                if not p.get("drag_car"):
                    self.rect(510, 400, 260, 39, INK, 224)
                    self.text("Sol fareyle sürükle", 640, 407, 22, AMBER, 1, 0.5)
            if not driver:
                return
            warning = ""
            if c["flip"]:
                warning = key("reset") + " • Aracı düzelt"
            elif missing(c):
                warning = NAMES[part(missing(c)[0])] + " eksik"
            elif fault(c):
                warning = fault(c)
            elif c["oil"] < 0.3:
                warning = "Motor yağı eksik"
            elif c["temp"] > 100:
                warning = "Hararet yüksek"
            elif not c["running"]:
                warning = key("ignition") + " • Motoru çalıştır"
            elif not c["gear"] and not config["auto"]:
                warning = key("up") + " • Birinci vitese geç"
            if warning:
                self.rect(460, 537, 360, 43, INK, 221)
                self.text(warning, 640, 545, 22, AMBER, 1, 0.5)
            return
        area = haul.loading_area(w, p)
        if area:
            self.rect(365, 76, 550, 41, INK, 220)
            t = area[1]
            ramp_label = "Rampayı kapat" if t["ramp"] else "Rampayı aç"
            winch_label = "Aracı indir" if t["vehicle"] else "Otomatik yükle"
            note = f"{key('ramp')}  {ramp_label}     {key('winch')}  {winch_label}"
            pos = haul.walkway(t, p["x"], p["z"])
            if pos and pos[1] <= 4.71:
                note = key("ramp") + ("  Rampayı kapat" if t["ramp"] else "  Rampayı aç")
            elif pos:
                note = "Dorseye girmek için rampadan yukarı yürü"
            self.text(note, 640, 84, 22, AMBER, 2, 0.5)
        if p.get("pour"):
            i, s, ident = p["pour"]
            self.rect(405, 413, 470, 59, INK, 230)
            self.text(
                f"{NAMES[s]}   {w['cars'][i][s]:.1f} L    •    Bidon {w['items'][ident]['amount']:.1f} L",
                640,
                422,
                21,
                PAPER,
                2,
                0.5,
            )
            from .layout import CAPS

            self.rect(425, 456, 430, 5, GRAY, 130)
            self.rect(425, 456, 430 * w["cars"][i][s] / CAPS[s], 5, MINT)
            return
        if devices.counter(w, p) and not p.get("wrench"):
            self.rect(457, 508, 366, 38, INK, 227)
            self.text(key("use") + "   Satıcı • Al / sat", 640, 515, 22, AMBER, 1, 0.5)
        if p.get("wrench") or not p["hold"]:
            selected = devices.target(w, p)
            obj = w["items"].get(selected, {})
            if p.get("wrench") or obj.get("slot") == "switch":
                self.circle(640, 360, 4, AMBER)
                if obj.get("slot") == "switch":
                    names = [NAMES[o["slot"]] for o in devices.linked(w, selected)]
                    tip = key("use") + (
                        "   Şalteri seç" if p.get("wrench") else "   Kapat" if obj.get("on") else "   Aç"
                    )
                    detail = ", ".join(names) or "Bağlı cihaz yok"
                else:
                    tip = key("wrench") + "   Anahtarı kaldır"
                    detail = "Şaltere bak ve " + key("use") + " ile seç"
                    if p.get("source"):
                        detail = (
                            key("use")
                            + "   "
                            + (NAMES.get(obj.get("slot"), "Cihaz"))
                            + (" • Bağlantıyı sök" if obj.get("control") == p["source"] else " • Bağla")
                        )
                self.rect(385, 404, 510, 71, INK, 223)
                self.text(tip, 640, 411, 22, AMBER, 1, 0.5)
                self.text(detail, 640, 442, 19, PAPER, 1, 0.5, maxw=485)
                return
        if p["hold"]:
            item = w["items"][p["hold"]]
            if p.get("snap") or item["slot"] in devices.PRICES:
                note = (
                    ("Yüzeye hizalı" if item.get("snapped") else "Yüzey ara") if p.get("snap") else "Serbest"
                )
                self.rect(357, 198, 566, 37, INK, 211)
                self.text(
                    f"{key('snap')}   {note}     {key('weld')}   Kaynak     {key('wrench')}   Anahtar",
                    640,
                    205,
                    20,
                    MINT,
                    1,
                    0.5,
                )
        target = aim(w, p) if not p["hold"] else None
        obj = w["items"].get(p["hold"] or (target[1] if target and target[0] == "item" else ""), {})
        if obj.get("slot") in FLUIDS:
            self.rect(504, 548, 272, 77, INK, 226)
            self.rect(526, 563, 26, 14, MINT)
            self.rect(531, 567, 16, 9, INK)
            self.rect(520, 575, 40, 37, 0x446D42)
            self.rect(524, 608 - 28 * obj["amount"] / 25, 32, 28 * obj["amount"] / 25, MINT)
            self.text(NAMES[obj["slot"]], 579, 558, 20, PAPER, 2)
            self.text(f"{obj['amount']:.2f} L", 579, 581, 26, AMBER, 2)
        elif obj.get("weld"):
            self.text(key("weld") + "   Kaynağı sök", 640, 491, 22, MINT, 2, 0.5)
        if p["hold"] and obj.get("slot") in survival.GUNS:
            self.rect(916, 634, 333, 58, INK, 223)
            self.text(f"{NAMES[obj['slot']]}    {obj['ammo']} mermi", 943, 648, 23, PAPER, 2)
            self.text("Sol fare  Ateş     " + key("drop") + "  Bırak", 40, 660, 20, PAPER, 2)
            self.circle(640, 360, 3, AMBER if w["tick"] - p.get("hit_tick", -100) < 9 else PAPER)
            return
        if p["hold"]:
            outlines(w, p, cam, origin, self.s)
            power = obj.get("swing", 0.0)
            if abs(power) >= 0.1:
                self.rect(519, 454, 242, 44, INK, 222)
                self.rect(531, 486, 218 * abs(power), 4, AMBER if abs(power) >= 0.19 else GRAY)
                direction = "Sağa" if power > 0 else "Sola"
                self.text(
                    f"{direction}   %{round(abs(power) * 100)}    {key('drop')} Bırak",
                    640,
                    458,
                    20,
                    PAPER,
                    2,
                    0.5,
                )
        self.circle(640, 360, 3.7, INK)
        self.circle(640, 360, 2.35, PAPER)
        h = hint(w, p)
        if h:
            self.rect(481, 400, 318, 39, INK, 224)
            self.text(key("use") + "   " + h, 640, 407, 22, AMBER, 1, 0.5, maxw=300)
        if guide or p["hold"] or w["tick"] < 650:
            tips = (
                f"{key('drop')} Bırak   Sağ fare Döndür   Tekerlek Mesafe   {key('weld')} Kaynak"
                if p["hold"]
                else f"{key('use')} Etkileşim    {key('remove')} Sök    {key('enter')} Bin    {key('guide')} Rehber    {key('map')} Harita"
            )
            self.rect(28, 654, 518, 39, INK, 199)
            self.text(tips, 43, 663, 18, PAPER, 2, maxw=488)
        if guide:
            self.guide(w, p, cam, origin, config, map_open)

    def guide(self, w, p, cam, origin, config, map_open=False):
        cid = nearest(w, p, 48)
        if cid is None:
            return
        c = w["cars"][cid]
        rows = []
        for k in ("motor", "battery", "radiator", "wheel", "seat", "fuel", "oil", "coolant"):
            if k in FLUIDS:
                value = f"{c[k]:.1f} L"
                ok = c[k] > 0.2
            else:
                have = sum(part(s) == k for s in c["parts"])
                need = 4 if k == "wheel" else 1
                ok = "seat_0" in c["parts"] if k == "seat" else have >= need
                value = f"{have}/{need}" if k == "wheel" else "Hazır" if ok else "Eksik"
            rows.append((NAMES[k], ok, value))
        self.rect(983, 26, 269, 327, INK, 223)
        self.text("SERVİS LİSTESİ", 1004, 42, 22, AMBER, 1, spacing=1)
        self.text(MODELS[c["model"]][0], 1004, 72, 20, GRAY, 2)
        for i, (label, ok, value) in enumerate(rows):
            y = 109 + i * 29
            self.text(label, 1004, y, 21, PAPER, 0)
            self.text(value, 1231, y, 20, MINT if ok else AMBER, 2, 1)
        if cid == "0" and abs(p["z"]) < 27 and not p["hold"]:
            if p["z"] > 7:
                note = "Servis salonuna gir"
            elif (
                any(-23 < o["z"] < -13 for o in w["items"].values())
                and min(w["doors"]["left"], w["doors"]["right"]) < 0.9
            ):
                note = "Dış parçalar için garajı aç"
            elif any(
                o["z"] > 7
                and abs(o["z"]) < 13
                and abs(o["x"]) < 18
                and o["slot"] in ("battery", "oil", "coolant", "fuel")
                and not (c.get(o["slot"]) or o["slot"] in c["parts"])
                for o in w["items"].values()
            ):
                note = "Ofis ve depoyu da ara"
            elif not missing(c):
                note = keystr(config["keys"]["enter"]) + " ile sürücü koltuğuna geç"
            else:
                note = "Parçayı al, yuvaya bak."
            self.rect(983, 358, 269, 47, INK, 214)
            self.text(note, 997, 370, 20, AMBER, 1, maxw=240)

        def tag(x, y, z, label):
            u, v = x - p["x"], z - p["z"]
            if u * math.sin(p["a"]) - v * math.cos(p["a"]) < 0.35:
                return
            pt = r.get_world_to_screen((x, y, z - origin), cam)
            x = (pt.x - self.x) / self.s
            y = (pt.y - self.y) / self.s
            if map_open and x < 340 and y < 400:
                return
            if 55 < x < 1220 and 38 < y < 620 and not (x > 930 and y < 380):
                self.rect(x - 55, y - 13, 110, 26, INK, 208)
                self.text(label, x, y - 11, 18, PAPER, 1, 0.5, maxw=105)
                self.circle(x, y + 19, 3, AMBER)

        if not p["hold"]:
            for i, obj in w["items"].items():
                if (
                    dist(p, obj) < 14
                    and (p["z"] > 7) == (obj["z"] > 7)
                    and (p["z"] < -13) == (obj["z"] < -13)
                    and (p["z"] <= 7 or abs(p["z"]) > 13 or (p["x"] + 6) // 12 == (obj["x"] + 6) // 12)
                ):
                    tag(obj["x"], obj["y"] + 0.86, obj["z"], part_label(obj))
            for k in ("left", "right", "room0", "room-12", "room12"):
                if w["doors"][k] < 0.85:
                    x, z, _, _ = leaf(k, w["doors"][k])
                    if math.hypot(x - p["x"], z - p["z"]) < 6:
                        tag(x, 1.95, z, "Kapı")
