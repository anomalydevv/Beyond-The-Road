"""Yakit sistemi: 40 L depo, 10 L bidon, depo kapagi ve aktarim.

- Depo kapagi menteselidir (`fuel_cap`); sol tik tek bas = ac/kapa.
- Kapak acikken ve bidon kapaga 2 m icindeyken sol tik basili = ~4 L/s aktarim.
- Depo dolunca veya bidon bosalinca aktarim durur.
- Depo seviyesi sahne omru boyunca bu nesnede kalir (kayit yok).

Saf Python'dur; raylib kullanmaz. Ray isabeti `wrappers.RayHit`,
`physics.RayHit` ya da sozluk olabilir.
"""

from __future__ import annotations

from typing import Optional, Sequence

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp, distance

from .hinge import ray_hit_point

_LOG = LogManager.get()

CAP_PART_ID = "fuel_cap"


class FuelSystem:
    CAPACITY = 40.0
    CAN_CAPACITY = 10.0
    FILL_RATE = 4.0
    CAN_REACH = 2.0

    def __init__(self, car_parts, level: float = 2.5, can_level: float = CAN_CAPACITY) -> None:
        self._car_parts = car_parts
        self._capacity = float(self.CAPACITY)
        self._level = clamp(float(level), 0.0, self._capacity)
        self._can_level = clamp(float(can_level), 0.0, float(self.CAN_CAPACITY))
        self._cap_open = False
        self._filling = False
        self._can_position: Optional[tuple] = None

    # -- durum -------------------------------------------------------------

    @property
    def level(self) -> float:
        return self._level

    @property
    def capacity(self) -> float:
        return self._capacity

    @property
    def can_level(self) -> float:
        return self._can_level

    @property
    def cap_open(self) -> bool:
        return self._cap_open

    @property
    def filling(self) -> bool:
        return self._filling

    def consume(self, amount: float) -> float:
        """Depodan yakit ceker; gercekte cekilen miktari (L) dondurur.

        Motor tuketimi icin kullanilir. Negatif/sifir miktar yok sayilir;
        depo bosalinca 0.0 doner. Kapak/aktarim durumuna dokunmaz.
        """
        requested = max(0.0, float(amount))
        if requested <= 0.0:
            return 0.0
        taken = min(requested, self._level)
        if taken <= 0.0:
            return 0.0
        self._level -= taken
        _LOG.debug("yakit tuketimi: -%.4f L (depo %.3f)", taken, self._level)
        return taken

    def set_level(self, level: float) -> float:
        """Depo seviyesini 0..kapasite araligina kelepceler ve dondurur."""
        self._level = clamp(float(level), 0.0, self._capacity)
        return self._level

    def set_can_position(self, position: Optional[Sequence[float]]) -> None:
        """Fiziksel bidonun world konumu (opsiyonel; verilmezse ray noktasi kullanilir)."""
        if position is None:
            self._can_position = None
        else:
            self._can_position = (
                float(position[0]),
                float(position[1]),
                float(position[2]),
            )

    def display_state(self) -> dict:
        return {
            "litre": self._level,
            "kapasite": self._capacity,
            "kapak_acik": self._cap_open,
            "bidon_litre": self._can_level,
        }

    # -- kare guncellemesi -------------------------------------------------

    def update(self, dt: float, ray_hit, lmb_down: bool, lmb_pressed: bool) -> None:
        step = clamp(float(dt), 0.0, 0.05)
        self._filling = False
        if self._car_parts is None:
            return

        if lmb_pressed and self._car_parts.hinge_id_from_hit(ray_hit) == CAP_PART_ID:
            self._toggle_cap()

        if not (lmb_down and self._cap_open):
            return
        if self._level >= self._capacity or self._can_level <= 0.0:
            return
        if not self._can_in_range(ray_hit):
            return

        amount = min(
            self.FILL_RATE * step,
            self._can_level,
            self._capacity - self._level,
        )
        if amount <= 0.0:
            return
        self._level += amount
        self._can_level -= amount
        self._filling = True
        _LOG.debug(
            "yakit aktarimi: +%.3f L (depo %.2f, bidon %.2f)",
            amount,
            self._level,
            self._can_level,
        )

    # -- kapak / mesafe ----------------------------------------------------

    def _toggle_cap(self) -> None:
        self._cap_open = not self._cap_open
        hinge = self._car_parts.hinge(CAP_PART_ID)
        if hinge is not None:
            target = hinge.max_angle if self._cap_open else hinge.min_angle
            self._car_parts.set_hinge_angle(CAP_PART_ID, target)
        _LOG.info("yakit kapagi %s", "acildi" if self._cap_open else "kapandi")

    def _can_in_range(self, ray_hit) -> bool:
        cap = self._car_parts.fuel_cap_position()
        if cap is None:
            return False
        if self._can_position is not None:
            return distance(self._can_position, cap) <= self.CAN_REACH + 1e-6
        point = ray_hit_point(ray_hit)
        if point is None:
            return False
        return distance(point, cap) <= self.CAN_REACH + 1e-6
