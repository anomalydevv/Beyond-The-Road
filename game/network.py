"""LAN protocol. Only the host mutates the shared simulation."""

import base64
import hmac
import ipaddress
import json
import math
import secrets
import select
import socket
import ssl
import time
import zlib

from . import online as internet

from .folderlink import Room
from .sim import action, dist, player, remove_player, teleport
from .storage import restore

PORT = 41738
PROTOCOL = 11
HELLO = f"DUSTBOUND/LAN/{PROTOCOL}".encode()
KEYS = {"gas", "brake", "left", "right", "hand", "run", "duck", "auto", "polish", "boost", "fire", "flow"}
ACTIONS = {
    "dose",
    "weld",
    "snap",
    "power",
    "wrench",
    "trade",
    "gift",
    "shoot",
    "respawn",
    "ramp",
    "secure",
    "use",
    "take",
    "enter",
    "drag",
    "up",
    "down",
    "reset",
    "remove",
    "ignition",
    "lights",
    "dome",
    "park",
    "jump",
    "drop",
    "reach",
    "lift",
    "rotate",
    "tilt",
    "roll",
    "release",
    "fill",
}


def proof(code, nonce):
    return hmac.digest(code.encode(), nonce.encode(), "sha256").hex()


def lan(ip):
    a = ipaddress.IPv4Address(ip)
    return a.is_private and not a.is_unspecified and not a.is_multicast


def name(s):
    if not isinstance(s, str) or not s.strip() or not s.isprintable():
        raise ValueError("Ad geçersiz")
    return s.strip()[:18]


def player_name(value):
    if (not isinstance(value, str) or not value.isprintable() or not value.strip()
            or len(value.strip()) > 18):
        raise ValueError("1–18 karakterlik bir oyuncu adı yaz")
    return value.strip()


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 100000:
        raise ValueError("Geçersiz değer")
    return x


def control(w, i, cmd):
    p = w["people"][i]
    yaw, pitch, keys, events = cmd
    if (
        not isinstance(events, list)
        or len(events) > 16
        or not isinstance(keys, list)
        or len(keys) > len(KEYS)
    ):
        raise ValueError("Geçersiz giriş")
    p["a"] = number(yaw)
    p["look"] = max(-1.5, min(1.5, number(pitch)))
    for k, v in events:
        if k in ACTIONS:
            action(w, p, k, number(v) if k in ("trade", "gift") else max(-1, min(1, number(v))))
    return KEYS.intersection(keys)


def addresses():
    try:
        ips = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        return []
    return list(dict.fromkeys(ip for ip in ips if lan(ip) and not ip.startswith("127.")))


def address():
    return next(iter(addresses()), "127.0.0.1")


class Peer:
    def __init__(self, s, shared=False):
        self.s = s
        self.shared = shared
        if not shared:
            self.s.setblocking(False)
            self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.pending = bytearray()
        self.buf = bytearray()
        self.last = time.monotonic()
        self.nonce = secrets.token_hex(16)
        self.pid = ""

    def send(self, obj):
        self.pending.extend(json.dumps(obj, separators=(",", ":"), allow_nan=False).encode() + b"\n")
        if len(self.pending) > 1500000:
            raise ConnectionError("Bağlantı çok yavaş")

    def flush(self):
        if self.pending:
            try:
                n = self.s.send(self.pending)
                del self.pending[:n]
            except (BlockingIOError, ssl.SSLWantReadError, ssl.SSLWantWriteError):
                pass

    def read(self, limit):
        self.flush()
        try:
            data = self.s.recv(limit if self.shared else min(limit, 131072))
            if not data:
                raise ConnectionError("Bağlantı kapandı")
            self.buf.extend(data)
            self.last = time.monotonic()
        except (BlockingIOError, ssl.SSLWantReadError, ssl.SSLWantWriteError):
            if time.monotonic() - self.last > 12:
                raise TimeoutError("Bağlantı zaman aşımı")
        if len(self.buf) > limit:
            raise ValueError("Paket çok büyük")
        for _ in range(12):
            i = self.buf.find(b"\n")
            if i < 0:
                break
            obj = json.loads(self.buf[:i])
            del self.buf[: i + 1]
            if not isinstance(obj, dict):
                raise TypeError("Paket geçersiz")
            yield obj

    def close(self):
        self.s.close()


def snapshot(w, p):
    local = {k: w[k] for k in ("clock", "tick", "seed", "doors", "limit", "people", "trailers")}
    local["people"] = w["people"].copy()
    for key, player in w["people"].items():
        if fall := player.get("fall"):
            pose = {k: fall[k] for k in ("x", "y", "z", "a", "side", "stand") if k in fall}
            pose["nodes"] = [[round(v, 3) for v in node] for node in fall["nodes"]]
            local["people"][key] = dict(player, fall=pose)
    local["route"] = w.get("route", 1)
    local["camps"] = {i: c for i, c in w.get("camps", {}).items() if dist(c, p) < 300}
    if t := w.get("tornado"):
        local["tornado"] = {k: t[k] for k in ("x", "z", "vx", "vz", "born", "side", "strength")}
    local["zombies"] = {i: o for i, o in w.get("zombies", {}).items() if dist(o, p) < 115}
    local["cash_drops"] = {i: o for i, o in w.get("cash_drops", {}).items() if dist(o, p) < 65}
    local["sticker_claimed"] = w.get("sticker_claimed", False)
    local["bodies"] = {
        i: {
            **{k: b[k] for k in ("x", "y", "z", "a", "born")},
            "nodes": [[round(v, 3) for v in node] for node in b["nodes"]] if "prev" in b else b["nodes"],
        }
        for i, b in w.get("bodies", {}).items()
        if dist(b, p) < 65
    }
    occupied_cars = {q["car"] for q in w["people"].values()}
    local["cars"] = {i: c for i, c in w["cars"].items() if dist(c, p) < 340 or i in occupied_cars}
    local["items"] = {i: o for i, o in w["items"].items() if i == p["hold"] or dist(o, p) < 125}
    return local


class Host:
    def __init__(self, w, title, code, port=PORT, *, folder=None, announce=True):
        self.w = w
        w["people"]["0"]["name"] = player_name(w["people"]["0"]["name"])
        self.title = name(title)
        self.addresses = addresses() if folder is None else []
        self.code = code
        self.peers = []
        self.keys = {}
        self.server = self.udp = self.room = None
        self.due = 0
        if folder is not None:
            self.room = Room(folder, self.title, True)
            return
        self.server = socket.socket()
        try:
            self.server.bind(("", port))
            self.server.setblocking(False)
            self.server.listen(12)
            if announce:
                self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                self.udp.bind(("", port))
                self.udp.setblocking(False)
        except OSError:
            self.close()
            raise

    def login(self, q, m):
        if m.get("protocol") != PROTOCOL:
            return "Oyun sürümleri farklı"
        if not hmac.compare_digest(proof(self.code, q.nonce), str(m.get("proof", ""))):
            return "Oda şifresi yanlış"
        w = self.w
        if len(w["people"]) >= w["limit"]:
            return "Oturum dolu"
        try:
            nick = player_name(m.get("name"))
        except ValueError as exc:
            return str(exc)
        if any(o["name"].casefold() == nick.casefold() for o in w["people"].values()):
            return "Bu ad kullanılıyor"
        q.pid = next(str(j) for j in range(1, 9) if str(j) not in w["people"])
        restore(w, q.pid, player(nick, int(q.pid)))
        q.send({"id": q.pid})
        return ""

    def advertise(self):
        try:
            data, addr = self.udp.recvfrom(128)
            if data == HELLO and lan(addr[0]):
                self.udp.sendto(
                    json.dumps(
                        [self.title, len(self.w["people"]), self.w["limit"], bool(self.code)]
                    ).encode(),
                    addr,
                )
        except OSError:
            # Discovery can be unavailable even while direct TCP connections work.
            pass

    def poll(self):
        if self.room and self.room.error:
            raise ConnectionError("Ortak klasöre ulaşılamadı") from self.room.error
        if self.udp:
            self.advertise()
        try:
            if self.room:
                s = self.room.accept()
            else:
                s, addr = self.server.accept()
            if len(self.peers) >= 15 or (not self.room and not lan(addr[0])):
                s.close()
            else:
                q = Peer(s, shared=bool(self.room))
                self.peers.append(q)
                q.send({"nonce": q.nonce, "protocol": PROTOCOL})
        except (BlockingIOError, ConnectionAbortedError, ConnectionResetError):
            pass
        now = time.monotonic()
        for q in self.peers[:]:
            try:
                for m in q.read(8192):
                    if not q.pid:
                        reason = self.login(q, m)
                        if reason:
                            q.send({"error": reason})
                            q.flush()
                            raise ConnectionError(reason)
                    else:
                        self.keys[q.pid] = control(self.w, q.pid, m["input"])
                if q.pid and now - q.last > 0.6:
                    self.keys.pop(q.pid, None)
                if q.pid and now >= self.due and not q.pending:
                    q.send({"state": snapshot(self.w, self.w["people"][q.pid])})
                q.flush()
            except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
                if q.pid:
                    remove_player(self.w, q.pid)
                    self.keys.pop(q.pid, None)
                q.close()
                self.peers.remove(q)
        if now >= self.due:
            self.due = now + (0.083 if self.room else 0.048)

    def move_player(self, source, destination):
        # Local host UI only. Never expose this operation in ACTIONS.
        people = self.w["people"]
        if source not in people or destination not in people:
            raise ValueError("Oyuncu odadan ayrıldı")
        teleport(self.w, people[source], people[destination])
        self.keys.pop(source, None)
        self.due = 0

    def close(self):
        for q in self.peers:
            try:
                q.send({"error": "Sunucu sahibi oturumu kapattı"})
                q.flush()
            except OSError:
                pass
            q.close()
        for transport in (self.server, self.udp, self.room):
            if transport:
                transport.close()


class Client:
    def __init__(self, ip, nick, code, port=PORT, *, folder=None, title="", online=False, create=0):
        self.online = online
        self.secured = False
        if online:
            ip, port = internet.ADDRESS, internet.PORT
            self.title = name(title)
            self.create = create
        elif folder is None and not lan(ip):
            raise ValueError("Yerel IPv4 adresi gir")
        self.nick = player_name(nick)
        self.code = code
        self.room = Room(folder, name(title), False) if folder is not None else None
        if self.room:
            self.peer = Peer(self.room.channel, shared=True)
        else:
            self.peer = Peer(socket.socket())
            self.peer.s.connect_ex((ip, port))
        self.connected = bool(self.room)
        self.pid = ""
        self.state = None
        self.until = time.monotonic() + 6
        self.next = 0
        self.flow = False
        self.events = []
        self.tween = {}

    def poll(self, cmd=None):
        now = time.monotonic()
        q = self.peer
        if not self.state and now > self.until:
            raise TimeoutError("Sunucuya ulaşılamadı")
        if not self.connected:
            _, ok, err = select.select([], [q.s], [q.s], 0)
            if err:
                raise ConnectionError("Oda bulunamadı")
            if not ok:
                return
            self.connected = True
        if self.online and not self.secured:
            if not isinstance(q.s, ssl.SSLSocket):
                q.s = internet.secure(q.s)
            try:
                q.s.do_handshake()
            except (ssl.SSLWantReadError, ssl.SSLWantWriteError):
                return
            self.secured = True
            q.send({"protocol": PROTOCOL, "room": self.title, "create": self.create,
                    "name": self.nick, "code": self.code})
        for m in q.read(1500000):
            if self.online and "packed" in m:
                decoder = zlib.decompressobj()
                try:
                    raw = decoder.decompress(base64.b64decode(m["packed"], validate=True), 1500000)
                except zlib.error as exc:
                    raise ValueError("Oda verisi bozuk") from exc
                if not decoder.eof:
                    raise ValueError("Oda verisi eksik veya çok büyük")
                m = {"state": json.loads(raw)}
            if "error" in m:
                raise ConnectionError(str(m["error"])[:60])
            if "nonce" in m:
                if m.get("protocol") != PROTOCOL:
                    raise ConnectionError("Oyun sürümleri farklı")
                q.send({"name": self.nick, "proof": proof(self.code, m["nonce"]), "protocol": PROTOCOL})
            if "id" in m:
                self.pid = m["id"]
            if "state" in m:
                new = m["state"]
                self.tween = {}
                if self.state:
                    for group in ("cars", "people", "items", "trailers", "zombies"):
                        for i, o in new[group].items():
                            old = self.state[group].get(i)
                            if old and dist(old, o) < 5:
                                delta = [old[k] - o[k] for k in ("x", "y", "z")]
                                if self.online and group in ("cars", "trailers") and "a" in old and "a" in o:
                                    delta.append(math.remainder(old["a"] - o["a"], math.tau))
                                self.tween[group, i] = delta
                self.since = now
                self.state = new
        if cmd and self.pid:
            self.events.extend(cmd[3])
            flow = "flow" in cmd[2]
            if now >= self.next or (not self.online and (self.events or flow != self.flow)):
                q.send({"input": [*cmd[:3], self.events[:16]]})
                self.flow = flow
                del self.events[:16]
                self.next = now + (1 / 60 if self.online else 0.06 if self.room else 0.03)
        q.flush()

    def view(self):
        t = max(0, 1 - (time.monotonic() - self.since) * 20)
        if not t:
            return self.state
        v = self.state.copy()
        for g in ("cars", "people", "items", "trailers", "zombies"):
            v[g] = v[g].copy()
        for (g, i), delta in self.tween.items():
            obj = v[g][i].copy()
            for k, d in zip(("x", "y", "z", "a"), delta):
                obj[k] += t * d
            v[g][i] = obj
        return v

    def close(self):
        self.peer.close()
        if self.room:
            self.room.close()


def discover():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.setblocking(False)
    try:
        s.sendto(HELLO, ("255.255.255.255", PORT))
    except OSError:
        s.close()
        raise
    return s
