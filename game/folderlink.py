"""Opt-in LAN transport for a trusted, already writable shared folder.

Each client owns a random subdirectory. Only the background worker touches the
share during play. One file per direction provides ordered, bounded delivery.
"""
from pathlib import Path
from queue import Empty, Queue
import re
import secrets
from threading import Event, Thread
import time


def room_path(folder, title):
    base = Path(folder)
    if not folder or not base.is_absolute() or not base.is_dir():
        raise ValueError("Yazma iznin olan ortak klasörün tam yolunu gir")
    return base / ("Dustbound-" + title.casefold().encode().hex() + ".room")


class Channel:
    def __init__(self, path, server):
        self.path = path
        self.server = server
        self.rx = Queue(2)
        self.tx = Queue(1)
        self.done = Event()
        self.drain_until = 0
        self.error = None

    def send(self, data):
        if self.error:
            raise self.error
        if self.tx.full():
            raise BlockingIOError
        self.tx.put_nowait(bytes(data))
        return len(data)

    def recv(self, size):
        try:
            block = self.rx.get_nowait()
        except Empty:
            if self.error:
                raise self.error
            raise BlockingIOError from None
        if len(block) > size:
            raise ValueError("Ortak klasör paketi çok büyük")
        return block

    def close(self):
        if self.server and not self.error:
            # Let a rejected login read the reason before removing its mailbox.
            self.drain_until = time.monotonic() + 0.75
        self.done.set()

    def exchange(self):
        path = self.path
        if path.is_symlink() or path.is_junction() or not path.is_dir() or (path / "left").exists():
            raise ConnectionError("Ortak klasörde oturum kapandı")
        source, dest = ("input", "world") if self.server else ("world", "input")
        incoming, outgoing = path / source, path / dest
        if not self.rx.full() and incoming.is_file():
            if incoming.is_symlink():
                raise ConnectionError("Geçersiz oda dosyası")
            limit = 8192 if self.server else 1500000
            with incoming.open("rb") as f:
                block = f.read(limit + 1)
            if not block or len(block) > limit:
                raise ConnectionError("Geçersiz oda paketi")
            incoming.unlink()
            self.rx.put_nowait(block)
        if not self.tx.empty() and not outgoing.exists():
            tmp = path / (dest + ".part")
            with tmp.open("xb") as f:
                f.write(self.tx.get_nowait())
            tmp.rename(outgoing)

    def finish(self):
        if self.path.is_symlink() or self.path.is_junction() or not self.path.is_dir():
            return
        if self.server:
            for key in ("input", "world", "left", "input.part", "world.part"):
                (self.path / key).unlink(missing_ok=True)
            self.path.rmdir()
        else:
            (self.path / "left").touch(exist_ok=False)


class Room:
    def __init__(self, folder, title, server):
        self.path = room_path(folder, title)
        self.server = server
        self.waiting = Queue(15)
        self.channels = {}
        self.stop = Event()
        self.error = None
        if server:
            try:
                self.path.mkdir()
            except FileExistsError:
                raise ValueError("Bu oda adı kullanımda • Başka bir ad seç") from None
        else:
            if not self.path.is_dir() or self.path.is_symlink() or self.path.is_junction():
                raise ValueError("Oda bulunamadı • Klasör ve oda adını kontrol et")
            key = secrets.token_hex(12)
            (self.path / key).mkdir()
            self.channel = self.channels[key] = Channel(self.path / key, False)
        self.worker = Thread(target=self.run, daemon=True, name="Dustbound LAN")
        self.worker.start()

    def accept(self):
        if self.error:
            raise self.error
        try:
            return self.waiting.get_nowait()
        except Empty:
            raise BlockingIOError from None

    def scan(self):
        for path in self.path.iterdir():
            if self.waiting.full() or len(self.channels) >= 15:
                break
            if (path.name not in self.channels and re.fullmatch("[0-9a-f]{24}", path.name)
                    and path.is_dir() and not path.is_symlink() and not path.is_junction()):
                channel = self.channels[path.name] = Channel(path, True)
                self.waiting.put_nowait(channel)

    def run(self):
        scan_at = 0
        try:
            while not self.stop.wait(0.016):
                if self.server and time.monotonic() >= scan_at:
                    self.scan()
                    scan_at = time.monotonic() + 0.25
                for key, channel in list(self.channels.items()):
                    if not channel.done.is_set() or time.monotonic() < channel.drain_until:
                        try:
                            channel.exchange()
                            if not channel.done.is_set() or (channel.path / "world").exists():
                                continue
                        except OSError as exc:
                            channel.error = exc
                    self.finish(key)
        except OSError as exc:
            self.error = exc
        finally:
            for key in list(self.channels):
                self.finish(key)
            if self.server:
                try:
                    self.path.rmdir()
                except OSError as exc:
                    print("Oda klasörü kapatılamadı", exc)

    def finish(self, key):
        channel = self.channels.pop(key)
        try:
            channel.finish()
        except FileNotFoundError:
            pass  # The host has already closed this channel.
        except OSError as exc:
            print("Oda dosyası kapatılamadı", exc)

    def close(self):
        self.stop.set()
        self.worker.join(timeout=0.75)
