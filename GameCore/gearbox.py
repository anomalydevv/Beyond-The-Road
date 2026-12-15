"""Manuel vites kutusu: vites secimi, devir ve kavrama carpani.

Saf Python'dur; raylib kullanmaz. Otomatik debriyaj kabul edilir: gaz
verilirken dusuk devirde motor stop etmez; gaz yokken devir 500'un altina
inerse `stalled` olur.

Devir formulu (tekerlek hizindan):
    rpm = |hiz| * oran * 60 / (2*pi*0.36) * 3.9

Vites penceresi:
- R ve N her hizda serbest.
- 1. vitese giris |hiz| < 3 m/s.
- 2+ viteslerde mevcut ve hedef vites devri 3500 altinda olmali.
"""

from __future__ import annotations

import math

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp

_LOG = LogManager.get()

#: Vites oranlari: R -3.2, N 0, 1..5.
DEFAULT_RATIOS = {
    -1: -3.2,
    0: 0.0,
    1: 3.4,
    2: 2.1,
    3: 1.45,
    4: 1.0,
    5: 0.78,
}
#: Gecerli vites sirasi (shift_up/shift_down icin).
GEAR_ORDER = (-1, 0, 1, 2, 3, 4, 5)

#: Tekerlek yaricapi (m) ve son disli orani.
WHEEL_RADIUS = 0.36
FINAL_DRIVE = 3.9

IDLE_RPM = 800.0
MAX_SHIFT_RPM = 3500.0
STALL_RPM = 500.0
FIRST_GEAR_MAX_SPEED = 3.0
#: Bu gaz degerinin altinda debriyaj birakilmis sayilir.
THROTTLE_DEADBAND = 0.05
IDLE_APPROACH = 6.0

#: Kavrama carpani bandi (rpm).
TRACTION_FULL_RPM = 1500.0
TRACTION_FALL_RPM = 3500.0
TRACTION_MAX_RPM = 4500.0
TRACTION_FLOOR = 0.4


class ManualGearbox:
    """Manuel vites kutusu; tekerlek hizindan devir ve kavrama uretir."""

    def __init__(self, gear: int = 0) -> None:
        self.ratios = dict(DEFAULT_RATIOS)
        self.gear = int(gear) if int(gear) in self.ratios else 0
        self.rpm = IDLE_RPM if self.gear == 0 else 0.0
        self.stalled = False
        self.last_denied = ""
        self.wheel_speed = 0.0

    # -- devir -------------------------------------------------------------

    def rpm_for(self, wheel_speed_mps: float, gear: int) -> float:
        """Verilen viteste tekerlek hizindan motor devri (rpm)."""
        ratio = abs(self.ratios.get(int(gear), 0.0))
        speed = abs(float(wheel_speed_mps))
        return speed * ratio * 60.0 / (2.0 * math.pi * WHEEL_RADIUS) * FINAL_DRIVE

    @property
    def traction_factor(self) -> float:
        """Devir bandina gore itki carpani (0..1); bos viteste 0."""
        if self.stalled or self.gear == 0:
            return 0.0
        rpm = self.rpm
        if rpm < STALL_RPM:
            return 0.0
        if rpm < TRACTION_FULL_RPM:
            return (rpm - STALL_RPM) / (TRACTION_FULL_RPM - STALL_RPM)
        if rpm <= TRACTION_FALL_RPM:
            return 1.0
        span = (rpm - TRACTION_FALL_RPM) / (TRACTION_MAX_RPM - TRACTION_FALL_RPM)
        return max(TRACTION_FLOOR, 1.0 - (1.0 - TRACTION_FLOOR) * span)

    # -- kare guncellemesi -------------------------------------------------

    def update(self, dt: float, wheel_speed_mps: float, throttle: float) -> None:
        """Tekerlek hizindan devri/stall durumunu gunceller."""
        step = clamp(float(dt), 0.0, 0.05)
        self.wheel_speed = float(wheel_speed_mps)
        throttle = clamp(float(throttle), 0.0, 1.0)

        if self.gear == 0:
            self.rpm += (IDLE_RPM - self.rpm) * min(1.0, IDLE_APPROACH * step)
            self.stalled = False
            return

        raw = self.rpm_for(self.wheel_speed, self.gear)
        if raw >= STALL_RPM:
            self.stalled = False
        elif throttle < THROTTLE_DEADBAND:
            if not self.stalled:
                _LOG.info(
                    "motor stop etti (vites %s, %.0f rpm)",
                    self._label(self.gear),
                    raw,
                )
            self.stalled = True
        else:
            # Otomatik debriyaj kaydiriyor: gaz varken stop yok.
            self.stalled = False
        self.rpm = 0.0 if self.stalled else raw

    # -- vites secimi ------------------------------------------------------

    def set_gear(self, gear: int) -> bool:
        """Vitesi degistirir; hiz penceresi uymazsa False + `last_denied`."""
        try:
            target = int(gear)
        except (TypeError, ValueError):
            self.last_denied = "GECERSIZ VITES"
            return False
        if target not in self.ratios:
            self.last_denied = "GECERSIZ VITES"
            return False
        if target == self.gear:
            self.last_denied = ""
            return True

        if target in (-1, 0):
            self.gear = target
            self.last_denied = ""
            if target == 0:
                self.stalled = False
            _LOG.debug("vites: %s", self._label(target))
            return True

        if target == 1:
            if abs(self.wheel_speed) >= FIRST_GEAR_MAX_SPEED:
                self.last_denied = "1. VITES ICIN HIZ COK YUKSEK (< 3 m/s)"
                return False
            self.gear = target
            self.last_denied = ""
            _LOG.debug("vites: %s", self._label(target))
            return True

        current_rpm = self.rpm_for(self.wheel_speed, self.gear)
        target_rpm = self.rpm_for(self.wheel_speed, target)
        if current_rpm >= MAX_SHIFT_RPM:
            self.last_denied = "MEVCUT VITES DEVIR COK YUKSEK (> 3500)"
            return False
        if target_rpm >= MAX_SHIFT_RPM:
            self.last_denied = "HEDEF VITES DEVIR COK YUKSEK (> 3500)"
            return False
        self.gear = target
        self.last_denied = ""
        _LOG.debug("vites: %s", self._label(target))
        return True

    def shift_up(self) -> bool:
        """Bir ust vitese gecer (R -> N -> 1 -> ... -> 5)."""
        index = GEAR_ORDER.index(self.gear)
        if index >= len(GEAR_ORDER) - 1:
            self.last_denied = "SON VITES"
            return False
        return self.set_gear(GEAR_ORDER[index + 1])

    def shift_down(self) -> bool:
        """Bir alt vitese gecer (5 -> ... -> 1 -> N -> R)."""
        index = GEAR_ORDER.index(self.gear)
        if index <= 0:
            self.last_denied = "GERI VITES"
            return False
        return self.set_gear(GEAR_ORDER[index - 1])

    def to_neutral(self) -> bool:
        return self.set_gear(0)

    def reverse(self) -> bool:
        return self.set_gear(-1)

    # -- HUD ---------------------------------------------------------------

    def display(self) -> dict:
        """HUD icin vites/devir/stall ozeti."""
        return {
            "gear": self._label(self.gear),
            "rpm": int(round(self.rpm)),
            "stalled": self.stalled,
        }

    @staticmethod
    def _label(gear: int) -> str:
        if gear == -1:
            return "R"
        if gear == 0:
            return "N"
        return str(gear)
