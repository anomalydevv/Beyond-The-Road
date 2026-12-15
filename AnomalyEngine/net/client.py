"""Oyun istemcisi (faz 1): girdi komutu gonderir, snapshot uygular.

`apply` yalnizca durum aktarir: teleport + velocity + orientation. Attach
mantigi istemcide kalir; `attached` haritasi yalnizca okunur/raporlanir.
Tutulan (`grabber.held`), statik ve attached govdeler teleport EDILMEZ.

raylib kullanmaz; saf Python.
"""

from __future__ import annotations

from typing import Dict, Optional

from AnomalyEngine.logging_manager import LogManager

from .messages import InputCommand, Snapshot

_LOG = LogManager.get()


class GameClient:
    """Snapshot okuyan ve girdi ureten istemci ucu."""

    def __init__(self, transport) -> None:
        self._transport = transport
        self._frame = 0
        self._last_snapshot: Optional[Snapshot] = None
        self._attached: Dict[str, bool] = {}
        #: Sahne tarafindan guncellenen tutulan govde (varsayilan atlama).
        self.held = None

    @property
    def frame(self) -> int:
        return self._frame

    @property
    def last_snapshot(self) -> Optional[Snapshot]:
        return self._last_snapshot

    @property
    def attached(self) -> Dict[str, bool]:
        return dict(self._attached)

    def close(self) -> None:
        """Tasiyici ve son durum referanslarini birakir."""
        self._transport = None
        self._last_snapshot = None
        self._attached = {}
        self.held = None

    def send_input(
        self,
        move_x: float,
        move_z: float,
        run: bool = False,
        jump: bool = False,
        dt: float = 0.0,
        frame: Optional[int] = None,
    ) -> InputCommand:
        """Oyuncu girdisini komut olarak sunucuya yollar."""
        index = self._frame if frame is None else int(frame)
        command = InputCommand(
            frame=index,
            move_x=float(move_x),
            move_z=float(move_z),
            run=bool(run),
            jump=bool(jump),
            dt=float(dt),
        )
        self._frame += 1
        if self._transport is not None:
            self._transport.send(command)
        return command

    def receive(self) -> Optional[Snapshot]:
        """Bekleyen snapshot'lari bosaltir; en sonuncuyu dondurur."""
        if self._transport is None:
            return self._last_snapshot
        while True:
            message = self._transport.poll()
            if message is None:
                break
            if isinstance(message, Snapshot):
                self._last_snapshot = message
                self._attached = dict(message.attached)
        return self._last_snapshot

    def apply(self, snapshot: Snapshot, props, held=None) -> int:
        """Snapshot'i props govdelerine uygular; uygulanan govde sayisini doner.

        `held` verilmezse `self.held` kullanilir. Attached govdeler yalnizca
        raporlanir; transformlari attach mantigina aittir ve degistirilmez.
        """
        blocked = held if held is not None else self.held
        self._attached = dict(snapshot.attached)
        bodies = {}
        for body in props.bodies():
            name = str(body.name)
            if name and name not in bodies:
                bodies[name] = body
        applied = 0
        for state in snapshot.bodies:
            if snapshot.attached.get(state.name):
                continue
            body = bodies.get(state.name)
            if body is None or body.is_static:
                continue
            if blocked is not None and body is blocked:
                continue
            body.teleport(tuple(state.position))
            body.velocity = tuple(state.velocity)
            body.set_orientation(tuple(state.orientation))
            applied += 1
        _LOG.debug(
            "net: client snapshot=%d uygulanan=%d atlanan=%d",
            snapshot.frame,
            applied,
            len(snapshot.bodies) - applied,
        )
        return applied
