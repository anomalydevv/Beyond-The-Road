"""Dustbound / oyun giriş noktası."""

import json
import math
import os
import random
import sqlite3
import sys
import time
from pathlib import Path

import pyray as r

from game import art, devices, network, storage, survival
from game.layout import NAMES
from game.render import Scene, col
from game.sim import STEP, new_world, player, tick
from game.ui import (
    AMBER,
    CODES,
    GRAY,
    INK,
    KEYS,
    LABELS,
    PROFILE,
    UI,
    defaults,
    keystr,
)

RES = [(960, 540), (1280, 720), (1920, 1080)]
ERRORS = (OSError, sqlite3.Error, ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError)


def read_settings():
    d = defaults()
    try:
        saved = storage.settings()
        if not isinstance(saved, dict):
            return d
        for k in d:
            value = saved.get(k)
            if type(value) != type(d[k]):
                continue
            if k == "keys":
                if set(value) <= set(KEYS) and all(i in CODES and i not in (0, 256) for i in value.values()):
                    if value.get("guide") == r.KEY_TAB and "map" not in value:
                        value.pop("guide")
                    d[k].update(value)
                    for new in ("guide", "map", "mirror"):
                        if new not in value and list(d[k].values()).count(d[k][new]) > 1:
                            d[k][new] = next(
                                i
                                for i in (r.KEY_TAB, *range(r.KEY_A, r.KEY_Z + 1))
                                if i not in d[k].values() and i != r.KEY_M
                            )
                    # Recover old bindings that used the host shortcut.
                    for action, code in value.items():
                        if code == r.KEY_M:
                            preferred = getattr(r, "KEY_" + KEYS[action])
                            d[k][action] = next(
                                i
                                for i in (preferred, *range(r.KEY_A, r.KEY_Z + 1))
                                if i not in d[k].values() and i != r.KEY_M
                            )
            elif (
                isinstance(value, bool)
                or (k in ("res", "detail") and value in range(3))
                or (k == "fov" and 50 <= value <= 96)
                or (k == "sens" and 0.25 <= value <= 3)
            ):
                d[k] = value
    except (OSError, ValueError, TypeError) as exc:
        print("Ayarlar okunamadı:", exc)
    return d


class Game:
    def __init__(self):
        self.cfg = read_settings()
        self.ui = UI()
        self.scene = None
        self.w = None
        self.host = None
        self.transfer = None
        self.client = None
        self.finder = None
        self.rooms = {}
        self.mode = "home"
        self.pid = "0"
        self.done = False
        self.note = ""
        self.expiry = 0
        self.slot = 1
        self.saves = {}
        self.pending = None
        self.page = 0
        self.field = ""
        self.values = {
            "name": "Sürücü" + str(random.randint(10, 99)),
            "room": "Çöl ekibi",
            "code": "",
            "ip": "",
        }
        self.limit = 4
        self.guide = False
        self.map_open = False
        self.third = False
        self.yaw = 0.0
        self.look = 0.0
        self.prev_heading = 0.0
        self.prev_car = ""
        self.purchase = None
        self.acc = 0
        self.wait = 0
        self.last_pop = {}
        self.sync_saves()
        if not self.saves:
            self.ui.focus = 1

    def message(self, s):
        self.note = str(s)
        self.expiry = time.monotonic() + 3.7

    def sync_saves(self):
        try:
            self.saves = storage.saves()
        except ERRORS:
            self.message("Kayıt klasörüne erişilemiyor")

    def go(self, mode):
        self.mode = mode
        self.transfer = None
        self.menu_roster = None
        self.ui.focus = 0
        if mode == "game":
            r.disable_cursor()
            self.wait = 2
        else:
            r.enable_cursor()

    def shutdown(self):
        for obj in (self.host, self.client, self.finder):
            if obj:
                obj.close()
        self.host = self.client = self.finder = None
        self.w = None
        self.purchase = None
        self.pid = "0"
        self.values["code"] = ""
        if self.scene:
            self.scene.clear()
            self.scene = None

    def end(self, quit_game=False):
        self.shutdown()
        self.sync_saves()
        self.go("home")
        self.done = quit_game

    def begin(self, kind, slot=1, backup=False):
        self.copy_to = None
        self.kind = kind
        self.slot = slot
        self.backup = backup
        self.stage = 0
        self.acc = 0
        self.prev_car = ""
        self.third = False
        self.guide = False
        self.map_open = False
        if kind == "load" and "kişi" in self.saves.get(slot, ("", ""))[1]:
            self.go("resume_lan")
        else:
            self.go("loading")

    def resume_lan(self):
        u = self.ui
        u.title("Yerel ağ kaydını aç")
        u.text("Oda şifresi kaydedilmez. İstersen bu oturuma yeni bir şifre koyabilirsin.", 80, 184, 23)
        u.navigation(5 if self.copy_to else 4)
        if self.copy_to and u.button("Kapasite", 643, 243, 425, 54, str(self.limit) + " kişi"):
            self.limit = 2 if self.limit == 8 else self.limit + 1
        if self.copy_to:
            u.text(f"Yuva {self.copy_to} için ayrı kopya", 645, 322, 22, AMBER)
        if u.button("Oda adı", 80, 243, 505, 54, self.values["room"]):
            self.edit("room", "Oda adı", "resume_lan")
        if u.button("Oda şifresi", 80, 313, 505, 54, "•" * len(self.values["code"]) or "Yok"):
            self.edit("code", "Oda şifresi", "resume_lan")
        if u.button("Odayı aç", 80, 416):
            self.go("loading")
        if u.button("Geri", 80, 478) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("load")

    def loading(self):
        labels = [
            "Dünya hazırlanıyor",
            "Servis salonu kuruluyor",
            "Araç parçaları hazırlanıyor",
            "Yol oluşturuluyor",
            "Oturum açılıyor",
        ]
        self.ui.progress(
            "Sunucu bekleniyor" if self.kind == "join" and not self.w else labels[self.stage], self.stage / 4
        )
        if self.stage == 0:
            if self.kind == "join":
                if not self.client:
                    self.client = network.Client(self.values["ip"], self.values["name"], self.values["code"])
                self.client.poll()
                if not self.client.state:
                    return
                self.pid = self.client.pid
                self.w = self.client.state
            else:
                if self.kind == "load":
                    self.w = storage.load(self.slot, self.backup)
                    if self.copy_to:
                        self.w["limit"] = self.limit
                else:
                    self.w = new_world(random.randrange(1, 1000000), self.limit if self.kind == "host" else 1)
                storage.restore(self.w, "0", player(self.values["name"]))
                if self.w["limit"] > 1:
                    self.host = network.Host(self.w, self.values["room"], self.values["code"])
                    if self.copy_to:
                        storage.save(self.w, self.copy_to, new_only=True)
                        self.slot = self.copy_to
                        self.copy_to = None
            self.scene = Scene()
        elif self.stage == 1:
            self.scene.prepare(art.garage)
        elif self.stage == 2:
            for m in {c["model"] for c in self.w["cars"].values()}:
                self.scene.prepare(art.chassis, (m,))
        elif self.stage == 3:
            p = self.w["people"][self.pid]
            self.yaw, self.look = p["a"], p["look"]
            self.prev_car = p["car"]
            if p["car"]:
                self.prev_heading = self.w["cars"][p["car"]]["a"]
            i = math.floor(p["z"] / 256)
            args = (
                i,
                self.w["seed"],
                self.cfg["detail"],
                round((p["x"] - art.road(p["z"], self.w["seed"])) / 256),
            )
            self.scene.prepare(art.desert, args)
        else:
            self.go("game")
            if self.host:
                self.message(
                    "Oda açıldı  •  " + (" / ".join(self.host.addresses) or "Ağ bağlantısını kontrol et")
                )
            elif self.kind != "load":
                self.message("Kapıya bakıp " + keystr(self.cfg["keys"]["use"]) + " ile aç")
            return
        self.stage += 1

    def save(self):
        if self.client:
            return
        storage.save(self.w, self.slot)
        self.sync_saves()
        self.message("Oyun kaydedildi  •  Yuva " + str(self.slot))

    def command(self, me, active):
        cfg = self.cfg
        keys = cfg["keys"]
        events = []
        down = []
        if me["car"]:
            heading = self.w["cars"][me["car"]]["a"]
            if self.prev_car != me["car"]:
                self.yaw, self.look = heading, 0
            else:
                self.yaw += heading - self.prev_heading
            self.prev_heading = heading
        self.prev_car = me["car"]
        if active and self.wait <= 0:
            if me.get("dead"):
                for code, value in ((r.KEY_ONE, -1), (r.KEY_TWO, 0), (r.KEY_THREE, 1)):
                    if r.is_key_pressed(code):
                        events.append(["respawn", value])
                return [self.yaw, self.look, [], events]
            delta = r.get_mouse_delta()
            if not r.is_mouse_button_down(1) or not me["hold"]:
                self.yaw += delta.x * 0.00235 * cfg["sens"]
                self.look = max(-1.5, min(1.5, self.look - delta.y * 0.00235 * cfg["sens"]))
            elif delta.x:
                events.append(["rotate", delta.x * 0.017])
            if me["hold"] and r.is_mouse_button_down(1) and delta.y:
                events.append(["tilt", delta.y * 0.017])
            if me["hold"] and r.get_mouse_wheel_move():
                events.append(["reach", r.get_mouse_wheel_move() * 0.18])
            for k, code in keys.items():
                if k in network.KEYS:
                    if r.is_key_down(code):
                        down.append(k)
                elif r.is_key_pressed(code):
                    if k == "camera" and me["car"]:
                        self.third = not self.third
                    elif k == "map":
                        self.map_open = not self.map_open
                    elif k == "mirror" and me["car"]:
                        self.scene.wide_mirror = not self.scene.wide_mirror
                    elif k == "guide":
                        self.guide = not self.guide
                    elif k in network.ACTIONS and not (cfg["auto"] and k in ("up", "down")):
                        events.append([k, int(k == "drop" and r.is_key_down(keys["run"]))])
            gun = bool(me["hold"] and self.w["items"].get(me["hold"], {}).get("slot") in survival.GUNS)
            if r.is_mouse_button_down(0) and me["hold"]:
                down.append("fire" if gun else "polish")
            if r.is_mouse_button_released(0):
                events.append(["release", 0])
            if r.is_mouse_button_pressed(0):
                events.append(["shoot" if gun else "take", 0])
            elif r.is_mouse_button_down(0) and not me["hold"] and abs(delta.y) + abs(delta.x) > 0:
                events.append(["drag", (delta.y - delta.x) * 0.018])
            if cfg["auto"]:
                down.append("auto")
        dragging = me.get("drag") or me.get("drag_car")
        if dragging and (not active or not r.is_mouse_button_down(0)) and ["release", 0] not in events:
            events.append(["release", 0])
        self.wait -= 1
        return [self.yaw, self.look, down, events]

    def update(self, dt):
        if self.host and self.mode == "game" and r.is_key_pressed(r.KEY_M):
            self.go("teleport")
        elif self.mode == "game" and self.wait <= 0 and r.is_key_pressed(self.cfg["keys"]["use"]):
            shopper = self.w["people"][self.pid]
            if devices.counter(self.w, shopper) and not shopper.get("wrench") and not shopper.get("pour"):
                self.go("shop")
        active = self.mode == "game"
        if not active and not (self.host or self.client):
            return
        me = self.w["people"][self.pid]
        cmd = self.command(me, active)
        if self.purchase is not None:
            cmd[3].append(["trade", self.purchase])
            self.purchase = None
        if self.client:
            self.client.poll(cmd)
            self.w = self.client.view()
            self.w["people"][self.pid].update(a=self.yaw, look=self.look)
        else:
            if self.host:
                self.host.poll()
            keys = network.control(self.w, "0", cmd)
            inp = {"0": keys}
            if self.host:
                inp.update(self.host.keys)
            self.acc += min(0.15, dt)
            while self.acc >= STEP:
                tick(self.w, inp)
                self.acc -= STEP
        if active and getattr(self, "pop_sound", None):
            listener = self.w["people"][self.pid]
            for i, c in self.w["cars"].items():
                if c.get("pop", 0) > 0 and self.last_pop.get(i) != c["pop_tick"]:
                    self.last_pop[i] = c["pop_tick"]
                    d = math.hypot(listener["x"] - c["x"], listener["z"] - c["z"])
                    if d < 60:
                        r.set_sound_volume(self.pop_sound, 0.48 / (1 + 0.09 * d))
                        r.play_sound(self.pop_sound)
        if active and r.is_key_pressed(r.KEY_ESCAPE):
            self.go("pause")

    def options(self):
        u = self.ui
        d = self.cfg
        u.title("Ayarlar")
        u.navigation(12)
        choices = [
            ("auto", "Vites", "Otomatik" if d["auto"] else "Manuel"),
            ("detail", "Grafik", PROFILE[d["detail"]]),
            ("res", "Çözünürlük", " × ".join(map(str, RES[d["res"]]))),
            ("fullscreen", "Tam ekran", None),
            ("video", "Menü videosu", None),
            ("display", "Araç göstergesi", None),
            ("shake", "Kamera hareketi", None),
            ("fov", "Görüş açısı", str(d["fov"]) + "°"),
            ("sens", "Fare hassasiyeti", f"{d['sens']:.2f}"),
        ]
        for j, (k, label, v) in enumerate(choices):
            if u.button(
                label, 78 + (j // 5) * 566, 205 + (j % 5) * 66, 530, 54, v or ("Açık" if d[k] else "Kapalı")
            ):
                if k in ("detail", "res"):
                    d[k] = (d[k] + 1) % 3
                    if k == "res" and not d["fullscreen"]:
                        r.set_window_size(*RES[d[k]])
                elif k == "fov":
                    d[k] = d[k] + 4 if d[k] < 92 else 56
                elif k == "sens":
                    d[k] = d[k] + 0.25 if d[k] < 2.5 else 0.5
                else:
                    d[k] = not d[k]
                    if k == "fullscreen":
                        r.toggle_borderless_windowed()
                storage.settings(d)
        if u.button("Tuşları değiştir", 644, 469, 530, 54):
            self.page = 0
            self.go("keys")
        if u.button("Dinamik çözünürlük", 644, 535, 530, 54, "Açık" if d["adaptive"] else "Kapalı"):
            d["adaptive"] = not d["adaptive"]
            storage.settings(d)
        if u.button("Geri", 78, 582, 260) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("pause" if self.w else "home")

    def bindings(self):
        u = self.ui
        u.title("Tuşlar")
        if self.mode == "bind":
            u.text(self.field_label + " için bir tuşa bas", 80, 244, 35)
            u.text("Esc ile iptal et", 80, 303, 22, GRAY)
            k = r.get_key_pressed()
            if k == r.KEY_ESCAPE:
                self.go("keys")
            elif k in CODES and k:
                if k == r.KEY_M:
                    self.message("M tuşu oda sahibinin ışınlama menüsüne ayrıldı")
                    return
                conflicts = [
                    a
                    for a, b in self.cfg["keys"].items()
                    if b == k and a != self.field and {a, self.field} != {"hand", "jump"}
                ]
                if conflicts:
                    self.message("Tuş kullanımda • " + LABELS[list(KEYS).index(conflicts[0])])
                else:
                    self.cfg["keys"][self.field] = k
                    storage.settings(self.cfg)
                    self.go("keys")
            return
        items = list(KEYS)[self.page * 10 : self.page * 10 + 10]
        u.navigation(len(items) + 3)
        for j, k in enumerate(items):
            label = LABELS[self.page * 10 + j]
            if u.button(label, 78 + (j // 5) * 568, 204 + (j % 5) * 65, 532, 53, keystr(self.cfg["keys"][k])):
                self.field = k
                self.field_label = label
                self.go("bind")
        if u.button("Sayfa " + str(self.page + 1) + " / 3", 78, 559, 298):
            self.page = (self.page + 1) % 3
        if u.button("Varsayılan tuşlar", 400, 559, 325):
            self.cfg["keys"] = defaults()["keys"]
            storage.settings(self.cfg)
        if u.button("Geri", 751, 559, 260) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("options")

    def edit(self, field, label, return_to):
        self.field = field
        self.field_label = label
        self.buffer = self.values[field]
        self.back = return_to
        self.go("edit")
        while r.get_char_pressed():
            pass

    def editor(self):
        u = self.ui
        u.title(self.field_label)
        ch = r.get_char_pressed()
        while ch:
            if chr(ch).isprintable() and len(self.buffer) < 18:
                self.buffer += chr(ch)
            ch = r.get_char_pressed()
        if r.is_key_pressed(r.KEY_BACKSPACE) or r.is_key_pressed_repeat(r.KEY_BACKSPACE):
            self.buffer = self.buffer[:-1]
        u.rect(80, 210, 600, 72, INK)
        u.text(("•" * len(self.buffer) if self.field == "code" else self.buffer) + "_", 99, 224, 35)
        u.navigation(2)
        if u.button("Tamam", 80, 325, 280):
            v = self.buffer.strip()
            if v or self.field == "code":
                if self.field == "ip":
                    try:
                        if not network.lan(v):
                            raise ValueError
                    except ValueError:
                        self.message("Geçerli bir yerel IPv4 adresi yaz")
                        return
                self.values[self.field] = v
                self.go(self.back)
            else:
                self.message("Bu alanı doldur")
        if u.button("İptal", 390, 325, 290) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go(self.back)

    def network_menu(self):
        u = self.ui
        u.title("Yerel ağ")
        if self.finder:
            try:
                data, src = self.finder.recvfrom(1024)
                title, n, m, locked = json.loads(data)
                if network.lan(src[0]) and type(n) == type(m) == int and len(self.rooms) < 5:
                    self.rooms[src[0]] = network.name(title) + f"   {n}/{m}" + ("   •" if locked else "")
            except (BlockingIOError, ConnectionResetError):
                pass
            except (ValueError, TypeError, RecursionError):
                self.message("Geçersiz oda duyurusu")
        u.navigation(8 + len(self.rooms))
        for j, (k, t) in enumerate((("name", "Oyuncu adı"), ("room", "Oda adı"), ("code", "Oda şifresi"))):
            value = self.values[k] if k != "code" else "•" * len(self.values[k]) or "Yok"
            if u.button(t, 78, 183 + j * 54, 490, 47, value):
                self.edit(k, t, "network")
        if u.button("Kapasite", 78, 345, 490, 47, str(self.limit) + " kişi"):
            self.limit = self.limit % 8 + 1 if self.limit < 8 else 2
        u.text("İlk araç   /   Bozkır 630  •  Dorsesiz", 85, 412, 22, GRAY)
        if u.button("Yeni oda aç", 78, 466, 490, 53):
            self.go("host")
        if u.button("Oda ara", 643, 183, 525):
            if self.finder:
                self.finder.close()
            self.rooms = {}
            self.finder = network.discover()
            self.message("Yerel ağ taranıyor • IP ile de katılabilirsin")
        for j, (ip, info) in enumerate(self.rooms.items()):
            if u.button(info, 643, 240 + j * 44, 525, 41, ip):
                self.values["ip"] = ip
        if u.button("Sunucu IP adresi", 643, 466, 525, 53, self.values["ip"] or "Gir"):
            self.edit("ip", "Sunucu IP adresi", "network")
        if u.button("Katıl", 643, 529, 525, 53):
            if not self.values["ip"]:
                self.message("Listeden bir oda seç veya sunucunun IP adresini yaz")
            else:
                self.begin("join")
        if u.button("Geri", 78, 570, 240) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("home")

    def slots(self):
        u = self.ui
        load = self.mode == "load"
        u.title("Kayıtlar" if load else "Kayıt yuvası seç")
        page = getattr(self, "save_page", 0)
        base = page * 3
        u.navigation(
            5 + sum("Tek oyuncu" in self.saves.get(i, ("", ""))[1] for i in range(base + 1, base + 4))
            if load
            else 5
        )
        for row in range(1, 4):
            i = base + row
            info = self.saves.get(i)
            if u.button(
                f"Yuva {i:02}    " + (info[0] if info else "Boş"),
                78,
                137 + row * 80,
                737,
                65,
                info[1] if info else "",
                not load or bool(info),
            ):
                if load:
                    self.begin("load", i)
                elif info:
                    self.pending = (self.mode, i)
                    self.go("overwrite")
                else:
                    self.begin(self.mode, i)
            if (
                load
                and info
                and "Tek oyuncu" in info[1]
                and u.button("Ağda aç", 833, 137 + row * 80, 274, 65)
            ):
                self.begin("load", i)
                self.copy_to = next(n for n in range(1, len(self.saves) + 2) if n not in self.saves)
                self.go("resume_lan")
        pages = max(2, (max(self.saves, default=0) + 2) // 3)
        if u.button(f"Sayfa {page + 1}/{pages}", 425, 500, 265):
            self.save_page = (page + 1) % pages
        if u.button("Geri", 78, 500, 270) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("home")
        if load:
            u.text("Yerel ağ kayıtlarını açınca oda yeniden kurulur.", 80, 455, 21, GRAY)

    def shop_menu(self):
        p = self.w["people"][self.pid]
        if not devices.counter(self.w, p) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("game")
            return
        u = self.ui
        u.title("Yol marketi")
        u.text(f"{p.get('cash', devices.START)} TL", 1160, 117, 38, AMBER, 1, 1)
        u.navigation(len(devices.PRICES) + 2)
        for i, (slot, cost) in enumerate(devices.PRICES.items()):
            if u.button(
                NAMES[slot],
                80,
                191 + 56 * i,
                547,
                49,
                f"{cost} TL",
                active=not p["hold"] and p.get("cash", devices.START) >= cost,
            ):
                self.purchase = i
                self.go("game")
                return
        o = self.w["items"].get(p["hold"])
        u.text("Elindeki eşya", 703, 193, 24, GRAY, 1)
        u.text(NAMES[o["slot"].split("_")[0]] if o else "Elin boş", 703, 232, 28, AMBER, 1)
        if u.button("Sat", 703, 291, 444, 52, f"{devices.resale(o)} TL" if o else "", active=bool(o)):
            self.purchase = -1
            self.go("game")
            return
        u.text("Almak için elini boşalt.", 703, 379, 22, GRAY)
        u.text("Cihazları ve şalteri Z ile sabitle.", 703, 435, 22)
        u.text("X ile anahtarı al. E ile önce şalteri,", 703, 467, 22)
        u.text("sonra çalıştıracağı cihazları seç.", 703, 499, 22)
        if u.button("Kapat", 80, 607, 279, 49):
            self.go("game")

    def teleport_menu(self):
        if not self.host:
            self.go("game")
            return
        u = self.ui
        people = self.w["people"]
        roster = tuple((i, id(q), bool(q.get("dead"))) for i, q in people.items())
        changed = self.menu_roster is not None and roster != self.menu_roster
        self.menu_roster = roster
        pid = None
        if self.transfer:
            pid, selected = self.transfer
            if people.get(pid) is not selected or selected.get("dead"):
                self.transfer = None
                u.focus = 0
                self.message("Seçilen oyuncu artık uygun değil")
        choosing = bool(self.transfer)
        if r.is_key_pressed(r.KEY_ESCAPE) and choosing:
            self.go("teleport")
            return
        if r.is_key_pressed(r.KEY_M) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("game")
            return
        u.title("Işınlama")
        u.text("Kimin yanına?" if choosing else "Kimi ışınlayacaksın?", 80, 182, 27, AMBER, 1)
        u.text("Oda sahibi", 784, 186, 21, GRAY, 1)
        if choosing:
            u.text(selected["name"], 784, 226, 32, AMBER, 1, maxw=400)
            u.text("Hedef seçince ışınlanır.", 784, 278, 23)
        else:
            u.text("Önce oyuncuyu, ardından", 784, 235, 23)
            u.text("yanına gideceği kişiyi seç.", 784, 267, 23)
        u.text("Eldeki eşya bulunduğu yerde kalır.", 784, 350, 21, GRAY)
        u.text("M   Kapat      Esc   Geri", 784, 397, 21, GRAY)
        rows = [(i, q) for i, q in people.items() if not choosing or i != pid]
        if not rows or len(people) == 1:
            u.text("Henüz başka oyuncu yok.", 784, 457, 22, AMBER)
        u.navigation(len(rows) + 1)
        for j, (i, q) in enumerate(rows):
            status = "Ölü" if q.get("dead") else "Sen" if i == "0" else "Araçta" if q["car"] else "Yaya"
            if u.button(
                q["name"],
                80,
                226 + 51 * j,
                626,
                46,
                status,
                active=not changed and not q.get("dead") and len(people) > 1,
            ):
                if not choosing:
                    self.transfer = i, q
                    u.focus = 0
                else:
                    self.host.move_player(pid, i)
                    self.message(selected["name"] + " ışınlandı • Hedef " + q["name"])
                    self.go("game")
                return
        if u.button("Geri" if choosing else "Kapat", 80, 644, 280, 46):
            self.go("teleport" if choosing else "game")

    def pause(self):
        u = self.ui
        u.title("Oyun menüsü" if self.host or self.client else "Duraklatıldı")
        opts = [
            ("Oyuna dön", "game"),
            ("Kaydet", "save"),
            ("Ayarlar", "options"),
            ("Ana menü", "leave"),
            ("Oyundan çık", "exit"),
        ]
        u.navigation(len(opts))
        for j, (label, k) in enumerate(opts):
            if u.button(label, 79, 205 + j * 62, 407, 52, active=k != "save" or not self.client):
                if k == "save":
                    self.save()
                else:
                    self.go(k)
        if self.host or self.client:
            u.text("Oyun ağda devam ediyor", 569, 218, 29, AMBER, 1)
            if self.host:
                ips = "  /  ".join(self.host.addresses) or "Yerel ağ adresi bulunamadı"
                u.text("IP   " + ips, 569, 269, 25, maxw=625)
                u.text("M   Işınlama menüsü", 569, 598, 23, AMBER)
            for j, p in enumerate(self.w["people"].values()):
                u.text(p["name"], 569, 317 + j * 33, 22)
        if r.is_key_pressed(r.KEY_ESCAPE):
            self.go("game")

    def confirm(self):
        u = self.ui
        if self.mode == "recover":
            u.title("Kayıt açılamadı")
            u.text("Önceki kayıt sürümü denensin mi?", 80, 218, 27)
            u.navigation(2)
            if u.button("Yedeği aç", 80, 320):
                self.begin("load", self.slot, True)
            if u.button("İptal", 80, 380) or r.is_key_pressed(256):
                self.go("home")
        elif self.mode == "overwrite":
            u.title("Dolu kayıt yuvası")
            u.text("İlk kaydettiğinde bu yuvadaki oyun yedeğe taşınacak.", 80, 218, 27)
            u.navigation(2)
            if u.button("Devam et", 80, 320):
                self.begin(*self.pending)
            if u.button("Vazgeç", 80, 380) or r.is_key_pressed(256):
                self.go("home")
        else:
            u.title("Oturumu kapat")
            u.text(
                "Sunucudan ayrılacaksın." if self.client else "Kaydedilmeyen ilerleme kaybolacak.",
                80,
                218,
                27,
            )
            u.navigation(3)
            quit_game = self.mode == "exit"
            if u.button("Vazgeç", 80, 300) or r.is_key_pressed(256):
                self.go("pause")
            if u.button("Kaydet ve çık", 80, 361, active=not self.client):
                self.save()
                self.end(quit_game)
            if u.button("Oturumdan ayrıl" if self.client else "Kaydetmeden çık", 80, 422):
                self.end(quit_game)

    def frame(self, dt):
        u = self.ui
        u.start()
        was_playing = self.mode == "game"
        if self.w and self.mode != "loading":
            try:
                self.update(dt)
            except ERRORS as e:
                if not self.client:
                    raise
                self.end()
                self.message("Bağlantı kesildi • " + str(e))
        if self.w and self.mode != "loading":
            me = self.w["people"][self.pid]
            if was_playing:
                self.scene.adjust_quality(dt, self.cfg)
            cam = self.scene.paint(
                self.w, me, self.third, self.cfg, paused=self.mode != "game" and self.w["limit"] == 1
            )
            if self.mode == "game":
                if not me.get("dead") and len(self.w["people"]) > 1:
                    u.player_names(self.w, me, cam, self.scene.origin)
                u.hud(self.w, me, cam, self.scene.origin, self.cfg, self.guide, self.third, self.map_open)
                if me["timer"] > 0:
                    u.toast(me["msg"])
            else:
                r.draw_rectangle(0, 0, u.width, u.height, col(INK, 209))
        else:
            u.backdrop(self.cfg)
            if self.mode != "home":
                r.draw_rectangle(0, 0, u.width, u.height, col(INK, 139))
        try:
            if self.mode == "home":
                j = u.home(self.saves)
                if j == 0:
                    self.begin(
                        "load",
                        max(self.saves, key=lambda i: time.strptime(self.saves[i][0], "%d.%m.%Y  %H.%M.%S")),
                    )
                elif j in (1, 2, 3, 4):
                    self.go(("", "new", "network", "load", "options")[j])
                elif j == 5:
                    self.done = True
            elif self.mode == "loading":
                if r.is_key_pressed(256):
                    self.end()
                else:
                    self.loading()
            elif self.mode == "pause":
                if not was_playing:
                    self.pause()
            elif self.mode == "shop":
                if not was_playing:
                    self.shop_menu()
            elif self.mode == "teleport":
                if not was_playing:
                    self.teleport_menu()
            elif self.mode == "options":
                self.options()
            elif self.mode in ("keys", "bind"):
                self.bindings()
            elif self.mode == "network":
                self.network_menu()
            elif self.mode == "resume_lan":
                self.resume_lan()
            elif self.mode == "edit":
                self.editor()
            elif self.mode in ("new", "host", "load"):
                self.slots()
            elif self.mode != "game":
                self.confirm()
        except ERRORS as exc:
            if self.mode == "loading":
                self.end()
                if self.kind == "load" and not self.backup and not isinstance(exc, OSError):
                    self.go("recover")
                if self.kind == "join":
                    self.go("network")
            self.message("İşlem başarısız • " + str(exc))
            print(type(exc).__name__, exc)
        if time.monotonic() < self.expiry and not (
            self.mode == "game" and self.w["people"][self.pid]["timer"] > 0
        ):
            u.toast(self.note)


def run(notice="", confirm_update=False):
    os.chdir(Path(__file__).resolve().parent)
    r.set_trace_log_level(4)
    r.set_config_flags(r.FLAG_WINDOW_RESIZABLE | r.FLAG_MSAA_4X_HINT)
    cfg = read_settings()
    r.init_window(*RES[cfg["res"]], "Dustbound | Çöl Yolculuğu")
    r.set_window_min_size(800, 450)
    if cfg["fullscreen"]:
        r.toggle_borderless_windowed()
    r.set_exit_key(0)
    r.set_target_fps(60)
    game = Game()
    if notice:
        game.message(notice)
    r.init_audio_device()
    if r.is_audio_device_ready():
        game.pop_sound = r.load_sound("assets/exhaust.wav")
    try:
        while not game.done:
            if r.window_should_close():
                if game.w and game.mode != "loading":
                    game.go("exit")
                else:
                    break
            active = r.is_window_focused()
            r.set_target_fps(60 if active else 20)
            if not active and game.mode == "game":
                game.go("pause")
            r.begin_drawing()
            game.frame(r.get_frame_time())
            r.end_drawing()
            if confirm_update:
                from game.updater import confirm_start

                confirm_update = False
                try:
                    confirm_start(Path(__file__).resolve().parent)
                except OSError:
                    game.message("Yeni sürüm açıldı, ancak sürüm tercihi kaydedilemedi.")
    finally:
        game.shutdown()
        if r.is_audio_device_ready():
            r.unload_sound(game.pop_sound)
            r.close_audio_device()
        game.ui.close()
        r.close_window()


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    if "--after-update" in sys.argv:
        run(confirm_update=True)
    elif "--offline" in sys.argv:
        run()
    else:
        from game.updater import launch

        started, notice = launch()
        if not started:
            run(notice)
