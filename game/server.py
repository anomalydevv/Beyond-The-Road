"""Run with python -m game.server from the server's working directory."""
import asyncio
import base64
import hmac
import json
import logging
import secrets
import ssl
import time
import zlib

from . import network, online, sim, storage

MAX_ROOMS = 8
MAX_CONNECTIONS = 80
rooms = {}
connections = set()


def send(writer, message):
    writer.write(json.dumps(message, separators=(",", ":"), allow_nan=False).encode() + b"\n")


class Room:
    def __init__(self, capacity, code):
        self.world = sim.new_world(secrets.randbelow(999999) + 1, capacity)
        self.code = code.encode()
        self.writers = {}
        self.inputs = {}
        self.last = {}

    def add(self, nick, writer):
        people = self.world["people"]
        if len(people) >= self.world["limit"]:
            raise ValueError("Oda dolu")
        if any(p["name"].casefold() == nick.casefold() for p in people.values()):
            raise ValueError("Bu ad kullanılıyor")
        if len(self.world["guests"]) >= 64 and nick not in self.world["guests"]:
            raise ValueError("Odanın oyuncu sınırına ulaşıldı")
        pid = next(str(i) for i in range(1, 9) if str(i) not in people)
        storage.restore(self.world, pid, sim.player(nick, int(pid)-1))
        self.writers[pid] = writer
        return pid

    def remove(self, pid):
        self.writers.pop(pid)
        self.inputs.pop(pid, None)
        self.last.pop(pid, None)
        sim.remove_player(self.world, pid)

    async def run(self, title):
        due = time.monotonic()
        try:
            while self.writers:
                now = time.monotonic()
                for pid in list(self.inputs):
                    if now - self.last[pid] > .6:
                        del self.inputs[pid]
                sim.tick(self.world, self.inputs)
                if self.world["tick"] % 3 == 1:
                    for pid, writer in self.writers.items():
                        if writer.is_closing() or writer.transport.get_write_buffer_size():
                            continue
                        state = network.snapshot(self.world, self.world["people"][pid])
                        raw = json.dumps(state, separators=(",", ":"), allow_nan=False).encode()
                        send(writer, {"packed": base64.b64encode(zlib.compress(raw, 1)).decode()})
                due = max(due + sim.STEP, now - .1)
                await asyncio.sleep(max(0, due - time.monotonic()))
        except Exception:
            logging.exception("Room stopped")
        finally:
            if rooms.get(title) is self:
                del rooms[title]
            for writer in self.writers.values():
                writer.close()


def enter(request, writer):
    if request.get("protocol") != network.PROTOCOL:
        raise ValueError("Oyun sürümleri farklı")
    title = network.player_name(request.get("room")).casefold()
    nick = network.player_name(request.get("name"))
    capacity, code = request.get("create"), request.get("code")
    if type(capacity) is not int or capacity not in (0, *range(2, 9)):
        raise ValueError("Kapasite 2–8 kişi olmalı")
    if not isinstance(code, str) or len(code) > 18 or not code.isprintable():
        raise ValueError("Oda şifresi geçersiz")
    room = rooms.get(title)
    if capacity:
        if room:
            raise ValueError("Bu oda adı kullanımda")
        if len(rooms) >= MAX_ROOMS:
            raise ValueError("Sunucu dolu")
        room = Room(capacity, code)
    elif not room:
        raise ValueError("Oda bulunamadı")
    elif not hmac.compare_digest(room.code, code.encode()):
        raise ValueError("Oda şifresi yanlış")
    pid = room.add(nick, writer)
    if capacity:
        rooms[title] = room
        room.task = asyncio.create_task(room.run(title))
    return room, pid


async def receive(reader, timeout):
    data = await asyncio.wait_for(reader.readline(), timeout)
    if not data:
        raise ConnectionError
    message = json.loads(data)
    if not isinstance(message, dict):
        raise TypeError
    return message


async def session(reader, writer):
    room = None
    if len(connections) >= MAX_CONNECTIONS:
        writer.close()
        return
    connections.add(writer)
    try:
        try:
            room, pid = enter(await receive(reader, 5), writer)
        except ValueError as exc:
            send(writer, {"error": str(exc)[:60]})
            await writer.drain()
            return
        send(writer, {"id": pid})
        window, count = time.monotonic(), 0
        while True:
            packet = await receive(reader, 12)
            now = time.monotonic()
            if now - window >= 1:
                window, count = now, 0
            count += 1
            if count > 100:
                raise ValueError
            room.inputs[pid] = network.control(room.world, pid, packet["input"])
            room.last[pid] = now
    except (OSError, ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError):
        pass
    finally:
        connections.discard(writer)
        writer.close()
        if room:
            room.remove(pid)


async def main():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain("server.crt", "server.key")
    server = await asyncio.start_server(session, "0.0.0.0", online.PORT, ssl=context,
                                        ssl_handshake_timeout=5, limit=8192)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
