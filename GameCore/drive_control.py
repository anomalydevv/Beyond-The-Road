"""Surus kontrolu: klavye girdisini araca cevirir (saf Python, raylib'siz).

- Atesleme (I): motoru calistirir/durdurur; nedenini `message` olarak verir.
- Otomatik vites: W ile 1. vitese kalkar, devir 2600'u gecince buyutur,
  devir 800 altina inince kucultur; dururken S basili tutulunca R'ye gecer
  (geri gaz S olur); R'deyken W basili tutulunca tekrar 1'e gecer.
- Manuel mudahale: yukari/asagi ok tuslari vitesi elle degistirir ve otomatik
  vitesi kisa sure askiya alir.
- Fren: ileri viteste S frendir; geri viteste W frendir.
- El freni, direksiyon ve gaz dogrudan `Vehicle.update_drive`'a iletilir.

Sahne yalnizca `update(...)` cagirir ve `message`/`display` alanlarini HUD'da
kullanir.
"""

from __future__ import annotations

from AnomalyEngine.logging_manager import LogManager

_LOG = LogManager.get()

#: Otomatik vites esikleri.
UPSHIFT_RPM = 2600.0
DOWNSHIFT_RPM = 800.0
REVERSE_HOLD_TIME = 0.35
FORWARD_HOLD_TIME = 0.25
STOP_SPEED = 0.6
#: Manuel vites mudahalesinden sonra otomatigin bekledigi sure (s).
MANUAL_COOLDOWN = 1.2
#: HUD mesaj suresi (s).
MESSAGE_TIME = 2.4


class DriveControl:
    """Girdi -> arac surusu; otomatik vites + atesleme mantigi."""

    def __init__(self) -> None:
        self.message = ""
        self._message_timer = 0.0
        self._reverse_hold = 0.0
        self._forward_hold = 0.0
        self._manual_cooldown = 0.0

    def _say(self, text: str) -> None:
        self.message = str(text)
        self._message_timer = MESSAGE_TIME

    def reset(self) -> None:
        self.message = ""
        self._message_timer = 0.0
        self._reverse_hold = 0.0
        self._forward_hold = 0.0
        self._manual_cooldown = 0.0

    def update(
        self,
        dt: float,
        vehicle,
        throttle: bool,
        brake: bool,
        steer: float,
        handbrake: bool,
        ignition: bool = False,
        shift_up: bool = False,
        shift_down: bool = False,
        ground_height=0.0,
        colliders=None,
    ) -> None:
        dt = max(0.0, float(dt))
        if self._message_timer > 0.0:
            self._message_timer -= dt
            if self._message_timer <= 0.0:
                self.message = ""
        if self._manual_cooldown > 0.0:
            self._manual_cooldown = max(0.0, self._manual_cooldown - dt)

        throttle_in = 1.0 if throttle else 0.0
        brake_in = 1.0 if brake else 0.0
        steer_in = max(-1.0, min(1.0, float(steer)))
        engine = vehicle.engine
        gearbox = vehicle.gearbox
        speed = float(vehicle.physics.speed)
        # Direksiyon janti sokulmusse direksiyon tutmaz (parca bagimliligi).
        has_steering = bool(getattr(engine, "has_steering", True))
        if not has_steering:
            steer_in = 0.0

        if ignition:
            if engine.running:
                engine.shutdown()
                self._say("MOTOR KAPATILDI")
            else:
                if vehicle.start_engine():
                    self._say("MOTOR CALISTI")
                else:
                    self._say("MOTOR CALISMADI: " + (engine.start_blocker() or "BILINMEYEN"))
                    _LOG.info("atesleme basarisiz: %s", engine.start_blocker())

        if shift_up:
            if gearbox.shift_up():
                self._manual_cooldown = MANUAL_COOLDOWN
                self._say("VITES " + gearbox.display()["gear"])
            else:
                self._say(gearbox.last_denied or "VITES DEGISMEDI")
        if shift_down:
            if gearbox.shift_down():
                self._manual_cooldown = MANUAL_COOLDOWN
                self._say("VITES " + gearbox.display()["gear"])
            else:
                self._say(gearbox.last_denied or "VITES DEGISMEDI")

        if engine.running:
            self._update_auto_gears(dt, vehicle, throttle_in, brake_in, speed)

        gear = int(getattr(gearbox, "gear", 0))
        if gear == -1:
            drive_throttle = brake_in if engine.running else 0.0
            drive_brake = throttle_in
        else:
            drive_throttle = throttle_in if engine.running else 0.0
            drive_brake = brake_in

        vehicle.update_drive(
            dt,
            drive_throttle,
            drive_brake,
            steer_in,
            bool(handbrake),
            ground_height,
            colliders,
        )

    # -- otomatik vites ----------------------------------------------------

    def _update_auto_gears(
        self, dt: float, vehicle, throttle: float, brake: float, speed: float
    ) -> None:
        gearbox = vehicle.gearbox
        gear = int(gearbox.gear)
        rpm = float(gearbox.rpm)

        if gearbox.stalled:
            # Otomatik debriyaj: devir dustuyse bos vitese al; gaz gelince
            # tekrar 1'e girer (motor rolantide calismaya devam eder).
            gearbox.to_neutral()
            self._say("BOS VITES")
            return

        if gear == 0:
            if throttle > 0.05 and gearbox.set_gear(1):
                gear = 1
                self._say("1. VITES")
            elif brake > 0.05 and abs(speed) < STOP_SPEED and gearbox.set_gear(-1):
                gear = -1
                self._say("GERI VITES")
            self._reverse_hold = 0.0
            self._forward_hold = 0.0
            return

        if gear >= 1:
            if brake > 0.5 and throttle < 0.1 and abs(speed) < STOP_SPEED:
                self._reverse_hold += dt
                if self._reverse_hold >= REVERSE_HOLD_TIME:
                    self._reverse_hold = 0.0
                    if gearbox.set_gear(-1):
                        gear = -1
                        self._say("GERI VITES")
                        return
            else:
                self._reverse_hold = 0.0
            self._forward_hold = 0.0

        if gear == -1:
            if throttle > 0.5 and speed > -STOP_SPEED:
                self._forward_hold += dt
                if self._forward_hold >= FORWARD_HOLD_TIME:
                    self._forward_hold = 0.0
                    if gearbox.set_gear(1):
                        gear = 1
                        self._say("1. VITES")
            else:
                self._forward_hold = 0.0
            self._reverse_hold = 0.0
            return

        if self._manual_cooldown > 0.0 or gear < 1:
            return
        if gear > 1 and rpm < DOWNSHIFT_RPM:
            if gearbox.set_gear(gear - 1):
                self._say("VITES " + gearbox.display()["gear"])
            return
        if gear < 5 and rpm > UPSHIFT_RPM and throttle > 0.05:
            if gearbox.set_gear(gear + 1):
                self._say("VITES " + gearbox.display()["gear"])

    # -- HUD ---------------------------------------------------------------

    def display(self, vehicle) -> dict:
        gearbox = vehicle.gearbox
        engine = vehicle.engine
        physics = vehicle.physics
        return {
            "speed_kmh": abs(float(physics.speed)) * 3.6,
            "gear": gearbox.display()["gear"],
            "rpm": int(round(float(engine.rpm))),
            "running": bool(engine.running),
            "fuel": float(vehicle.fuel.level),
            "temp": float(engine.temperature),
            "overheated": bool(engine.overheated),
            "message": self.message,
        }
