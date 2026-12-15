"""Koltuk oturma sistemi (saf Python, raylib'siz).

`CarParts` icindeki takili `seat` ve `seat_passenger` item'larindan koltuk
listesi uretir. Koltuk noktasi item'in attach transformundan turetilir;
oturma noktasi minder seviyesine indirilir ve arac onune kaydirilir.
Ekran merkezinden bakilan koltuk mesafe + bakis acisi skoruyla secilir.
Inme noktasi koltugun kapi tarafinda, arac yanindan disaridadir; zemin
yuksekligini cagiran sahne verir.

Cizim yapmaz ve pyray/raylib import etmez.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import quat_from_euler, quat_rotate

_LOG = LogManager.get()

Vec3 = Tuple[float, float, float]

#: Parca kimligi -> (koltuk kimligi, varsayilan inme tarafi).
#: Taraf arac sagina gore +1, soluna -1'dir; sofor soldan iner.
_SEAT_SPECS = (
    ("seat", "driver", -1.0),
    ("seat_passenger", "passenger", 1.0),
)

#: Oturma noktasi attach noktasindan bu kadar asagi alinir.
#: Attach noktasi koltuk sirtinin ortasindadir; minder bu degerle yakalanir
#: ve karakterin kafasi arac tavaninin altinda kalir.
SIT_HEIGHT = 0.20
#: Oturma noktasi arac onune bu kadar kaydirilir (minder ortasi).
SIT_FORWARD = 0.10
#: Inme noktasi koltuk yanindan bu kadar disarida (m).
EXIT_DISTANCE = 1.2
#: Bakis hedefleme: en fazla mesafe (m) ve minimum bakis dot degeri (~60 deg).
AIM_MAX_DISTANCE = 2.4
AIM_MIN_DOT = 0.5


@dataclass
class Seat:
    """Tek bir oturma yeri: kimlik, oturma/inme noktasi ve arac kimligi."""

    seat_id: str
    position: Vec3
    exit: Vec3
    vehicle_id: str


def _normalize3(value: Sequence[float]) -> Optional[Vec3]:
    length = math.sqrt(value[0] * value[0] + value[1] * value[1] + value[2] * value[2])
    if length < 1e-6:
        return None
    return (value[0] / length, value[1] / length, value[2] / length)


def _horizontal(value: Sequence[float]) -> Optional[Vec3]:
    length = math.hypot(value[0], value[2])
    if length < 1e-6:
        return None
    return (value[0] / length, 0.0, value[2] / length)


class Seating:
    """Takili koltuklardan liste uretir ve oturma durumunu tutar.

    `refresh()` her karede cagrilabilir: attach durumu degisen koltuklari
    ekler/cikarir, ayni koltuk nesnelerini korur (sahne referansi bayatlamaz).
    """

    def __init__(self, car_parts) -> None:
        self._car_parts = car_parts
        self._seats: List[Seat] = []
        self._current: Optional[Seat] = None
        self._side: Dict[str, float] = {}
        self._right: Dict[str, Vec3] = {}
        self._yaw: Dict[str, float] = {}
        self.refresh()

    # -- sorgu ---------------------------------------------------------

    @property
    def seats(self) -> Tuple[Seat, ...]:
        return tuple(self._seats)

    @property
    def is_seated(self) -> bool:
        return self._current is not None

    @property
    def current_seat(self) -> Optional[Seat]:
        return self._current

    def seat(self, seat_id: str) -> Optional[Seat]:
        for candidate in self._seats:
            if candidate.seat_id == seat_id:
                return candidate
        return None

    def facing_yaw(self, seat: Seat) -> float:
        """Koltukta oturan karakterin bakmasi gereken yaw (derece)."""
        return self._yaw.get(seat.seat_id, 0.0)

    # -- koltuk listesi ------------------------------------------------

    def refresh(self) -> None:
        """Takili koltuklari yeniden tarar; koltuk nesneleri korunur."""
        previous = {seat.seat_id: seat for seat in self._seats}
        seats: List[Seat] = []
        sides: Dict[str, float] = {}
        rights: Dict[str, Vec3] = {}
        yaws: Dict[str, float] = {}

        for part_id, seat_id, side in _SEAT_SPECS:
            item = self._item(part_id)
            if item is None or not getattr(item, "attached", False):
                continue
            attach = getattr(item, "attach", None)
            if not attach:
                continue
            position = attach.get("position")
            if position is None:
                continue
            orientation = attach.get("orientation")
            if orientation is None:
                orientation = self._fallback_orientation()
            forward = _horizontal(quat_rotate(orientation, (0.0, 0.0, 1.0)))
            if forward is None:
                forward = (0.0, 0.0, 1.0)
            # forward x up ekseninden arac sagi; +X yerel sag kabul edilir.
            right = _normalize3((forward[2], 0.0, -forward[0])) or (1.0, 0.0, 0.0)

            sit = (
                float(position[0]) + forward[0] * SIT_FORWARD,
                float(position[1]) - SIT_HEIGHT,
                float(position[2]) + forward[2] * SIT_FORWARD,
            )
            exit_point = (
                sit[0] + right[0] * side * EXIT_DISTANCE,
                0.0,
                sit[2] + right[2] * side * EXIT_DISTANCE,
            )

            existing = previous.get(seat_id)
            if existing is None:
                seat = Seat(seat_id, sit, exit_point, self._vehicle_id())
            else:
                seat = existing
                seat.position = sit
                seat.exit = exit_point
                seat.vehicle_id = self._vehicle_id()
            seats.append(seat)
            sides[seat_id] = side
            rights[seat_id] = right
            yaws[seat_id] = math.degrees(math.atan2(forward[0], forward[2]))

        changed = [seat.seat_id for seat in seats] != [
            seat.seat_id for seat in self._seats
        ]
        self._seats = seats
        self._side = sides
        self._right = rights
        self._yaw = yaws
        if changed:
            _LOG.info(
                "Seating: %d koltuk (%s)",
                len(seats),
                ", ".join(seat.seat_id for seat in seats) or "yok",
            )

    # -- hedefleme -----------------------------------------------------

    def aimed(
        self,
        camera_pos: Sequence[float],
        forward: Sequence[float],
        max_dist: float = AIM_MAX_DISTANCE,
    ) -> Optional[Seat]:
        """Bakis yonune en iyi uyan koltugu dondurur (mesafe + aci skoru)."""
        look = _normalize3(forward)
        if look is None:
            return None
        limit = float(max_dist)
        best: Optional[Seat] = None
        best_score = -1.0
        for seat in self._seats:
            delta_x = seat.position[0] - float(camera_pos[0])
            delta_y = seat.position[1] - float(camera_pos[1])
            delta_z = seat.position[2] - float(camera_pos[2])
            distance = math.sqrt(delta_x * delta_x + delta_y * delta_y + delta_z * delta_z)
            if distance < 1e-4 or distance > limit:
                continue
            facing = (
                delta_x * look[0] + delta_y * look[1] + delta_z * look[2]
            ) / distance
            if facing < AIM_MIN_DOT:
                continue
            score = facing / (1.0 + distance)
            if score > best_score:
                best_score = score
                best = seat
        return best

    # -- oturma durumu -------------------------------------------------

    def enter(self, seat) -> bool:
        """Koltuga oturur; `seat` bir Seat ya da koltuk kimligi olabilir."""
        seat_id = getattr(seat, "seat_id", seat)
        for candidate in self._seats:
            if candidate.seat_id == seat_id:
                self._current = candidate
                _LOG.info("koltuga oturuldu: %s", candidate.seat_id)
                return True
        return False

    def exit(self) -> Optional[Seat]:
        """Oturumu bitirir ve onceki koltugu dondurur."""
        previous = self._current
        self._current = None
        if previous is not None:
            _LOG.info("koltuktan inildi: %s", previous.seat_id)
        return previous

    # -- inme noktasi --------------------------------------------------

    def exit_position(
        self,
        seat: Seat,
        side: Optional[float] = None,
        ground_y: float = 0.0,
    ) -> Vec3:
        """Koltuk yanindan disaridaki inme noktasini hesaplar ve kaydeder.

        `side`: +1 arac sagi, -1 arac soludur; verilmezse koltuk varsayilani
        kullanilir (sofor sol, yolcu sag). Zemin yuksekligi cagirandan gelir.
        """
        if seat is None:
            raise ValueError("seat yok")
        side_value = self._side.get(seat.seat_id, 1.0) if side is None else float(side)
        if side_value == 0.0:
            side_value = 1.0
        right = self._right.get(seat.seat_id, (1.0, 0.0, 0.0))
        point = (
            seat.position[0] + right[0] * side_value * EXIT_DISTANCE,
            float(ground_y),
            seat.position[2] + right[2] * side_value * EXIT_DISTANCE,
        )
        seat.exit = point
        return point

    # -- ic yardimcilar ------------------------------------------------

    def _item(self, part_id: str):
        item_method = getattr(self._car_parts, "item", None)
        if not callable(item_method):
            return None
        return item_method(part_id)

    def _vehicle_id(self) -> str:
        for attribute in ("vehicle_id", "id"):
            value = getattr(self._car_parts, attribute, None)
            if value:
                return str(value)
        return "car"

    def _fallback_orientation(self) -> tuple:
        yaw_deg = getattr(self._car_parts, "yaw_deg", None)
        if yaw_deg is None:
            yaw_deg = getattr(self._car_parts, "_yaw_deg", 0.0)
        return quat_from_euler(float(yaw_deg), 0.0, 0.0)
