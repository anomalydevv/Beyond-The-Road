import math
import os
from pathlib import Path

import pyray as r

from . import carry, customs, devices, disasters, haul, survival, weather
from .interaction import cabin_target, ray, seat_eye, sockets
from .interaction import label as part_label
from .layout import (
    FLUIDS,
    GARAGE_VENDOR,
    CAPS,
    CAN_CAPS,
    BIOMES,
    biome,
    MODELS,
    NAMES,
    ROOF,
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
from .physics import RECOVERY_TIME
from .render import col
from .sim import aim, fault, hint, nearest, recipient, sticker_preview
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
    "lights": "H",
    "up": "UP",
    "down": "DOWN",
    "hand": "SPACE",
    "camera": "C",
    "reset": "T",
    "weld": "Z",
    "boost": "N",
    "ramp": "L",
    "secure": "Y",
    "snap": "V",
    "wrench": "X",
    "power": "Q",
    "map": "TAB",
    "mirror": "J",
    "park": "U",
    "dome": "O",
}
LABELS = [
    "İleri / Gaz",
    "Geri / Fren",
    "Sol",
    "Sağ",
    "Koş / Manuel debriyaj",
    "Eğil",
    "Zıpla",
    "Etkileşim / Tak",
    "Parça sök",
    "Araca bin / İn",
    "Bırak",
    "Dolum (basılı tut) / Dorse",
    "Parça rehberi",
    "Kontak",
    "Farlar",
    "Vites artır",
    "Vites düşür",
    "El freni (basılı tut)",
    "Kamera",
    "Aracı düzelt",
    "Kaynak / Sök",
    "Nitro",
    "Dorse rampası",
    "Araç bağlarını tak / çöz",
    "Yüzeye hizala",
    "İngiliz anahtarı",
    "Araç şalteri",
    "Mini harita",
    "Geniş dikiz aynası",
    "Park frenini çek / bırak",
    "Kabin lambası",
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
        rad = 0.49 if m == "truck" else 0.32 if m == "bike" else 0.36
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
                "seat": (0.38, 0, 0.38) if s == ROOF else (0.223, 0.384, 0.195),
                "battery": (0.167, 0.119, 0.107),
                "radiator": (0.397, 0.237, 0.04),
                "lamp": (0.153, 0.093, 0),
                "fuel": (0, 0.086, 0.086),
                "trunk": (0.654, 0, 0.209)
                if m == "truck"
                else (
                    width * 0.43,
                    0.277 if m not in ("sedan", "sport", "poyraz") else 0,
                    0.39 if m in ("sedan", "sport", "poyraz") else 0,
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


def driving_tip(c, key, guide):
    """Manual gearbox advice based on what is happening under load."""
    if not c["running"] or c["flip"]:
        return ""
    if c["pitch"] < -0.075 and c["speed"] > 3:
        if c.get("clutch") or not c["gear"]:
            return "Motor freni için viteste kal ve debriyajı bırak"
        return "Gazı kes • Hızlanıyorsan frenle, sonra vites küçült"
    if c["pitch"] > 0.075 and c["gear"] >= 0 and c["speed"] < 9:
        if c["gear"] > 1 and c["rpm"] < 2400:
            return key("down") + "  Devir düştü • Bir vites küçült"
        if abs(c["speed"]) < 1.2:
            if not c["gear"]:
                return key("up") + "  Kalkış için birinci vitese geç"
            if c.get("clutch"):
                return key("run") + " tuşunu bırak • Gazı koru"
            if c.get("parked"):
                if c.get("throttle") and c["rpm"] > 1500:
                    return key("park") + "  Park frenini bırak • Gazı koru"
                return key("gas") + "  Motor devrini yükselt"
            if c["speed"] < -0.1:
                return key("brake") + "  Dur • " + key("park") + " ile park frenini çek"
            return key("gas") + "  Birinci viteste gazı koru"
    if guide:
        return f"Yokuşta kalkış • {key('park')} park freni, 1. vites, {key('gas')} gaz, sonra {key('park')} ile bırak"
    return ""


def defaults():
    return {
        "nickname": "",
        "named": False,
        "lan_mode": 0,
        "shared_folder": "",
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
            + [176, 177, 199, 214, 220, 215, 231, 246, 252]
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
        self.mouse_moved = self.oldmouse is not None and self.mouse != self.oldmouse and not any(
            r.is_key_pressed(k) for k in (r.KEY_ENTER, r.KEY_UP, r.KEY_DOWN, r.KEY_TAB)
        )
        self.oldmouse = self.mouse

    def button(self, label, x, y, w=390, h=48, value="", active=True, thumbnail=None):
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
        if thumbnail:
            scale = min(72 / thumbnail.width, (h - 2) / thumbnail.height)
            tw, th = thumbnail.width * scale, thumbnail.height * scale
            box = (self.x + (x + 41 - tw/2) * self.s, self.y + (y + (h-th)/2) * self.s,
                   tw * self.s, th * self.s)
            r.draw_texture_pro(thumbnail, (0, 0, thumbnail.width, thumbnail.height), box, (0, 0), 0, r.WHITE)
            x, w = x + 77, w - 77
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
        buttons = ["Devam et", "Yeni oyun", "Çok oyunculu", "Kayıtlar", "Ayarlar", "Çıkış"]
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

        marker(0, 0, "Garaj", PAPER, -1)
        marker(*GARAGE_VENDOR, "Satıcı", AMBER, 1)
        for n in nearby(focus["z"], w.get("route", 1)):
            x, _, z, k = stop(n, w["seed"])
            camp = w.get("camps", {}).get(str(n))
            hostile = camp and camp["members"]
            marker(x, z, "Kabile" if hostile else STOPS[k], DANGER if hostile else AMBER, -1 if n % 2 else 1)
        if t := w.get("tornado"):
            marker(t["x"], t["z"], "Hortum", DANGER, 1)
            self.line(*project(t["x"], t["z"]), *project(t["x"] + 5*t["vx"], t["z"] + 5*t["vz"]), 2, DANGER)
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
        climate = weather.conditions(w["seed"], w["tick"]).name
        if weather.dust(w["seed"], w["tick"], p["x"], p["z"]) > 0.12:
            climate = "Kum fırtınası"
        self.text(
            f"{int(t):02d}:{int(t * 60) % 60:02d}   {climate}",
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

    def circuits(self, w, p, cam, origin, target):
        """Overlay the circuits through the bodywork while the wrench is out."""
        eye, focus = cam.position, cam.target

        def project(pos):
            x, y, z = pos
            z -= origin
            depth = ((x-eye.x)*(focus.x-eye.x) + (y-eye.y)*(focus.y-eye.y) + (z-eye.z)*(focus.z-eye.z))
            if depth < 0.06:
                return None
            xy = r.get_world_to_screen((x, y, z), cam)
            return ((xy.x - self.x) / self.s, (xy.y - self.y) / self.s)

        def pin(pt, color):
            x, y = pt
            self.circle(x, y, 8, INK)
            self.circle(x, y, 5, color)

        def wire(a, b, color, dashed=False):
            if not a or not b:
                return
            x, y = a
            dx, dy = b[0]-x, b[1]-y
            count = min(90, max(1, int(math.hypot(dx, dy) / 15))) if dashed else 1
            for j in range(count):
                u, v = j/count, (j + (0.61 if dashed else 1))/count
                line = x+u*dx, y+u*dy, x+v*dx, y+v*dy
                self.line(*line, 5, INK)
                self.line(*line, 2.5, color)
            pin(a, color)
            pin(b, color)

        if not p.get("wrench"):
            if target:
                point = project(target[1])
                if point:
                    pin(point, MINT)
            return
        points = {}
        for key, obj in w["items"].items():
            if obj.get("weld") and dist(p, obj) < 36 and (obj["slot"] in devices.DEVICES or obj["slot"] == "switch"):
                points[key] = project((obj["x"], obj["y"], obj["z"]))
        src = p.get("source")
        for key, pt in points.items():
            obj = w["items"][key]
            if obj.get("control"):
                wire(points.get(obj["control"]), pt, MINT if obj.get("active") else 0x64CEFF)
            if pt and (key == src or key == target or obj.get("panel")):
                pin(pt, AMBER if key in (src, target) else MINT)
        if src in points and target != src and w["items"].get(target, {}).get("slot") != "switch":
            # Keep the pending wire visible when the selected switch is behind the camera.
            start = points[src] or (640, 705)
            end = points.get(target) or (640, 360)
            obj = w["items"].get(target, {})
            wire(start, end, DANGER if obj.get("control") == src else AMBER, True)

    def hud(self, w, p, cam, origin, config, guide, third, map_open=False):
        def key(k):
            return keystr(config["keys"][k])

        if fall := p.get("fall"):
            state = "Ayağa kalkıyorsun" if "stand" in fall else "Araçtan düştün"
            self.rect(435, 633, 410, 47, INK, 208)
            self.text(f"{state}    •    Can  {p['hp']:.0f}", 640, 643, 23, PAPER, 1, .5)
            return
        if p.get("dead"):
            if p.get("crash_until", 0) > w["tick"]:
                self.rect(270, 636, 740, 48, INK, 212)
                self.text("Yeniden doğ     1  Son araç      2  Arkadaş      3  Başlangıç evi",
                          640, 646, 23, PAPER, 1, .5, maxw=706)
                return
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
            self.text(BIOMES[biome(p["z"])], 40, 310, 21, PAPER, 2)
        storm = w.get("tornado")
        if storm and dist(storm, p) < 230:
            gap = dist(storm, p)
            u, v = rotate(storm["x"] - p["x"], storm["z"] - p["z"], -p["a"])
            direction = ("sağda" if u > 0 else "solda") if abs(u) > abs(v) else ("önde" if v < 0 else "arkada")
            warning = "Garajdasın • İçeride kal" if weather.sheltered(p["x"], p["z"]) else (
                "Çekim alanı • Hemen uzaklaş!" if gap < disasters.PULL_RADIUS else "Geçiş hattından uzaklaş"
            )
            self.rect(810, 24, 444, 66, INK, 231)
            self.text(f"HORTUM   {gap:.0f} m  •  {direction}", 829, 29, 24, DANGER, 2)
            self.text(warning, 829, 59, 19, PAPER, 1)
        elif weather.dust(w["seed"], w["tick"], p["x"], p["z"]) > 0.12:
            self.rect(814, 25, 438, 43, INK, 225)
            self.text("Kum fırtınası • Görüş azalıyor", 833, 34, 22, AMBER, 2)
        for group in w.get("camps", {}).values():
            if group["members"] and dist(group, p) < 90:
                count = len(group["members"])
                alert = group["alert"] > w["tick"]
                self.rect(477, 22, 326, 51, INK, 226)
                self.text(f"Zombi kabilesi    •    {count} kaldı", 640, 27, 20, DANGER if alert else AMBER, 2, 0.5)
                self.text("Peşindeler!" if alert else "Gürültüye duyarlılar", 640, 51, 16, PAPER, 1, 0.5)
                break
        else:
            group = None
        for enemy in w.get("zombies", {}).values():
            if enemy.get("champion") and enemy["health"] > 0 and dist(enemy, p) < 24:
                top = 77 if group else 22
                self.rect(486, top, 308, 45, INK, 219)
                self.text("Kabile reisi" if enemy.get("group") else "Muhafız", 640, top+4, 20, PAPER, 2, 0.5)
                self.rect(500, top+33, 280 * enemy["health"] / 380, 5, DANGER)
                break
        hp, food = round(p.get("hp", 100)), round(p.get("food", 100))
        if map_open or min(hp, food) < 35 or (not p["car"] and hp < 100):
            y = 342 if map_open else 26
            self.rect(26, y, 256, 34, INK, 202)
            self.text(f"Can  {hp}", 40, y + 6, 18, DANGER if hp < 35 else MINT, 2)
            self.text(f"Tokluk  {food}", 153, y + 6, 18, DANGER if food < 35 else AMBER, 2)
        if p["car"]:
            c = w["cars"][p["car"]]
            driver = p["seat"] == "seat_0"
            weapon = w["items"].get(p["hold"], {})
            if weapon.get("slot") in survival.GUNS:
                self.rect(500, 625, 350, 68, INK, 222)
                self.text(f"{NAMES[weapon['slot']]}   •   {weapon['ammo']} mermi", 675, 630, 24, MINT, 2, 0.5)
                self.text(f"Sol fare  Ateş     {key('drop')}  Bırak     {key('enter')}  İn", 675, 662, 18, PAPER, 1, 0.5, maxw=326)
                u, v = 640, 360
                if third:
                    x, y, z = seat_eye(c, p["seat"], p["look"])
                    dx, dz = rotate(0, -24 * math.cos(p["look"]), p["a"])
                    point = r.get_world_to_screen((x + dx, y + 24 * math.sin(p["look"]), z + dz - origin), cam)
                    u, v = (point.x - self.x) / self.s, (point.y - self.y) / self.s
                self.circle(u, v, 4.5, INK)
                self.circle(u, v, 3, AMBER if w["tick"] - p.get("hit_tick", -100) < 9 else PAPER)
            elif p["seat"] == ROOF:
                self.rect(392, 590, 496, 37, INK, 220)
                self.text(f"Çatı koltuğu    •    Arkadaşın sana silah verebilir    {key('enter')} İn",
                          640, 598, 18, PAPER, 2, 0.5, maxw=472)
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
                if c.get("roof_rockets"):
                    count = sum(1 for i in c["roof_rockets"] if (o := w["items"].get(i)) and o.get("control")
                                and tuple(o.get("weld", ())[:2]) == ("cars", p["car"]))
                    if count:
                        status.append(f"{key('power')}  Roket ×{count}")
                if c.get("diesel"):
                    status.append(f"DİZEL  Yağ {c['oil']:.1f} L")
                if c.get("parked"):
                    status.append("PARK FRENİ")
                elif c.get("handbrake"):
                    status.append("EL FRENİ")
                if c.get("clutch"):
                    status.append("DEBRİYAJ")
                if c["lights"]:
                    status.append("FAR")
                if c.get("dome"):
                    status.append("KABİN")
                if c.get("slide", 0) > 0.25:
                    status.append("YANLAMA")
                if c.get("nitro", 0) > 0:
                    status.append(f"{key('boost')}  {c['nitro']:.1f} s")
                if status:
                    self.rect(970, 557, 282, 33, INK, 211)
                    self.text("  •  ".join(status), 1235, 563, 18, AMBER, 2, 1, maxw=248)
            if driver and (switch := devices.drive_switch(w, p)):
                obj = w["items"][switch]
                count = len(devices.linked(w, switch))
                state = ("Açık" if obj.get("on") else "Kapalı") if count else "Bağlantı yok"
                self.rect(970, 515, 282, 35, INK, 219)
                self.text(f"{key('power')}   Şalter   •   {state}   ({count})", 985, 520, 20,
                          MINT if obj.get("on") else AMBER, 2, maxw=250)
            if driver and not config["auto"]:
                tip = driving_tip(c, key, guide)
                if tip:
                    self.rect(26, 486, 475, 44, INK, 223)
                    self.text(tip, 42, 496, 20, MINT, 1, maxw=443)
            if guide:
                from .physics import efficiency

                if driver:
                    self.rect(26, 540, 468, 40, INK, 217)
                    brake_keys = f"{key('park')} Park freni    {key('hand')} El freni"
                    if not config["auto"]:
                        brake_keys += f"    {key('run')} Debriyaj"
                    self.text(brake_keys, 42, 549, 19, AMBER, 1, maxw=436)

                self.rect(26, 584, 468, 109, INK, 217)
                title = MODELS[c["model"]][0]
                if "motor" in c["parts"] and not title.endswith(f"V{c['cylinders']}"):
                    title += f"  V{c['cylinders']}"
                self.text(f"{title}    {c['rpm']:.0f} d/d", 42, 592, 21, PAPER, 2, maxw=436)
                self.text(
                    f"{key('gas')} + {key('duck')}   Ön kaldır   •   Frenle indir" if c["model"] == "bike" else
                    f"Motor %{c['health']:.0f}    Uyum %{100 * efficiency(c):.0f}    {key('mirror')} Ayna"
                    + (f"    {key('dome')} Kabin lambası" if p["seat"] != ROOF else ""),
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
                note = haul.driver_tip(w, c, key("secure"))
                if c["model"] == "bike" and not note:
                    note = ("Ön havada   •   Frenle indir" if c.get("wheelie", 0) > 0.09
                            else f"{key('gas')} + {key('duck')}   Ön kaldır")
            if note:
                self.rect(507, 635, 346, 40, INK, 218)
                self.text(note, 680, 643, 21, MINT, 2, 0.5, maxw=326)
            target = None if third else cabin_target(c, p)
            if not third and (p.get("drag_car") or target):
                self.circle(640, 360, 3.7, INK)
                self.circle(640, 360, 2.35, PAPER)
                if not p.get("drag_car"):
                    prompt = "Sol fareyle sürükle"
                    if target == "park":
                        prompt = "Sol tık • Park frenini " + ("bırak" if c.get("parked") else "çek")
                    self.rect(469, 400, 342, 39, INK, 224)
                    self.text(prompt, 640, 407, 22, AMBER, 1, 0.5, maxw=322)
            if not driver:
                return
            if c.get("runaway"):
                self.rect(382, 92, 516, 97, INK, 237)
                self.text(f"AMBELE    {c['runaway']:.1f} sn", 640, 98, 28, DANGER, 2, 0.5)
                self.text(f"{key('gas')} + {key('hand')}  •  Gaz ve el frenini {RECOVERY_TIME:g} sn basılı tut",
                          640, 136, 21, PAPER, 1, 0.5, maxw=480)
                self.rect(404, 171, 472, 6, GRAY, 105)
                self.rect(404, 171, 472 * c["rescue"] / RECOVERY_TIME, 6, MINT)
                return
            warning = ""
            if c.get("motion") and not c["motion"].get("asleep"):
                warning = "Aracın durmasını bekle"
            elif c.get("motion") or c["flip"]:
                warning = key("reset") + " • Aracı düzelt"
            elif missing(c):
                warning = NAMES[part(missing(c)[0])] + " eksik"
            elif fault(c):
                warning = fault(c)
            elif c["oil"] < 0.3:
                warning = "Motor yağı eksik"
            elif c["temp"] > 100:
                warning = "Hararet yüksek"
            elif c.get("diesel") and c["oil"] >= 5:
                warning = key("ignition") + " • Fazla yağ! Ambele riski"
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
            note = f"{key('ramp')}  {ramp_label}"
            if t["ramp"] and t["vehicle"] and haul.loading_offset(t, p)[1] <= haul.RAMP_END + 0.5:
                note += f"     {key('secure')}  Bağları çöz ve bin"
            pos = haul.walkway(t, p["x"], p["z"])
            if pos and pos[1] > 4.71:
                note = "Kapatmak için rampadan çekil"
            self.text(note, 640, 84, 22, AMBER, 2, 0.5)
        if p.get("pour"):
            i, s, ident, mode = p["pour"]
            can = w["items"][ident]
            car = mode in ("fill", "drain")
            other = w["cars"][i][s] if car else w["items"][i]["amount"]
            giving = mode in ("fill", "send")
            src, dst = (can["amount"], other) if giving else (other, can["amount"])
            capacity = CAPS[s] if mode == "fill" else CAN_CAPS[s]
            fluid = "Motorin" if s == "fuel" and can.get("diesel") else NAMES[s]
            goal = f" / {p['dose']:.1f}" if p.get("dose") else ""
            self.rect(396, 397, 488, 107, INK, 236)
            self.text(f"{fluid}    +{p['poured']:.2f}{goal} L", 414, 404, 24, MINT, 2, maxw=450)
            target = "Araç" if mode == "fill" else "Bidon"
            self.text(f"{target}  {dst:.2f} / {capacity} L     Kaynakta  {src:.2f} L", 414, 435, 19, PAPER, 1)
            self.rect(414, 462, 452, 5, GRAY, 130)
            self.rect(414, 462, 452 * dst / capacity, 5, MINT)
            self.text(f"Bırakınca durur    •    {key('run')}  Hassas dolum", 414, 475, 18, PAPER, 1)
            if mode == "fill" and s == "oil" and w["cars"][i].get("diesel"):
                self.rect(396, 504, 488, 35, INK, 235)
                self.text("4 L önerilir • 5 L ambele riski", 414, 509, 19, AMBER, 2)
            return
        if devices.counter(w, p) and not p.get("wrench"):
            self.rect(457, 508, 366, 38, INK, 227)
            self.text(key("use") + "   Satıcı • Al / sat", 640, 515, 22, AMBER, 1, 0.5)
            if w["items"].get(p["hold"], {}).get("slot") in customs.STICKERS:
                self.text("Önizlemek için aracın yanına git", 640, 564, 21, PAPER, 1, 0.5)
                return
        elif p["hold"] and w["items"][p["hold"]]["slot"] in customs.STICKERS:
            slot = w["items"][p["hold"]]["slot"]
            ready = sticker_preview(w, p)
            instruction = "Kaputun veya kapının ortasına bak" if slot in customs.PHOTOS else "Araca yaklaş ve nişan al"
            if ready:
                instruction = key("use") + ("   Sök" if slot == "cleaner" else "   Yapıştır")
            self.circle(640, 360, 3, MINT if ready else PAPER)
            self.rect(382, 585, 516, 80, INK, 226)
            title = ("Önizleme   •   " if ready else "") + NAMES[slot]
            self.text(title, 640, 593, 24, AMBER, 1, 0.5)
            self.text(f"{instruction}     {key('drop')}   Bırak", 640, 630, 20, PAPER, 1, 0.5, maxw=495)
            return
        elif not p["hold"] and not p["car"] and abs(p["x"]) < 18 and -24 < p["z"] < 14 and not p.get("wrench") and w["tick"] < 1500:
            self.rect(26, 599, 398, 36, INK, 221)
            self.text("Satıcı   •   Garaj çıkışının sağında", 40, 605, 20, AMBER, 1)
        if p.get("wrench") or not p["hold"]:
            selected = devices.target(w, p)
            if p.get("wrench"):
                self.circuits(w, p, cam, origin, selected)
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
                    if p.get("source") and not obj:
                        detail = "Şalter seçili • Cihaza bak"
                    elif p.get("source"):
                        detail = (
                            key("use")
                            + "   "
                            + (NAMES.get(obj.get("slot"), "Cihaz"))
                            + (" • Bağlantıyı sök" if obj.get("control") == p["source"] else " • Bağla")
                        )
                y = 566 if p.get("wrench") else 404
                self.rect(385, y, 510, 71, INK, 223)
                self.text(tip, 640, y + 7, 22, AMBER, 1, 0.5)
                self.text(detail, 640, y + 38, 19, PAPER, 1, 0.5, maxw=485)
                return
        if p["hold"]:
            item = w["items"][p["hold"]]
            if item["slot"] == "switch":
                mount = devices.panel_target(w, p)
                reason = devices.panel_error(w, mount)
                if not reason:
                    self.circuits(w, p, cam, origin, mount)
                self.circle(640, 360, 3, PAPER if reason else MINT)
                self.rect(341, 553, 598, 83, INK, 221)
                tip = reason or key("use") + "   Ön panele tak"
                self.text(tip, 640, 561, 24, AMBER if reason else MINT, 2, 0.5, maxw=570)
                self.text(f"{key('weld')}  Serbest kaynak     {key('wrench')}  Anahtar     {key('power')}  Sürüşte aç / kapat",
                          640, 600, 19, PAPER, 1, 0.5)
                return
            if p.get("snap") or item["slot"] in devices.DEVICES:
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
            fill = min(1, obj["amount"] / CAN_CAPS[obj["slot"]])
            self.rect(524, 608 - 28 * fill, 32, 28 * fill, MINT)
            self.text(part_label(obj).split(" • ")[0], 579, 558, 20, PAPER, 2)
            self.text(f"{obj['amount']:.2f} L", 579, 581, 26, AMBER, 2)
            if p["hold"]:
                goal = f"{p['dose']:.1f} L" if p.get("dose") else "Serbest"
                self.rect(396, 497, 488, 39, INK, 226)
                self.text(f"{goal}    •    Tekerlek ±0,1 L    {key('run')} ile ±1 L",
                          640, 505, 20, MINT, 2, 0.5, maxw=458)
        elif obj.get("weld"):
            self.text(key("weld") + "   Kaynağı sök", 640, 491, 22, MINT, 2, 0.5)
        placement = carry.storage_target(w, p, obj) if p["hold"] else None
        if placement:
            text = placement if isinstance(placement, str) else (
                key("drop") + "   " + carry.PLACES[placement[1]] + " yerleştir"
            )
            self.rect(409, 400, 462, 39, INK, 224)
            self.text(text, 640, 407, 22, AMBER if isinstance(placement, str) else MINT, 1, 0.5, maxw=440)
        if p["hold"] and obj.get("slot") in survival.GUNS:
            self.rect(916, 634, 333, 58, INK, 223)
            self.text(f"{NAMES[obj['slot']]}    {obj['ammo']} mermi", 943, 648, 23, PAPER, 2)
            self.rect(26, 650, 500, 43, INK, 210)
            self.text(f"Sol fare  Ateş     {key('enter')}  Silahla bin     {key('drop')}  Bırak", 40, 660, 20, PAPER, 2)
            other = recipient(w, p)
            if other:
                self.rect(440, 402, 400, 42, INK, 224)
                self.text(f"{key('use')}   Silahı ver • {other['name']}", 640, 411, 21, MINT, 2, 0.5, maxw=380)
            self.circle(640, 360, 3, AMBER if w["tick"] - p.get("hit_tick", -100) < 9 else PAPER)
            return
        if p["hold"]:
            outlines(w, p, cam, origin, self.s)
            if part(obj["slot"]) == "seat":
                self.rect(404, 505, 472, 40, INK, 212)
                self.text(f"Çatıya veya kabine bak    •    {key('use')}  Koltuğu tak", 640, 514, 20, MINT, 2, 0.5)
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
        h = "" if placement else hint(w, p)
        if h:
            self.rect(481, 400, 318, 39, INK, 224)
            door = target and (target[0] == "leaf" and target[1] != "drawer"
                               or target[0] == "car" and part(target[2]) == "door")
            control = "Sol tık" if door else key("use")
            if p["hold"] and obj.get("slot") in FLUIDS:
                control = key("fill") + " basılı tut"
            self.text(control + "   " + h, 640, 407, 22, AMBER, 1, 0.5, maxw=300)
        if guide or p["hold"] or w["tick"] < 650:
            tips = (
                f"{key('drop')} Bırak   Sağ fare Döndür   {key('run')} + sağ Yatır   Tekerlek Mesafe   Sağ + tekerlek Yükseklik"
                if p["hold"]
                else f"{key('use')} Etkileşim    {key('remove')} Sök    {key('enter')} Bin    {key('guide')} Rehber    {key('map')} Harita"
            )
            if p["hold"] and obj.get("slot") in FLUIDS:
                tips = f"{key('fill')} Basılı tut    Bırakınca durur    {key('run')} Hassas dolum    {key('drop')} Bidonu bırak"
            self.rect(28, 654, 682 if p["hold"] else 518, 39, INK, 199)
            self.text(tips, 43, 663, 18, PAPER, 2, maxw=652 if p["hold"] else 488)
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
                need = (2 if c["model"] == "bike" else 4) if k == "wheel" else 1
                ok = "seat_0" in c["parts"] if k == "seat" else have >= need
                value = f"{have}/{need}" if k == "wheel" else "Hazır" if ok else "Eksik"
            name = NAMES[k]
            if c.get("diesel"):
                name = {"motor": "Dizel motor", "fuel": "Motorin"}.get(k, name)
                if k == "oil" and c[k] >= 5:
                    ok, value = False, "Fazla!"
            rows.append((name, ok, value))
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
