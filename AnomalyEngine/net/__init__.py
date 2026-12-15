"""Faz 1 ag iskeleti: mesajlar, loopback tasiyici, sunucu ve istemci.

Ayni surecte calisan server/client modeli: fizik sunucuda adimlanir,
istemci snapshot'i okuyup render durumunu gunceller. Tum paket saf Python'dur;
raylib kullanmaz.
"""

from .client import GameClient
from .loopback import Endpoint, Loopback
from .messages import (
    BodyState,
    InputCommand,
    Snapshot,
    deserialize,
    serialize,
)
from .server import GameServer

__all__ = [
    "InputCommand",
    "BodyState",
    "Snapshot",
    "serialize",
    "deserialize",
    "Endpoint",
    "Loopback",
    "GameServer",
    "GameClient",
]
