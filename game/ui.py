import math
import os
from pathlib import Path

import pyray as r

from . import haul
from .interaction import label as part_label
from .interaction import ray, sockets
from .layout import (
    FLUIDS,
    MODELS,
    NAMES,
    cabin,
    dist,
    leaf,
    missing,
    part,
    rotate,
)
from .layout import PROFILE as DIMENSIONS
from .render import col
from .sim import fault, hint, nearest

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
    "guide": "TAB",
    "ignition": "I",
    "lights": "L",
    "up": "UP",
    "down": "DOWN",
    "hand": "SPACE",
    "camera": "C",
    "reset": "T",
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
                else (width * 0.43, 0.277 if m != "sedan" else 0, 0.39 if m == "sedan" else 0),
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
        self.text("DUSTBOUND     /     0.2", 1194, 648, 18, PAPER, 2, 1, 1)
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

    def hud(self, w, p, cam, origin, config, guide, third):
        def key(k):
            return keystr(config["keys"][k])

        t = w["clock"]
        self.rect(28, 25, 166, 42, INK, 206)
        self.text(f"{int(t):02d}:{int(t * 60) % 60:02d}", 46, 31, 27, PAPER, 2)
        self.text(f"{len(w['people'])}/{w['limit']}", 176, 35, 21, AMBER, 2, 1)
        if p["car"]:
            c = w["cars"][p["car"]]
            if config["display"]:
                self.rect(858, 535, 394, 158, INK, 229)
                self.rect(858, 535, 5, 158, AMBER)
                self.text(f"{round(abs(c['speed']) * 3.6):03d}", 883, 544, 65, PAPER, 2)
                self.text("km/h", 998, 576, 20, GRAY, 2)
                g = c["gear"]
                self.text(
                    ("A " if config["auto"] else "M ") + ("R" if g == -1 else "N" if not g else str(g)),
                    1226,
                    548,
                    39,
                    AMBER,
                    2,
                    1,
                )
                self.text(f"{c['rpm']:.0f} d/d", 1226, 592, 20, GRAY, 2, 1)
                self.rect(885, 619, 341, 4, GRAY, 55)
                self.rect(885, 619, 341 * c["rpm"] / 7000, 4, AMBER)
                self.text(
                    f"{c['fuel']:.1f} L    {c['temp']:.0f} °C    {c['health']:.0f}% motor",
                    885,
                    634,
                    20,
                    AMBER if c["temp"] < 100 else DANGER,
                    2,
                )
                self.text(f"{c['km']:08.2f} km", 1226, 662, 19, PAPER, 2, 1)
                self.text(
                    MODELS[c["model"]][0] + ("  V" + str(c["cylinders"]) if "motor" in c["parts"] else ""),
                    885,
                    661,
                    19,
                    GRAY,
                    2,
                    maxw=193,
                )
            tips = f"{key('ignition')} Kontak     {key('lights')} Far     {key('camera')} Kamera     {key('enter')} İn"
            self.rect(28, 645, 458, 48, INK, 202)
            self.text(tips, 43, 657, 21, PAPER, 2, maxw=425)
            if c["model"] == "truck" and p["seat"] == "seat_0":
                if c.get("trailer"):
                    note = key("fill") + "  Dorseyi ayır"
                else:
                    pin = min(
                        (haul.pin_distance(c, t) for t in w.get("trailers", {}).values() if not t["tow"]),
                        default=None,
                    )
                    note = (
                        ""
                        if pin is None
                        else f"Dorse pimi   {pin:.1f} m   •   "
                        + (
                            key("fill") + "  Bağla"
                            if pin <= 1.42
                            else "Geri yanaş"
                            if pin < 18
                            else "Sol banket"
                        )
                    )
                if note:
                    self.rect(28, 597, 458, 42, INK, 202)
                    self.text(note, 43, 606, 20, MINT, 2, maxw=425)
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
                self.rect(460, 26, 360, 43, INK, 221)
                self.text(warning, 640, 34, 22, AMBER, 1, 0.5)
            return
        if p["hold"]:
            outlines(w, p, cam, origin, self.s)
        self.circle(640, 360, 3.7, INK)
        self.circle(640, 360, 2.35, PAPER)
        h = hint(w, p)
        if h:
            self.rect(481, 400, 318, 39, INK, 224)
            self.text(key("use") + "   " + h, 640, 407, 22, AMBER, 1, 0.5, maxw=300)
        self.rect(28, 648, 570, 44, INK, 201)
        tips = (
            f"{key('drop')} Bırak   {key('run')}+{key('drop')} Fırlat   Sağ fare Döndür   Tekerlek Mesafe"
            if p["hold"]
            else f"{key('use')} Etkileşim    {key('remove')} Sök    {key('enter')} Bin    {key('guide')} Rehber"
        )
        self.text(tips, 44, 658, 21, PAPER, 2, maxw=536)
        if guide:
            self.guide(w, p, cam, origin, config)

    def guide(self, w, p, cam, origin, config):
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
