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

from game import art, customs, devices, network, storage, survival, weather
from game.layout import CARS, FLUIDS, MODELS, NAMES, dist
from game.render import Scene, col
from game.sim import STEP, new_world, player, test_supply, tick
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
LAN_MODES = ("Doğrudan IP", "Ortak klasör", "Oda listesi", "İnternet")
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
            if k in ("nickname", "shared_folder"):
                if value.isprintable() and len(value) <= (18 if k == "nickname" else 240):
                    d[k] = value
            elif k == "lan_mode":
                if value in range(len(LAN_MODES)):
                    d[k] = value
            elif k == "keys":
                if "park" not in value and value.get("lights") == r.KEY_L and value.get("ramp") == r.KEY_H:
                    value["lights"], value["ramp"] = r.KEY_H, r.KEY_L
                if "winch" in value:
                    value["secure"] = value.pop("winch")
                if set(value) <= set(KEYS) and all(i in CODES and i not in (0, 256) for i in value.values()):
                    if value.get("guide") == r.KEY_TAB and "map" not in value:
                        value.pop("guide")
                    d[k].update(value)
                    spare_keys = (*range(r.KEY_A, r.KEY_Z + 1), *range(r.KEY_F1, r.KEY_F12 + 1))
                    for new in ("guide", "map", "mirror", "park", "dome"):
                        if new not in value and list(d[k].values()).count(d[k][new]) > 1:
                            d[k][new] = next(
                                i
                                for i in (r.KEY_TAB, *spare_keys)
                                if i not in d[k].values() and i not in (r.KEY_M, r.KEY_K)
                            )
                    # Recover old bindings that used the host shortcut.
                    for action, code in value.items():
                        if code in (r.KEY_M, r.KEY_K):
                            preferred = getattr(r, "KEY_" + KEYS[action])
                            d[k][action] = next(
                                i
                                for i in (preferred, *spare_keys)
                                if i not in d[k].values() and i not in (r.KEY_M, r.KEY_K)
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
            "name": self.cfg["nickname"] if self.cfg["named"] else "",
            "folder": self.cfg["shared_folder"],
            "room": "Çöl ekibi",
            "code": "",
            "ip": "",
        }
        self.limit = 4
        self.pending_world = None
        self.saved_from = "load"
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
        self.last_shot = {}
        self.sounds = {}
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
        if self.finder and mode != "network":
            self.finder.close()
            self.finder = None
        self.mode = mode
        self.transfer = None
        self.menu_roster = None
        self.ui.focus = 0
        if mode == "tester":
            # Releasing the captured cursor must not select the item under its new position.
            self.ui.oldmouse = None
        if mode == "game":
            r.disable_cursor()
            self.wait = 2
        else:
            for sound in self.sounds.values():
                r.stop_sound(sound)
            r.enable_cursor()

    def shutdown(self):
        self.pending_world = None
        for obj in (self.host, self.client, self.finder):
            if obj:
                obj.close()
        self.host = self.client = self.finder = None
        self.w = None
        self.last_shot.clear()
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

    def require_name(self, back):
        try:
            self.values["name"] = network.player_name(self.values["name"])
        except ValueError:
            self.edit("name", "Oyuncu adını yaz", back)
            return False
        return True

    def begin(self, kind, slot=1, backup=False, *, as_room=False):
        if kind in ("join", "host", "create") and not self.require_name("network"):
            return
        self.pending_world = None
        self.copy_to = None
        self.kind = kind
        self.as_room = as_room
        self.slot = slot
        self.backup = backup
        self.stage = 0
        self.acc = 0
        self.prev_car = ""
        self.third = False
        self.guide = False
        self.map_open = False
        if kind == "load":
            self.saved_from = "lan_load" if as_room else "load"
            try:
                # The backup may have a different capacity from the current slot.
                self.pending_world = storage.load(slot, backup)
            except ERRORS as exc:
                self.message("Kayıt okunamadı • " + str(exc))
                self.go("load" if backup else "recover")
                return
            if self.pending_world["limit"] > 1 or as_room:
                if self.pending_world["limit"] == 1:
                    self.copy_to = next(n for n in range(1, len(self.saves) + 2) if n not in self.saves)
                else:
                    self.values["room"] = self.pending_world.get("room_title", self.values["room"])
                if self.cfg["lan_mode"] == 3:
                    self.cfg["lan_mode"] = 0
                self.go("resume_lan")
                return
        self.go("loading")

    def resume_lan(self):
        u = self.ui
        u.title("Yerel ağ kaydını aç")
        u.text(f"Yuva {self.slot:02}   •   Oda şifresi kaydedilmez. Arkadaşların eski adlarıyla katılsın.", 80, 184, 22)
        u.navigation(6 + bool(self.copy_to) + (self.cfg["lan_mode"] == 1))
        if self.copy_to and u.button("Kapasite", 643, 243, 425, 54, str(self.limit) + " kişi"):
            self.limit = 2 if self.limit == 8 else self.limit + 1
        if self.copy_to:
            u.text(f"Yuva {self.copy_to} için ayrı kopya", 645, 322, 22, AMBER)
        else:
            u.text(f"{self.pending_world['limit']} kişilik oda", 645, 253, 23, AMBER)
        if u.button("Oyuncu adı", 80, 243, 505, 54, self.values["name"] or "Zorunlu"):
            self.edit("name", "Oyuncu adı", "resume_lan")
        if u.button("Oda adı", 80, 307, 505, 54, self.values["room"]):
            self.edit("room", "Oda adı", "resume_lan")
        if u.button("Oda şifresi", 80, 371, 505, 54, "•" * len(self.values["code"]) or "Yok"):
            self.edit("code", "Oda şifresi", "resume_lan")
        if u.button("Odayı aç", 80, 465) and self.require_name("resume_lan"):
            if self.cfg["lan_mode"] == 1 and not self.values["folder"]:
                self.message("Önce ortak klasörü seç")
            else:
                self.go("loading")
        if u.button("Geri", 80, 527) or r.is_key_pressed(r.KEY_ESCAPE):
            self.pending_world = None
            self.go(self.saved_from)
        self.transport_menu("resume_lan", 641, 403)

    def loading(self):
        labels = [
            "Dünya hazırlanıyor",
            "Servis salonu kuruluyor",
            "Araç parçaları hazırlanıyor",
            "Yol oluşturuluyor",
            "Oturum açılıyor",
        ]
        self.ui.progress(
            "Sunucu bekleniyor" if self.kind in ("join", "create") and not self.w else labels[self.stage], self.stage / 4
        )
        if self.stage == 0:
            folder = self.values["folder"] if self.cfg["lan_mode"] == 1 else None
            if self.kind in ("join", "create"):
                if not self.client:
                    self.client = network.Client(self.values["ip"], self.values["name"], self.values["code"],
                                                 folder=folder, title=self.values["room"],
                                                 online=self.cfg["lan_mode"] == 3,
                                                 create=self.limit if self.kind == "create" else 0)
                self.client.poll()
                if not self.client.state:
                    return
                self.pid = self.client.pid
                self.w = self.client.state
            else:
                if self.kind == "load":
                    self.w, self.pending_world = self.pending_world, None
                    if self.copy_to:
                        self.w["limit"] = self.limit
                else:
                    self.w = new_world(random.randrange(1, 1000000), self.limit if self.kind == "host" else 1)
                nick = network.player_name(self.values["name"]) if self.w["limit"] > 1 else "Sürücü"
                storage.restore(self.w, "0", player(nick))
                if self.w["limit"] > 1:
                    self.host = network.Host(self.w, self.values["room"], self.values["code"],
                                             folder=folder, announce=self.cfg["lan_mode"] == 2)
                    self.w["room_title"] = self.host.title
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
            if self.host and self.host.room:
                self.message("Ortak klasörde oda açıldı  •  " + self.host.title)
            elif self.host:
                self.message(
                    "Oda açıldı  •  " + (" / ".join(self.host.addresses) or "Ağ bağlantısını kontrol et")
                )
            elif self.kind != "load":
                self.message("Kapıya bakıp sol tıkla veya sürükle")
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
            car = self.w["cars"][me["car"]]
            heading = car["a"]
            if self.prev_car != me["car"]:
                self.yaw, self.look = heading, 0
            elif not car.get("motion"):
                self.yaw += heading - self.prev_heading
            if not car.get("motion") or self.prev_car != me["car"]:
                self.prev_heading = heading
        self.prev_car = me["car"]
        if active and self.wait <= 0:
            if me.get("dead"):
                for code, value in ((r.KEY_ONE, -1), (r.KEY_TWO, 0), (r.KEY_THREE, 1)):
                    if r.is_key_pressed(code):
                        events.append(["respawn", value])
                return [self.yaw, self.look, [], events]
            delta = r.get_mouse_delta()
            fluid = me["hold"] and self.w["items"].get(me["hold"], {}).get("slot") in FLUIDS
            if fluid and (r.is_key_down(keys["fill"]) or r.is_key_down(keys["use"])):
                down.append("flow")
            if not r.is_mouse_button_down(1) or not me["hold"]:
                self.yaw += delta.x * 0.00235 * cfg["sens"]
                self.look = max(-1.5, min(1.5, self.look - delta.y * 0.00235 * cfg["sens"]))
            elif delta.x:
                events.append(["roll" if r.is_key_down(keys["run"]) else "rotate", delta.x * 0.017])
            if me["hold"] and r.is_mouse_button_down(1) and delta.y:
                events.append(["tilt", delta.y * 0.017])
            if me["hold"]:
                wheel = r.get_mouse_wheel_move()
                if wheel:
                    if r.is_mouse_button_down(1):
                        events.append(["lift", wheel * 0.12])
                    elif fluid:
                        events.append(["dose", wheel * (1 if r.is_key_down(keys["run"]) else 0.1)])
                    else:
                        events.append(["reach", wheel * 0.18])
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
        if self.mode == "game" and self.can_test() and r.is_key_pressed(r.KEY_K):
            self.go("tester")
        elif self.host and self.mode == "game" and r.is_key_pressed(r.KEY_M):
            self.go("teleport")
        elif self.mode == "game" and self.wait <= 0 and r.is_key_pressed(self.cfg["keys"]["use"]):
            shopper = self.w["people"][self.pid]
            if devices.counter(self.w, shopper) and not shopper.get("wrench") and not shopper.get("pour"):
                self.expiry = 0
                self.go("shop")
        active = self.mode == "game"
        if not active and not (self.host or self.client):
            return
        me = self.w["people"][self.pid]
        cmd = self.command(me, active)
        if self.purchase is not None:
            cmd[3].append(self.purchase)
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
        if active and self.sounds:
            listener = self.w["people"][self.pid]
            t = self.w.get("tornado")
            wind = weather.dust(self.w["seed"], self.w["tick"], listener["x"], listener["z"]) * 0.38
            if t and not weather.sheltered(listener["x"], listener["z"]):
                wind = max(wind, t["strength"] * max(0, 1 - dist(t, listener) / 145) ** 2)
            for effect, volume in (("gust", wind * 0.75), ("flow", 0.29 if listener.get("pour") else 0)):
                sound = self.sounds[effect]
                if volume > 0.005:
                    r.set_sound_volume(sound, volume)
                    if not r.is_sound_playing(sound):
                        r.play_sound(sound)
                elif r.is_sound_playing(sound):
                    r.stop_sound(sound)
            for pid, p in self.w["people"].items():
                if self.w["tick"] - p.get("shot", -100) < 8 and p["shot"] != self.last_shot.get(pid):
                    self.last_shot[pid] = p["shot"]
                    d = dist(listener, p)
                    if d < 94:
                        shot = self.sounds["shot"]
                        slot = self.w["items"].get(p["hold"], {}).get("slot")
                        r.set_sound_pitch(shot, {"rifle": 0.76, "smg": 1.21}.get(slot, 1))
                        r.set_sound_volume(shot, 0.62 / (1 + 0.08 * d))
                        r.play_sound(shot)
            for i, c in self.w["cars"].items():
                if c.get("pop", 0) > 0 and self.last_pop.get(i) != c["pop_tick"]:
                    self.last_pop[i] = c["pop_tick"]
                    d = math.hypot(listener["x"] - c["x"], listener["z"] - c["z"])
                    if d < 60:
                        r.set_sound_volume(self.sounds["exhaust"], 0.48 / (1 + 0.09 * d))
                        r.play_sound(self.sounds["exhaust"])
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
                if k == r.KEY_K:
                    self.message("K tuşu test menüsüne ayrıldı")
                    return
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
        pages = (len(KEYS) + 9) // 10
        if u.button(f"Sayfa {self.page + 1} / {pages}", 78, 559, 298):
            self.page = (self.page + 1) % pages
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
        folder = self.field == "folder"
        if folder and r.is_key_down(r.KEY_LEFT_CONTROL) and r.is_key_pressed(r.KEY_V):
            self.buffer = (r.get_clipboard_text() or "").strip().strip('"')[:240]
        ch = r.get_char_pressed()
        while ch:
            if chr(ch).isprintable() and len(self.buffer) < (240 if folder else 18):
                self.buffer += chr(ch)
            ch = r.get_char_pressed()
        if r.is_key_pressed(r.KEY_BACKSPACE) or r.is_key_pressed_repeat(r.KEY_BACKSPACE):
            self.buffer = self.buffer[:-1]
        u.rect(80, 210, 1100 if folder else 600, 72, INK)
        u.text(("•" * len(self.buffer) if self.field == "code" else self.buffer) + "_", 99, 224, 35,
               maxw=1060 if folder else 566)
        if folder:
            u.text("Herkesin yazabildiği mevcut klasörün yolunu Ctrl + V ile yapıştır.", 80, 416, 22)
        elif self.field == "name" and self.cfg["nickname"]:
            u.text("Eski kayıttaki karakterin için aynı adı yaz. Önceki adın " + self.cfg["nickname"],
                   80, 416, 21, GRAY, maxw=1060)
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
                if folder:
                    if not v.isprintable() or not Path(v).is_absolute() or not Path(v).is_dir():
                        self.message("Ortak klasör bulunamadı • Tam yolu kontrol et")
                        return
                    self.cfg["shared_folder"] = v
                    storage.settings(self.cfg)
                if self.field == "name":
                    v = network.player_name(v)
                    self.cfg.update(nickname=v, named=True)
                    storage.settings(self.cfg)
                self.values[self.field] = v
                self.go(self.back)
            else:
                self.message("Bu alanı doldur")
        if u.button("İptal", 390, 325, 290) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go(self.back)

    def transport_menu(self, back, x, y):
        mode = self.cfg["lan_mode"]
        u = self.ui
        if u.button("Bağlantı", x, y, 525, 48, LAN_MODES[mode]):
            self.cfg["lan_mode"] = (mode + 1) % (3 if back == "resume_lan" else len(LAN_MODES))
            self.rooms.clear()
            if self.finder:
                self.finder.close()
                self.finder = None
            storage.settings(self.cfg)
            return
        if mode == 1:
            if u.button("Klasör", x, y + 57, 525, 48, self.values["folder"][-24:] or "Seç"):
                self.edit("folder", "Ortak klasör yolu", back)
            u.text("İki bilgisayarda aynı klasörü ve oda adını seç.", x, y + 117, 20, GRAY)
            u.text("Yalnızca izinli ve güvenilir bir paylaşım kullan.", x, y + 146, 20, GRAY)
        elif mode == 3:
            u.text("Aynı oda adı ve şifreyle katılın.", x, y + 70, 22, GRAY)
            u.text("Son kişi çıkınca oda ve ilerleme silinir.", x, y + 106, 21, GRAY)
            u.text("Kayıtlı dünyalar yerel ağda açılır.", x, y + 142, 21, GRAY)
        elif mode == 0:
            u.text("Odayı açan kişi IP adresini Esc ile görebilir.", x, y + 67, 21, GRAY)
            u.text("Ağ bağlantısına izin yoksa ortak klasörü seç.", x, y + 99, 21, GRAY)

    def network_menu(self):
        u = self.ui
        u.title("Çok oyunculu")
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
        mode = self.cfg["lan_mode"]
        u.navigation(10 + (mode == 2) - (mode == 3) + len(self.rooms))
        for j, (k, t) in enumerate((("name", "Oyuncu adı"), ("room", "Oda adı"), ("code", "Oda şifresi"))):
            value = self.values[k] if k != "code" else "•" * len(self.values[k]) or "Yok"
            if k == "name" and not value:
                value = "Zorunlu"
            if u.button(t, 78, 183 + j * 54, 490, 47, value):
                self.edit(k, t, "network")
        if u.button("Kapasite", 78, 345, 490, 47, str(self.limit) + " kişi"):
            self.limit = self.limit % 8 + 1 if self.limit < 8 else 2
        u.text("Özel oda için şifre belirle." if mode == 3 else "Kayıtlı karakterin için aynı adla katıl.", 85, 412, 21, GRAY)
        if u.button("Yeni oda aç", 78, 448, 490, 48) and self.require_name("network"):
            if mode == 3:
                self.begin("create")
            else:
                self.go("host")
        if u.button("Kayıttan oda aç", 78, 504, 490, 48, active=bool(self.saves) and mode != 3):
            self.save_page = 0
            self.go("lan_load")
        self.transport_menu("network", 643, 183)
        if mode == 2 and u.button("Oda ara", 643, 237, 525):
            if self.finder:
                self.finder.close()
            self.rooms = {}
            self.finder = network.discover()
            self.message("Yerel ağ taranıyor • IP ile de katılabilirsin")
        for j, (ip, info) in enumerate(self.rooms.items()):
            if u.button(info, 643, 290 + j * 44, 525, 41, ip):
                self.values["ip"] = ip
        if mode in (0, 2) and u.button("Sunucu IP adresi", 643, 520, 525, 48, self.values["ip"] or "Gir"):
            self.edit("ip", "Sunucu IP adresi", "network")
        if u.button("Katıl", 643, 579, 525, 48):
            if not self.require_name("network"):
                return
            if mode == 1 and not self.values["folder"]:
                self.message("Önce ortak klasörü seç")
            elif mode in (0, 2) and not self.values["ip"]:
                self.message("Listeden bir oda seç veya sunucunun IP adresini yaz")
            else:
                self.begin("join")
        if u.button("Geri", 78, 570, 240) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("home")

    def slots(self):
        u = self.ui
        lan_load = self.mode == "lan_load"
        host = self.mode == "host"
        load = self.mode == "load"
        u.title("Kayıttan oda aç" if lan_load else "Kayıtlar" if load else "Kayıt yuvası seç")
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
                not (load or lan_load) or bool(info),
            ):
                if lan_load or (host and info):
                    self.begin("load", i, as_room=True)
                elif load:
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
                self.begin("load", i, as_room=True)
        pages = max(2, (max(self.saves, default=0) + 2) // 3)
        if host and all(i in self.saves for i in range(1, pages * 3 + 1)):
            pages += 1
        if u.button(f"Sayfa {page + 1}/{pages}", 425, 500, 265):
            self.save_page = (page + 1) % pages
        if u.button("Geri", 78, 500, 270) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("network" if lan_load or host else "home")
        if load:
            u.text("Yerel ağ kayıtlarını açınca oda yeniden kurulur.", 80, 455, 21, GRAY)
        elif host or lan_load:
            u.text("Dolu yuvadan devam et. Tek oyunculu dünyalar ayrı bir yuvaya kopyalanır.", 80, 455, 20, GRAY)

    def can_test(self):
        return (self.w["limit"] == 1 and not self.host and not self.client
                and not self.w["people"][self.pid].get("dead")
                and not self.w["people"][self.pid].get("fall"))

    def test_menu(self):
        if not self.can_test() or r.is_key_pressed(r.KEY_K) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("game")
            return
        u = self.ui
        u.title("Test menüsü")
        groups = (("Hazır araçlar", ("bike", *CARS, "rocket_car", "mahmut_car")),
                  ("Boya ve savunma", (*customs.SPRAYS, "seat_0", "rifle")),
                  ("Çıkartma ve servis", (*customs.DECALS, "motor", "diesel", "oil", "empty_can", "tornado")))
        u.navigation(1 + sum(len(choices) for _, choices in groups))
        for column, (title, choices) in enumerate(groups):
            x = 78 + column * 383
            u.text(title, x, 191, 23, AMBER, 1)
            for row, choice in enumerate(choices):
                y = 214 + row * 44
                if choice == "bike":
                    name = "Motosiklet • " + MODELS[choice][0]
                elif choice == "empty_can":
                    name = "Boş bidon"
                elif choice == "seat_0":
                    name = "Koltuk • Kabin / çatı"
                elif choice == "tornado":
                    name = "Hortum başlat"
                elif choice == "rocket_car":
                    name = "Roketli Poyraz V12"
                elif choice == "mahmut_car":
                    name = "Mahmut • Poyraz V12"
                elif choice in ("motor", "diesel"):
                    name = "Dizel V8 motor" if choice == "motor" else "Motorin bidonu"
                else:
                    name = MODELS[choice][0] if choice in MODELS else NAMES[choice]
                if u.button(name, x, y, 355, 42):
                    self.message(test_supply(self.w, self.w["people"][self.pid], choice))
                    self.go("game")
                    return
                if choice in customs.SPRAYS:
                    u.circle(x + 303, y + 24, 11, customs.SPRAYS[choice])
        u.text("Poyraz’ın motoru arkada. Roketli modelde iki roketi araç şalteriyle ateşle.", 461, 610, 20)
        if u.button("Kapat", 78, 657, 280, 46, "K"):
            self.go("game")

    def shop_menu(self):
        p = self.w["people"][self.pid]
        if not devices.counter(self.w, p) or r.is_key_pressed(r.KEY_ESCAPE):
            self.go("game")
            return
        u = self.ui
        u.title("Yol marketi")
        u.text(f"{p.get('cash', devices.START)} TL", 1160, 117, 38, AMBER, 1, 1)
        u.navigation(len(devices.PRICES) + 1 + bool(p["hold"]))
        u.text("Ekipman", 80, 177, 23, AMBER, 1)
        u.text("Çıkartmalar", 662, 177, 23, AMBER, 1)
        if not self.w.get("sticker_claimed"):
            u.text("Dünya başına tek ücretsiz seçim", 1190, 179, 19, AMBER, 1, 1, maxw=342)
        first = len(devices.PRICES) - len(customs.STICKERS)
        for i, slot in enumerate(devices.PRICES):
            cost = devices.price(self.w, slot)
            sticker = i >= first
            x, y = (662, 210 + 48 * (i - first)) if sticker else (80, 210 + 48 * i)
            thumb = self.scene.photos.get(slot)
            if u.button(NAMES[slot], x, y, 530, 45, f"{cost} TL" if cost else "Ücretsiz", thumbnail=thumb,
                        active=not p["hold"] and p.get("cash", devices.START) >= cost):
                self.purchase = ["trade" if cost else "gift", i]
                self.go("game")
                return
        o = self.w["items"].get(p["hold"])
        if o and o.get("gift"):
            u.button("Ücretsiz çıkartma", 80, 568, 530, 50, "Satılamaz", active=False)
        elif o:
            label = NAMES[o["slot"].split("_")[0]] + " sat"
            if u.button(label, 80, 568, 530, 50, f"+{devices.resale(o)} TL"):
                self.purchase = ["trade", -1]
                self.go("game")
                return
        else:
            u.text("Fotoğrafı kaputta veya kapıda önizle.", 80, 567, 21, GRAY)
            u.text("Cihazı Z ile sabitle, X ile şaltere bağla.", 80, 599, 21, GRAY)
        if u.button("Kapat", 80, 645, 279, 47, "Esc"):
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
        if self.can_test():
            opts.append(("Test menüsü   •   K", "tester"))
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
                address = "Ortak klasör   •   " + self.host.title if self.host.room else "IP   " + ips
                u.text(address, 569, 269, 25, maxw=625)
                u.text("M   Işınlama menüsü", 569, 598, 23, AMBER)
            elif self.client.online:
                u.text("İnternet   •   " + self.client.title, 569, 269, 25, maxw=625)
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
                self.begin("load", self.slot, True, as_room=self.as_room)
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
                if self.host and self.host.room and self.host.room.error:
                    self.save()
                    self.end()
                    self.message("Klasör bağlantısı kesildi • Dünya kaydedildi")
                    return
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
            elif self.mode == "tester":
                if not was_playing:
                    self.test_menu()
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
            elif self.mode in ("new", "host", "load", "lan_load"):
                self.slots()
            elif self.mode != "game":
                self.confirm()
        except ERRORS as exc:
            if self.mode == "loading":
                self.end()
                if self.kind == "load":
                    self.go(self.saved_from)
                if self.kind in ("join", "create"):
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
        game.sounds = {k: r.load_sound(f"assets/{k}.wav") for k in ("exhaust", "flow", "shot", "gust")}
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
            for sound in game.sounds.values():
                r.unload_sound(sound)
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
