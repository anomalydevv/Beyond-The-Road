"""Motor simulasyonu: parca durumu, devir, sicaklik ve yakit tuketimi.

Saf Python'dur; raylib kullanmaz. `Vehicle` her karede `update` cagirir ve
`fuel_use` degerini kendi `FuelSystem`'ine aktarir. Calisma kosulu: motor +
aku + yakit. Radyator yoksa motor 60-90 s icinde 120 C uzerine cikar,
`overheated` olur ve guc kesilir.

Formuller / sabitler:
- hedef devir = 800 + gaz*2200 + yuk*1200 (0..4500 rpm), yumusak yaklasim.
- yakit tuketimi = 0.0008 + gaz*0.004 + yuk*0.003 L/s.
- radyatorlu sicaklik hedefi = 88 + yuk*12 C; radyatorsuz hedef 130 C.
- 120 C ustu hararet; 105 C altina inince hararet kaydi silinir.

Not: hararette `power_factor` sifirdir (guc tamamen kesilir). Radyatorsuz
motor 105 C'yi gectikce guc 120 C'ye dogru 0.35 tabanina kadar duser.
"""

from __future__ import annotations

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp

_LOG = LogManager.get()

#: Rolanti devri (rpm).
IDLE_RPM = 800.0
#: Motorun ulasabilecegi en yuksek devir (rpm).
MAX_RPM = 4500.0
#: Bu sicakligin uzerinde hararet baslar (C).
OVERHEAT_C = 120.0
#: Hararet kaydi bu sicakligin altina inince silinir (C).
RESET_HEAT_C = 105.0
#: Varsayilan ortam sicakligi (C).
AMBIENT_C = 25.0

#: Radyatorlu motorun denge sicakligi (C) ve yuk ile artisi.
RADIATOR_TARGET_C = 88.0
RADIATOR_LOAD_GAIN_C = 12.0
#: Radyatorsuz motorun hedef sicakligi (C).
NO_RADIATOR_TARGET_C = 130.0

#: Sicaklik yaklasim katsayilari (1/s). Radyatorsuz deger, 25 C'den
#: 120 C'ye ~76 s'de cikacak sekilde secildi (60-90 s penceresi).
RADIATOR_HEAT_RATE = 0.08
NO_RADIATOR_HEAT_RATE = 0.031
COOL_RATE = 0.02

#: Devir yaklasim katsayilari (1/s).
RPM_APPROACH = 4.0
IDLE_APPROACH = 6.0

#: Radyatorsuz guc dususunun taban degeri.
NO_RADIATOR_POWER_FLOOR = 0.35
#: Guc dususunun basladigi / tamamlandigi sicakliklar (C).
POWER_FADE_START_C = 105.0
POWER_FADE_END_C = 120.0


class EngineSim:
    """Tek bir motorun saf Python simulasyonu.

    Parca durumu disaridan (`Vehicle.set_parts_from_car_parts`) verilir;
    dogrudan kurulumda hepsi takili kabul edilir. `fuel_level` her karede
    `update` ile beslenir; `try_start` icin son bilinen deger kullanilir.
    """

    def __init__(
        self,
        has_engine: bool = True,
        has_radiator: bool = True,
        has_battery: bool = True,
        has_steering: bool = True,
        ambient: float = AMBIENT_C,
    ) -> None:
        self.has_engine = bool(has_engine)
        self.has_radiator = bool(has_radiator)
        self.has_battery = bool(has_battery)
        self.has_steering = bool(has_steering)

        self.running = False
        self.rpm = 0.0
        self.temperature = float(ambient)
        self.overheated = False
        self.stalled = False
        self.fuel_use = 0.0
        #: Son bilinen depo seviyesi (L). Bilinmiyorken yakit var kabul edilir.
        self.fuel_level = 1.0
        self.ambient = float(ambient)

    # -- parca durumu ------------------------------------------------------

    def set_parts(
        self,
        engine=None,
        radiator=None,
        battery=None,
        steering=None,
    ) -> None:
        """Parca durumlarini gunceller; None verilen alan degismez.

        Motor sokulmusse calisan motor durdurulur. Radyator/aku degisimi
        anlik durdurma yapmaz (aku calisirken alternator sayilir).
        """
        if engine is not None:
            self.has_engine = bool(engine)
        if radiator is not None:
            self.has_radiator = bool(radiator)
        if battery is not None:
            self.has_battery = bool(battery)
        if steering is not None:
            self.has_steering = bool(steering)
        if not self.has_engine and self.running:
            self._stop("MOTOR SOKULDU")

    # -- calistirma --------------------------------------------------------

    def start_blocker(self) -> str:
        """Calistirmayi engelleyen neden; calisabilirse bos metin."""
        if not self.has_engine:
            return "MOTOR YOK"
        if not self.has_battery:
            return "AKU YOK"
        if self.fuel_level <= 0.0:
            return "YAKIT YOK"
        return ""

    def try_start(self, fuel_level=None) -> bool:
        """Motoru calistirmayi dener; basarisizsa False ve neden loglanir."""
        if fuel_level is not None:
            self.fuel_level = float(fuel_level)
        blocker = self.start_blocker()
        if blocker:
            self.running = False
            self.stalled = False
            _LOG.info("motor calismadi: %s", blocker)
            return False
        if self.running:
            return True
        self.running = True
        self.stalled = False
        self.rpm = max(self.rpm, IDLE_RPM * 0.75)
        _LOG.info("motor calisti (yakit %.2f L)", self.fuel_level)
        return True

    def shutdown(self) -> None:
        """Motoru kapatir; sicaklik dogal olarak sogumaya devam eder."""
        if self.running:
            _LOG.info("motor kapatildi")
        self.running = False
        self.stalled = False
        self.rpm = 0.0
        self.fuel_use = 0.0

    # -- guc ---------------------------------------------------------------

    @property
    def power_factor(self) -> float:
        """Motordan alinabilen guc carpani (0..1).

        Hararette guc tamamen kesilir (0.0). Radyatorsuz motor 105 C'yi
        gectikce carpan 120 C'ye dogru 0.35 tabanina duser; normalde 1.0.
        """
        if not self.running:
            return 0.0
        if self.overheated:
            return 0.0
        if not self.has_radiator and self.temperature > POWER_FADE_START_C:
            span = (
                (self.temperature - POWER_FADE_START_C)
                / (POWER_FADE_END_C - POWER_FADE_START_C)
            )
            span = clamp(span, 0.0, 1.0)
            return 1.0 - (1.0 - NO_RADIATOR_POWER_FLOOR) * span
        return 1.0

    # -- kare guncellemesi -------------------------------------------------

    def update(
        self,
        dt: float,
        throttle: float,
        engine_load: float,
        fuel_level: float,
        ambient: float = AMBIENT_C,
    ) -> None:
        """Bir kare ilerletir; yakit tuketmez, yalnizca `fuel_use` uretir."""
        step = clamp(float(dt), 0.0, 0.05)
        self.ambient = float(ambient)
        self.fuel_level = float(fuel_level)
        throttle = clamp(float(throttle), 0.0, 1.0)
        load = clamp(float(engine_load), 0.0, 1.0)

        if not self.running:
            self._cool(step)
            self.rpm += (0.0 - self.rpm) * min(1.0, IDLE_APPROACH * step)
            self.fuel_use = 0.0
            return

        if not self.has_engine:
            self._stop("MOTOR SOKULDU")
            self._cool(step)
            return

        if self.fuel_level <= 0.0:
            self._stop("YAKIT BITTI")
            self.stalled = True
            self._cool(step)
            return

        target_rpm = clamp(
            IDLE_RPM + throttle * 2200.0 + load * 1200.0, 0.0, MAX_RPM
        )
        if self.overheated:
            # Guc kesik: devir rolantiye iner, arac itki uretemez.
            target_rpm = IDLE_RPM
        self.rpm += (target_rpm - self.rpm) * min(1.0, RPM_APPROACH * step)
        self.fuel_use = 0.0008 + throttle * 0.004 + load * 0.003

        if self.has_radiator:
            temp_target = RADIATOR_TARGET_C + load * RADIATOR_LOAD_GAIN_C
            rate = RADIATOR_HEAT_RATE
        else:
            temp_target = NO_RADIATOR_TARGET_C
            rate = NO_RADIATOR_HEAT_RATE
        self.temperature += (temp_target - self.temperature) * min(
            1.0, rate * step
        )
        self._update_overheat()

    # -- ic yardimcilar ----------------------------------------------------

    def _stop(self, reason: str) -> None:
        if self.running:
            _LOG.info("motor durdu: %s", reason)
        self.running = False
        self.fuel_use = 0.0
        self.rpm = 0.0

    def _cool(self, step: float) -> None:
        self.temperature += (self.ambient - self.temperature) * min(
            1.0, COOL_RATE * step
        )
        self._update_overheat()

    def _update_overheat(self) -> None:
        if self.temperature > OVERHEAT_C:
            if not self.overheated:
                self.overheated = True
                _LOG.info("motor hararet yapti: %.1f C", self.temperature)
        elif self.overheated and self.temperature < RESET_HEAT_C:
            self.overheated = False
            _LOG.info("motor sogudu: %.1f C", self.temperature)
