"""Arac fizigi (saf Python, raylib'siz).

Durum: world konumu, yaw (derece), boyuna hiz (m/s, ileri +), yana kayma
hizi (m/s, sag +), direksiyon (-1..+1; + sag), el freni. Model:

- Gaz: `throttle * engine.power_factor * traction * gear_dir * MAX_DRIVE_FORCE`.
  Motor calismiyor ya da vites bos/stall ise itki sifirdir.
- Boyuna: `a = F/m - drag*v*|v| - rolling*v - fren - yokus`.
- Direksiyon: bisiklet modeli `yaw_rate = v / L * tan(steer_max * steer)`;
  direksiyon yumusak doner (ani kirilma yok), yuksek hizda etkin aci azalir.
- Yana kayma (drift): virajda merkezkac yana hiz besler, lastik tutusu
  sondurur; el freni tutusu dusurup arkayi kaydirir (patinaj/drift).
- El freni: guclu yavaslama + direksiyon yonunde ekstra yaw salinimi.
- Yokus: on/arka/yan zemin yuksekligi farkindan egim ivmesi ve gorsel
  pitch/roll; gaz/fren ve viraj ivmesi de govdeyi yatirir (dalma/yatis).
- Collider: on/arka/yan noktalar `resolve_circle` ile itilir; carpismada
  hiz %60 azalir (x0.4) ve `consume_impact()` icin carpisma siddeti kaydedilir.

`update` dt'yi en fazla 0.05 s'lik alt adimlara boler; boylece buyuk dt'de de
sayisal olarak kararli kalir.
"""

from __future__ import annotations

import math
from typing import Optional, Sequence

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp

from GameCore.gearbox import (
    STALL_RPM,
    THROTTLE_DEADBAND,
    TRACTION_FALL_RPM,
    TRACTION_FLOOR,
    TRACTION_FULL_RPM,
    TRACTION_MAX_RPM,
)

_LOG = LogManager.get()

#: Arac kutlesi (kg).
MASS = 1100.0
#: Tam gazdaki tepe itki kuvveti (N).
MAX_DRIVE_FORCE = 6000.0
#: Aerodinamik surukleme katsayisi (v*|v| carpani, 1/m).
DRAG = 0.0009
#: Yuvarlanma direnci (v carpani, 1/s).
ROLLING_RESISTANCE = 0.035
#: Fren pedali tam basiliyken yavaslama (m/s^2).
BRAKE_DECEL = 11.0
#: El freni yavaslamasi (m/s^2).
HANDBRAKE_DECEL = 16.0
#: Aks mesafesi (m), tekerlek izi genisligi (m).
WHEELBASE = 2.6
TRACK_WIDTH = 1.7
#: Dusuk hizdaki en buyuk direksiyon acisi (derece).
STEER_MAX_DEG = 32.0
#: Direksiyonun hedefe ulasma ve birakinca toparlanma hizi (1/s).
STEER_RATE = 3.5
STEER_RETURN_RATE = 5.5
#: Yuksek hizda direksiyon acisinin azaldigi referans hiz (m/s).
STEER_HIGH_SPEED_REF = 12.0
#: El freninde direksiyona eklenen ek yaw orani (rad/s).
HANDBRAKE_YAW_BOOST = 1.6
#: El freni yaw artisinin doygunluk hizi (m/s).
HANDBRAKE_YAW_REF_SPEED = 10.0
#: Lastik yana tutus sonum orani (1/s): normal ve el freni.
LATERAL_GRIP = 10.0
LATERAL_GRIP_HANDBRAKE = 1.4
#: Govde yatis/dalma kazanclari ve sinirlari (derece).
ROLL_GAIN = 0.65
PITCH_GAIN = 0.55
MAX_BODY_TILT = 7.0
TILT_APPROACH = 7.0
#: Yer cekimi (m/s^2).
GRAVITY = 9.81
#: Carpismadan sonra hizin korunan orani (%60 azalma).
COLLISION_SPEED_KEEP = 0.4
#: Alt adim ust siniri (s).
MAX_SUBSTEP = 0.05
#: Collider dikey araligi (m).
COLLIDER_HEIGHT = 1.2
#: Govde test noktalari: (yerel x, yerel z, yaricap).
_COLLIDER_POINTS = (
    (0.0, 1.95, 0.75),
    (0.0, -1.95, 0.75),
    (-0.95, 0.0, 0.55),
    (0.95, 0.0, 0.55),
)


def _traction_for_rpm(rpm: float) -> float:
    """Devir bandina gore kavrama carpani (gearbox ile ayni egri)."""
    value = float(rpm)
    if value < STALL_RPM:
        return 0.0
    if value < TRACTION_FULL_RPM:
        return (value - STALL_RPM) / (TRACTION_FULL_RPM - STALL_RPM)
    if value <= TRACTION_FALL_RPM:
        return 1.0
    span = (value - TRACTION_FALL_RPM) / (TRACTION_MAX_RPM - TRACTION_FALL_RPM)
    return max(TRACTION_FLOOR, 1.0 - (1.0 - TRACTION_FLOOR) * span)


def _ground_at(ground_height, x: float, z: float) -> float:
    """ground_height callable (x,z) ya da sabit sayi olabilir."""
    if ground_height is None:
        return 0.0
    if callable(ground_height):
        return float(ground_height(x, z))
    return float(ground_height)


class CarPhysics:
    """Tek bir arabanin saf Python hareket modeli."""

    def __init__(self, position: Sequence[float] = (0.0, 0.0, 0.0), yaw_deg: float = 0.0) -> None:
        self.position = (0.0, 0.0, 0.0)
        self.yaw_deg = 0.0
        self.speed = 0.0
        self.lateral_speed = 0.0
        self.steer = 0.0
        self.handbrake = False
        self.roll_deg = 0.0
        self.pitch_deg = 0.0
        self.longitudinal_accel = 0.0
        self.dynamic_roll = 0.0
        self.dynamic_pitch = 0.0
        self._impact_speed = 0.0
        self._impact_dir = (0.0, 0.0, 0.0)
        self.set_pose(position, yaw_deg)

    # -- durum -------------------------------------------------------------

    def set_pose(self, position: Sequence[float], yaw_deg: float) -> None:
        """Konum ve yonu ayarlar; hiz/direksiyon durumuna dokunmaz."""
        self.position = (
            float(position[0]),
            float(position[1]),
            float(position[2]),
        )
        self.yaw_deg = float(yaw_deg)

    def reset(self, position: Sequence[float], yaw_deg: float) -> None:
        """Konum/yonu ayarlar ve tum hareket durumunu sifirlar."""
        self.set_pose(position, yaw_deg)
        self.speed = 0.0
        self.lateral_speed = 0.0
        self.steer = 0.0
        self.handbrake = False
        self.roll_deg = 0.0
        self.pitch_deg = 0.0
        self.longitudinal_accel = 0.0
        self.dynamic_roll = 0.0
        self.dynamic_pitch = 0.0
        self._impact_speed = 0.0
        self._impact_dir = (0.0, 0.0, 0.0)

    @property
    def heading_rad(self) -> float:
        return math.radians(self.yaw_deg)

    def forward_vector(self) -> tuple:
        yaw = self.heading_rad
        return (math.sin(yaw), 0.0, math.cos(yaw))

    def right_vector(self) -> tuple:
        yaw = self.heading_rad
        return (math.cos(yaw), 0.0, -math.sin(yaw))

    def velocity_vector(self) -> tuple:
        """Dunya uzayinda guncel hiz vektoru (boyuna + yana kayma)."""
        yaw = self.heading_rad
        sin_y = math.sin(yaw)
        cos_y = math.cos(yaw)
        return (
            sin_y * self.speed + cos_y * self.lateral_speed,
            0.0,
            cos_y * self.speed - sin_y * self.lateral_speed,
        )

    def consume_impact(self) -> float:
        """Son `update`ten bu yana en siddetli carpisma hizini (m/s) dondurur.

        Deger okununca sifirlanir; arac katmani bunu parca kopma/dağılma
        mekanigini tetiklemek icin kullanir.
        """
        value = self._impact_speed
        self._impact_speed = 0.0
        return value

    def apply_to_car_parts(self, car_parts) -> None:
        """Mevcut pozu `CarParts.set_pose` uzerinden gorsel govdeye uygular."""
        if car_parts is None or not hasattr(car_parts, "set_pose"):
            return
        try:
            car_parts.set_pose(
                self.position,
                self.yaw_deg,
                pitch_deg=self.pitch_deg,
                roll_deg=self.roll_deg,
            )
        except TypeError:
            car_parts.set_pose(self.position, self.yaw_deg)

    # -- kare guncellemesi -------------------------------------------------

    def update(
        self,
        dt: float,
        throttle: float,
        brake: float,
        steer_input: float,
        handbrake: bool,
        gearbox,
        engine,
        ground_height,
        colliders,
    ) -> None:
        """Bir kare ilerletir; girdiler 0..1 (direksiyon -1..+1)."""
        dt = float(dt)
        if dt <= 0.0:
            return
        throttle_c = clamp(float(throttle), 0.0, 1.0)
        brake_c = clamp(float(brake), 0.0, 1.0)
        steer_target = clamp(float(steer_input), -1.0, 1.0)
        self.handbrake = bool(handbrake)
        steps = max(1, int(math.ceil(dt / MAX_SUBSTEP)))
        sub_dt = dt / steps
        travelled_accel = 0.0
        for _ in range(steps):
            step_accel = self._step(
                sub_dt,
                throttle_c,
                brake_c,
                steer_target,
                gearbox,
                engine,
                ground_height,
                colliders,
            )
            travelled_accel += step_accel * sub_dt
        self.longitudinal_accel = travelled_accel / dt

    # -- ic adim -----------------------------------------------------------

    def _step(
        self,
        dt: float,
        throttle: float,
        brake: float,
        steer_target: float,
        gearbox,
        engine,
        ground_height,
        colliders,
    ) -> float:
        self._update_steer(dt, steer_target)
        stalled = False
        if gearbox is not None:
            gearbox.update(dt, self.speed, throttle)
            stalled = bool(getattr(gearbox, "stalled", False))
        drive_accel = self._drive_accel(throttle, gearbox, engine, stalled)
        slope_accel = self._slope_accel(ground_height)
        brake_accel = BRAKE_DECEL * brake
        if self.handbrake:
            brake_accel += HANDBRAKE_DECEL
        speed_before = self.speed
        self.speed = self._integrate_speed(
            self.speed, drive_accel, brake_accel, slope_accel, dt
        )
        applied_accel = (self.speed - speed_before) / dt if dt > 0.0 else 0.0
        yaw_rate = self._update_yaw(dt)
        self._update_slip(dt, yaw_rate)
        self._move(dt)
        self._update_body_tilt(dt, drive_accel, brake_accel, yaw_rate, ground_height)

        x, _, z = self.position
        self.position = (x, _ground_at(ground_height, x, z), z)
        if self._resolve_collisions(colliders):
            x, _, z = self.position
            self.position = (x, _ground_at(ground_height, x, z), z)
        return applied_accel

    def _update_steer(self, dt: float, target: float) -> None:
        delta = target - self.steer
        if abs(delta) <= 1e-9:
            self.steer = target
            return
        # Direksiyona donus hizli, birakinca kendiliginden toparlanma daha hizli.
        returning = abs(target) < abs(self.steer) and target * self.steer >= 0.0
        rate = STEER_RETURN_RATE if returning else STEER_RATE
        max_step = rate * dt
        if abs(delta) <= max_step:
            self.steer = target
        else:
            self.steer += math.copysign(max_step, delta)
        self.steer = clamp(self.steer, -1.0, 1.0)

    def _drive_accel(self, throttle: float, gearbox, engine, stalled: bool) -> float:
        if gearbox is None or engine is None or stalled:
            return 0.0
        if not bool(getattr(engine, "running", False)):
            return 0.0
        power = float(getattr(engine, "power_factor", 0.0))
        if power <= 0.0:
            return 0.0
        gear = int(getattr(gearbox, "gear", 0))
        if gear == 0:
            return 0.0
        gear_dir = -1.0 if gear < 0 else 1.0
        traction = float(getattr(gearbox, "traction_factor", 0.0))
        gear_rpm = float(getattr(gearbox, "rpm", 0.0))
        # Kalkis: debriyaj kaymasi devir bandini doldurur (gearbox tek basina
        # duran araci 0 rpm'de birakir; motor devri kavramayi saglar).
        if throttle >= THROTTLE_DEADBAND and gear_rpm < TRACTION_FULL_RPM:
            engine_rpm = float(getattr(engine, "rpm", 0.0) or 0.0)
            if engine_rpm <= 0.0:
                engine_rpm = 800.0 + throttle * 2200.0
            slip_rpm = max(gear_rpm, engine_rpm)
            traction = max(traction, _traction_for_rpm(slip_rpm))
        force = throttle * power * traction * gear_dir
        return force * MAX_DRIVE_FORCE / MASS

    def _slope_accel(self, ground_height) -> float:
        if not callable(ground_height):
            return 0.0
        yaw = math.radians(self.yaw_deg)
        forward_x = math.sin(yaw)
        forward_z = math.cos(yaw)
        half = WHEELBASE * 0.5
        x, _, z = self.position
        h_front = _ground_at(ground_height, x + forward_x * half, z + forward_z * half)
        h_rear = _ground_at(ground_height, x - forward_x * half, z - forward_z * half)
        slope = (h_front - h_rear) / WHEELBASE
        return GRAVITY * math.sin(math.atan(slope))

    @staticmethod
    def _integrate_speed(
        speed: float,
        drive_accel: float,
        brake_accel: float,
        slope_accel: float,
        dt: float,
    ) -> float:
        drag = -DRAG * speed * abs(speed) - ROLLING_RESISTANCE * speed
        base = drive_accel + drag - slope_accel
        if brake_accel > 0.0:
            if abs(speed) > 1e-4:
                direction = 1.0 if speed > 0.0 else -1.0
                net = base - direction * brake_accel
                new_speed = speed + net * dt
                if new_speed * speed < 0.0:
                    new_speed = 0.0
                return new_speed
            if abs(base) <= brake_accel:
                return 0.0
            direction = 1.0 if base > 0.0 else -1.0
            return (base - direction * brake_accel) * dt
        return speed + base * dt

    def _update_yaw(self, dt: float) -> float:
        speed = self.speed
        scale = 1.0 / (1.0 + (abs(speed) / STEER_HIGH_SPEED_REF) ** 2)
        angle = math.radians(STEER_MAX_DEG) * self.steer * scale
        yaw_rate = speed / WHEELBASE * math.tan(angle)
        if self.handbrake and abs(speed) > 0.3:
            boost = HANDBRAKE_YAW_BOOST * min(
                1.0, abs(speed) / HANDBRAKE_YAW_REF_SPEED
            )
            yaw_rate += self.steer * boost * (1.0 if speed >= 0.0 else -1.0)
        self.yaw_deg += math.degrees(yaw_rate) * dt
        return yaw_rate

    def _update_slip(self, dt: float, yaw_rate: float) -> None:
        """Yana kayma: viraj merkezkaci + lastik tutusu sonumu."""
        grip = LATERAL_GRIP_HANDBRAKE if self.handbrake else LATERAL_GRIP
        # Virajda govde disa savrulur (sag virajda yana hiz sola = negatif).
        self.lateral_speed += -self.speed * yaw_rate * dt
        decay = math.exp(-grip * dt)
        self.lateral_speed *= decay
        if abs(self.lateral_speed) < 0.002 and abs(self.speed) < 0.2:
            self.lateral_speed = 0.0
        # Asiri kaymada (drift) yana hiz bir tavana yumusak kelepcelenir.
        limit = max(2.0, abs(self.speed) * 0.65)
        if abs(self.lateral_speed) > limit:
            self.lateral_speed = math.copysign(limit, self.lateral_speed)

    def _update_body_tilt(
        self, dt: float, drive_accel: float, brake_accel: float, yaw_rate: float, ground_height
    ) -> None:
        step = clamp(dt * TILT_APPROACH, 0.0, 1.0)
        lateral_accel = self.speed * yaw_rate
        roll_target = clamp(
            math.degrees(math.atan(lateral_accel / GRAVITY)) * ROLL_GAIN,
            -MAX_BODY_TILT,
            MAX_BODY_TILT,
        )
        # Gazda arka oturur (burun kalkar = negatif pitch), frende burun dalar.
        long_accel = drive_accel - (1.0 if self.speed >= 0.0 else -1.0) * brake_accel
        pitch_target = clamp(
            -math.degrees(math.atan(long_accel / GRAVITY)) * PITCH_GAIN,
            -MAX_BODY_TILT,
            MAX_BODY_TILT,
        )
        self.dynamic_roll += (roll_target - self.dynamic_roll) * step
        self.dynamic_pitch += (pitch_target - self.dynamic_pitch) * step
        terrain_pitch = 0.0
        terrain_roll = 0.0
        if callable(ground_height):
            yaw = math.radians(self.yaw_deg)
            sin_y = math.sin(yaw)
            cos_y = math.cos(yaw)
            x, _, z = self.position
            half_l = WHEELBASE * 0.5
            half_w = TRACK_WIDTH * 0.5
            h_front = _ground_at(ground_height, x + sin_y * half_l, z + cos_y * half_l)
            h_rear = _ground_at(ground_height, x - sin_y * half_l, z - cos_y * half_l)
            h_right = _ground_at(ground_height, x + cos_y * half_w, z - sin_y * half_w)
            h_left = _ground_at(ground_height, x - cos_y * half_w, z + sin_y * half_w)
            terrain_pitch = -math.degrees(
                math.atan((h_front - h_rear) / WHEELBASE)
            )
            terrain_roll = math.degrees(
                math.atan((h_right - h_left) / TRACK_WIDTH)
            )
        target_pitch = clamp(terrain_pitch + self.dynamic_pitch, -20.0, 20.0)
        target_roll = clamp(terrain_roll + self.dynamic_roll, -20.0, 20.0)
        # Zemin basamaklarinda (garaj esigi) govde aniden sicramasin: yumusat.
        self.pitch_deg += (target_pitch - self.pitch_deg) * step
        self.roll_deg += (target_roll - self.roll_deg) * step

    def _move(self, dt: float) -> None:
        yaw = math.radians(self.yaw_deg)
        sin_y = math.sin(yaw)
        cos_y = math.cos(yaw)
        x, y, z = self.position
        forward_x = sin_y * self.speed
        forward_z = cos_y * self.speed
        # Sag vektor = (cos yaw, 0, -sin yaw); yana kayma bu yonde eklenir.
        lateral_x = cos_y * self.lateral_speed
        lateral_z = -sin_y * self.lateral_speed
        self.position = (
            x + (forward_x + lateral_x) * dt,
            y,
            z + (forward_z + lateral_z) * dt,
        )

    def _resolve_collisions(self, colliders) -> bool:
        resolver = getattr(colliders, "resolve_circle", None)
        if resolver is None:
            return False
        yaw = math.radians(self.yaw_deg)
        sin_y = math.sin(yaw)
        cos_y = math.cos(yaw)
        x, y, z = self.position
        collided = False
        push_x = 0.0
        push_z = 0.0
        pre_speed = abs(self.speed)
        for local_x, local_z, radius in _COLLIDER_POINTS:
            world_x = x + local_x * cos_y + local_z * sin_y
            world_z = z - local_x * sin_y + local_z * cos_y
            try:
                new_x, new_z = resolver(world_x, world_z, radius, y, COLLIDER_HEIGHT)
            except TypeError:
                new_x, new_z = resolver(world_x, world_z, radius)
            dx = float(new_x) - world_x
            dz = float(new_z) - world_z
            if abs(dx) > 1e-6 or abs(dz) > 1e-6:
                x += dx
                z += dz
                push_x += dx
                push_z += dz
                collided = True
        if collided:
            self.position = (x, y, z)
            # Carpisma siddeti: temas anindaki hiz (hiz kesilmeden once).
            if pre_speed > self._impact_speed:
                self._impact_speed = pre_speed
            push_len = math.hypot(push_x, push_z)
            if push_len > 1e-6:
                self._impact_dir = (push_x / push_len, 0.0, push_z / push_len)
            self.speed *= COLLISION_SPEED_KEEP
            self.lateral_speed *= COLLISION_SPEED_KEEP
            _LOG.debug("arac carpismasi: hiz %.2f m/s", self.speed)
        return collided
