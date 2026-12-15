"""Ayni surecte iki yonlu kuyruk tasiyici (thread yok).

`Loopback()` iki uc uretir: `loopback.server` ve `loopback.client`.
`endpoint.send(mesaj)` karsi ucun gelen kutusuna yazar; `poll()` / `drain()`
kendi gelen kutusunu bosaltir. Gecikme yoktur; gonderim sirasina gore teslim
edilir. Kapatma her iki ucu da sessizlestirir.
"""

from __future__ import annotations

from collections import deque
from typing import Deque, List, Optional


class Endpoint:
    """Loopback'in tek ucu: kendi gelen kutusu + karsi uc referansi."""

    def __init__(self, name: str = "endpoint") -> None:
        self._name = str(name)
        self._inbox: Deque[object] = deque()
        self._peer: Optional["Endpoint"] = None
        self._closed = False

    @property
    def name(self) -> str:
        return self._name

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def pending(self) -> int:
        return len(self._inbox)

    def send(self, message) -> None:
        if self._closed or self._peer is None or self._peer._closed:
            raise RuntimeError("loopback kapali: {0}".format(self._name))
        self._peer._inbox.append(message)

    def poll(self):
        if self._closed or not self._inbox:
            return None
        return self._inbox.popleft()

    def drain(self) -> List[object]:
        if self._closed:
            return []
        messages = list(self._inbox)
        self._inbox.clear()
        return messages

    def close(self) -> None:
        self._closed = True
        self._inbox.clear()


class Loopback:
    """Iki uclu, is parcaciksiz, gecikmesiz tasiyici."""

    def __init__(self) -> None:
        self.server = Endpoint("server")
        self.client = Endpoint("client")
        self.server._peer = self.client
        self.client._peer = self.server

    def close(self) -> None:
        self.server.close()
        self.client.close()
