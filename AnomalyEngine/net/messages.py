"""Faz 1 ag mesajlari: girdi komutu, govde durumu ve snapshot.

Saf Python; raylib kullanmaz. Her tip `dict`'e cevrilebilir ve geri
okunabilir (test ve ileride gercek tasima icin). Vektor degerleri tuple
tutulur; serializasyonda JSON uyumlu listeye donusur.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Mapping, Sequence, Tuple

Vec3 = Tuple[float, float, float]
Quat = Tuple[float, float, float, float]


def _vec3(value: Sequence[float]) -> Vec3:
    return (float(value[0]), float(value[1]), float(value[2]))


def _quat(value: Sequence[float]) -> Quat:
    return (
        float(value[0]),
        float(value[1]),
        float(value[2]),
        float(value[3]),
    )


@dataclass(frozen=True)
class InputCommand:
    """Istemciden sunucuya giden oyuncu girdisi (tek kare)."""

    frame: int = 0
    move_x: float = 0.0
    move_z: float = 0.0
    run: bool = False
    jump: bool = False
    dt: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "input",
            "frame": int(self.frame),
            "move_x": float(self.move_x),
            "move_z": float(self.move_z),
            "run": bool(self.run),
            "jump": bool(self.jump),
            "dt": float(self.dt),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "InputCommand":
        return cls(
            frame=int(data.get("frame", 0)),
            move_x=float(data.get("move_x", 0.0)),
            move_z=float(data.get("move_z", 0.0)),
            run=bool(data.get("run", False)),
            jump=bool(data.get("jump", False)),
            dt=float(data.get("dt", 0.0)),
        )


@dataclass(frozen=True)
class BodyState:
    """Sunucudaki tek bir dinamik govdenin anlik durumu."""

    name: str
    position: Vec3 = (0.0, 0.0, 0.0)
    velocity: Vec3 = (0.0, 0.0, 0.0)
    orientation: Quat = (0.0, 0.0, 0.0, 1.0)
    active: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": str(self.name),
            "position": list(self.position),
            "velocity": list(self.velocity),
            "orientation": list(self.orientation),
            "active": bool(self.active),
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "BodyState":
        return cls(
            name=str(data.get("name", "")),
            position=_vec3(data.get("position", (0.0, 0.0, 0.0))),
            velocity=_vec3(data.get("velocity", (0.0, 0.0, 0.0))),
            orientation=_quat(data.get("orientation", (0.0, 0.0, 0.0, 1.0))),
            active=bool(data.get("active", True)),
        )


@dataclass(frozen=True)
class Snapshot:
    """Sunucudan istemciye giden kare durumu.

    `attached`: govde adi -> parca takili mi. Attach mantigi istemcide
    kalir; istemci bu haritayi yalnizca okur/raporlar.
    """

    frame: int = 0
    bodies: List[BodyState] = field(default_factory=list)
    attached: Dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": "snapshot",
            "frame": int(self.frame),
            "bodies": [body.to_dict() for body in self.bodies],
            "attached": {str(name): bool(value) for name, value in self.attached.items()},
        }

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> "Snapshot":
        bodies = [
            BodyState.from_dict(entry) for entry in data.get("bodies", [])
        ]
        attached = {
            str(name): bool(value)
            for name, value in data.get("attached", {}).items()
        }
        return cls(
            frame=int(data.get("frame", 0)),
            bodies=bodies,
            attached=attached,
        )


def serialize(message) -> Dict[str, Any]:
    """Mesaji `dict`'e cevirir (yalnizca InputCommand / Snapshot)."""
    if isinstance(message, InputCommand):
        return message.to_dict()
    if isinstance(message, Snapshot):
        return message.to_dict()
    raise TypeError("desteklenmeyen mesaj: {0}".format(type(message).__name__))


def deserialize(data: Mapping[str, Any]):
    """`dict`'i mesaj tipine geri cevirir (`type` alanina gore)."""
    kind = data.get("type")
    if kind == "input":
        return InputCommand.from_dict(data)
    if kind == "snapshot":
        return Snapshot.from_dict(data)
    raise ValueError("bilinmeyen mesaj tipi: {0!r}".format(kind))
