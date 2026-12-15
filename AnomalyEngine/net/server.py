"""Oyun sunucusu (faz 1): komutlari isler, fiziği adimlar, snapshot uretir.

Fizik tek sahipli: `step()` birikmis komutlari sirayla isler ve her komut icin
`props.step(dt)` cagirir; ayni komut dizisi ayni sonucu verir (deterministik).
`run()` loopback ucundan komutlari cekip snapshot'i geri yazar.

`PropField` attached bilgisini public API'de sunmadigi icin `_items`
savunmali okunur (varsa `items()` cagrilabilir API'si tercih edilir).
raylib kullanmaz.
"""

from __future__ import annotations

from collections import deque
from typing import Deque, Iterable

from AnomalyEngine.logging_manager import LogManager

from .messages import BodyState, InputCommand, Snapshot

_LOG = LogManager.get()


def _iter_items(props) -> Iterable:
    """Props icindeki item'lari en uygun erisimle dolasir."""
    items = getattr(props, "items", None)
    if callable(items):
        return items()
    return getattr(props, "_items", ())


class GameServer:
    """Fizik dunyasinin sahibi: girdi kuyrugu + tick + snapshot."""

    def __init__(self, props, tick_rate: int = 60) -> None:
        self._props = props
        self._tick_rate = max(1, int(tick_rate))
        self._commands: Deque[InputCommand] = deque()
        self._transport = None
        self._tick = 0
        self._snapshots = 0

    @property
    def tick_rate(self) -> int:
        return self._tick_rate

    @property
    def tick(self) -> int:
        return self._tick

    @property
    def snapshots(self) -> int:
        return self._snapshots

    def attach_transport(self, endpoint) -> None:
        self._transport = endpoint

    def close(self) -> None:
        """Kuyruk ve tasiyici referanslarini birakir."""
        self._commands.clear()
        self._transport = None

    def submit(self, command: InputCommand) -> None:
        self._commands.append(command)

    def step(self) -> int:
        """Bekleyen komutlari sirayla isler; islenen komut sayisini doner."""
        processed = 0
        while self._commands:
            command = self._commands.popleft()
            self._props.step(float(command.dt))
            self._tick += 1
            processed += 1
        return processed

    def snapshot(self) -> Snapshot:
        """Tum dinamik govdelerin durumu + attached haritasi."""
        bodies = []
        attached = {}
        for item in _iter_items(self._props):
            body = item.body
            name = str(body.name)
            attached[name] = bool(getattr(item, "attached", False))
            if body.is_static:
                continue
            bodies.append(
                BodyState(
                    name=name,
                    position=tuple(body.position),
                    velocity=tuple(body.velocity),
                    orientation=tuple(body.orientation),
                    active=bool(body.active),
                )
            )
        self._snapshots += 1
        _LOG.debug(
            "net: server tick=%d snapshot=%d govde=%d",
            self._tick,
            self._snapshots,
            len(bodies),
        )
        return Snapshot(frame=self._tick, bodies=bodies, attached=attached)

    def run(self) -> Snapshot:
        """Loopback'ten komut cek, adimla ve snapshot'i geri yaz."""
        if self._transport is not None:
            for message in self._transport.drain():
                if isinstance(message, InputCommand):
                    self.submit(message)
        self.step()
        snapshot = self.snapshot()
        if self._transport is not None:
            self._transport.send(snapshot)
        return snapshot
