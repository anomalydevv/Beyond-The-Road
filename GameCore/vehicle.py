"""Arac veri sahibi: `CarParts` govdesi + araca ozel yakit sistemi.

Coklu arac icin tek sozlesme noktasidir; sahne (Dalga C) yalnizca bu sinifi
kullanarak guncelleme, cizim ve depo hedefleme yapar. Saf Python'dur; raylib
kullanmaz ve `CarParts` stub ile test edilebilir.

HUD kurali (v4): yakit bari sabit degil; yalnizca depo kapagina bakinca
(`Vehicle.aimed`) o aracin bari gosterilir.
"""

from __future__ import annotations

import math
from typing import Iterable, Optional, Sequence

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import clamp, dot, length, mul, normalize, sub

from GameCore.car_physics import CarPhysics
from GameCore.engine_sim import EngineSim
from GameCore.gearbox import ManualGearbox
from GameCore.interact.fuel import FuelSystem

_LOG = LogManager.get()

#: HUD hedefleme: depo kapagina en fazla bu mesafe (metre).
AIM_MAX_DISTANCE = 4.0
#: HUD hedefleme: bakis yonune en fazla ~10 derece sapma (cos(10) ~ 0.985).
AIM_MIN_DOT = 0.985

#: Sase collider yaklasimi: govde 4.4 x 1.7 m, origin'e gore y 0.2..1.6.
CHASSIS_HALF_LENGTH = 2.2
CHASSIS_HALF_WIDTH = 0.85
CHASSIS_MIN_Y = 0.2
CHASSIS_MAX_Y = 1.6


class Vehicle:
    """Tek bir arabanin veri sahibi.

    `car_parts` yuklenmis bir `CarParts` (ya da ayni arayuzu taklit eden bir
    stub) olmalidir; yakit deposu bu araca aittir ve varsayilan 2.5 L ile baslar.
    """

    def __init__(self, vehicle_id: str, car_parts, level: float = 2.5) -> None:
        self.id = str(vehicle_id)
        self.car_parts = car_parts
        self.fuel = FuelSystem(car_parts, level=level)
        self.engine = EngineSim()
        self.gearbox = ManualGearbox()
        position, yaw_deg = self._car_pose(car_parts)
        self.physics = CarPhysics(position=position, yaw_deg=yaw_deg)
        self.set_parts_from_car_parts(car_parts)
        _LOG.info(
            "Vehicle hazir: %s (depo %.2f L, motor %s)",
            self.id,
            self.fuel.level,
            "VAR" if self.engine.has_engine else "YOK",
        )

    # -- konum -------------------------------------------------------------

    @staticmethod
    def _car_pose(car_parts):
        """CarParts/stub guncel origin + yaw degerlerini okur."""
        origin = getattr(car_parts, "origin", None)
        if origin is None:
            origin = getattr(car_parts, "_origin", (0.0, 0.0, 0.0))
        yaw_deg = getattr(car_parts, "yaw_deg", None)
        if yaw_deg is None:
            yaw_deg = getattr(car_parts, "_yaw_deg", 0.0)
        return (
            (float(origin[0]), float(origin[1]), float(origin[2])),
            float(yaw_deg),
        )

    def tank_position(self) -> Optional[tuple]:
        """Depo kapaginin world konumu (parca yoksa None)."""
        if self.car_parts is None:
            return None
        return self.car_parts.fuel_cap_position()

    # -- carpisma ----------------------------------------------------------

    def chassis_collider(self) -> tuple:
        """Arac govdesinin yaw'li AABB'si (dunya uzayi).

        `CarParts` public origin/yaw erisimi sunmuyor; `_origin`/`_yaw_deg`
        alanlari savunmali okunur, bulunamazsa (0, 0, 0) kokeni ve 0 derece
        varsayilir. Govde ~4.4 x 1.7 m, origin'e gore y 0.2..1.6 kabul
        edilir; karakter itmesi yalnizca XZ kullandigi icin asil onemli
        olan yatay kapsayicidir.
        """
        origin, yaw_deg = self._car_pose(self.car_parts)

        origin_x = float(origin[0])
        origin_y = float(origin[1])
        origin_z = float(origin[2])
        angle = math.radians(float(yaw_deg))
        cos_a = abs(math.cos(angle))
        sin_a = abs(math.sin(angle))
        extent_x = cos_a * CHASSIS_HALF_WIDTH + sin_a * CHASSIS_HALF_LENGTH
        extent_z = sin_a * CHASSIS_HALF_WIDTH + cos_a * CHASSIS_HALF_LENGTH
        return (
            (
                origin_x - extent_x,
                origin_y + CHASSIS_MIN_Y,
                origin_z - extent_z,
            ),
            (
                origin_x + extent_x,
                origin_y + CHASSIS_MAX_Y,
                origin_z + extent_z,
            ),
        )

    # -- kare guncellemesi -------------------------------------------------

    def update(self, dt: float, ray_hit, lmb_down: bool, lmb_pressed: bool) -> None:
        """Yakit/kapak etkilesimini ve mentese yaylarini ilerletir."""
        self.fuel.update(dt, ray_hit, lmb_down, lmb_pressed)
        if self.car_parts is not None:
            self.car_parts.update_hinges(dt)

    def update_drive(
        self,
        dt: float,
        throttle: float,
        brake: float = 0.0,
        steer: float = 0.0,
        handbrake: bool = False,
        ground_height=0.0,
        colliders=None,
    ) -> None:
        """Surus karesi: motor + vites/fizik + parca pozu + teker animasyonu.

        Vites guncellemesini `CarPhysics.update` yapar; motor/yakit burada
        ilerler. `ground_height` callable(x,z) ya da sabit yukseklik olabilir.
        """
        step = clamp(float(dt), 0.0, 0.05)
        throttle_c = clamp(float(throttle), 0.0, 1.0)
        brake_c = clamp(float(brake), 0.0, 1.0)
        steer_c = clamp(float(steer), -1.0, 1.0)
        self.set_parts_from_car_parts(self.car_parts)
        self.engine.update(step, throttle_c, throttle_c, self.fuel.level)
        if self.engine.running and self.engine.fuel_use > 0.0:
            self.fuel.consume(self.engine.fuel_use * step)
        self.physics.update(
            dt,
            throttle_c,
            brake_c,
            steer_c,
            handbrake,
            self.gearbox,
            self.engine,
            ground_height,
            colliders,
        )
        self._handle_crash()
        self.physics.apply_to_car_parts(self.car_parts)
        if self.car_parts is not None and hasattr(self.car_parts, "update_wheels"):
            self.car_parts.update_wheels(
                max(0.0, float(dt)), self.physics.speed, self.physics.steer
            )
        if self.car_parts is not None and hasattr(self.car_parts, "update_hinges"):
            self.car_parts.update_hinges(step)
        if self.car_parts is not None and hasattr(self.car_parts, "set_dashboard"):
            self.car_parts.set_dashboard(self.physics.speed, self.engine.rpm)

    def _handle_crash(self) -> None:
        """Carpisma siddetine gore zayif parcalari koparir (dagilma mekanigi)."""
        impact = self.physics.consume_impact()
        if impact <= 0.0 or self.car_parts is None:
            return
        detacher = getattr(self.car_parts, "detach_on_crash", None)
        if not callable(detacher):
            return
        velocity = self.physics.velocity_vector()
        speed = math.sqrt(
            velocity[0] * velocity[0] + velocity[2] * velocity[2]
        )
        if speed > 1e-4:
            forward = (velocity[0] / speed, 0.0, velocity[2] / speed)
        else:
            forward = self.physics.forward_vector()
        right = self.physics.right_vector()
        detached = detacher(impact, forward, right)
        if detached:
            self.set_parts_from_car_parts(self.car_parts)

    def reset_drive(self, position, yaw_deg: float) -> None:
        """Araci verilen konum/yaw'a tasir; hiz ve direksiyonu sifirlar."""
        self.physics.reset(position, yaw_deg)
        self.physics.apply_to_car_parts(self.car_parts)
        if self.car_parts is not None and hasattr(self.car_parts, "update_wheels"):
            self.car_parts.update_wheels(0.0, 0.0, 0.0)
        if self.car_parts is not None and hasattr(self.car_parts, "set_dashboard"):
            self.car_parts.set_dashboard(0.0, 0.0)

    def draw(self, camera) -> None:
        if self.car_parts is not None:
            self.car_parts.draw(camera)

    # -- motor / vites -----------------------------------------------------

    def set_parts_from_car_parts(self, car_parts=None) -> None:
        """Takili parcalara gore motorun `has_*` durumunu gunceller.

        `car_parts.item(part_id).attached` okunur. Eski/stub govdelerde
        `item` metodu yoksa varsayilanlar (hepsi takili) korunur.
        """
        parts = self.car_parts if car_parts is None else car_parts
        getter = getattr(parts, "item", None)
        if getter is None:
            return

        def installed(part_id: str) -> bool:
            item = getter(part_id)
            if item is None:
                return False
            return bool(getattr(item, "attached", False))

        self.engine.set_parts(
            engine=installed("engine"),
            radiator=installed("radiator"),
            battery=installed("battery"),
            steering=installed("steering_wheel"),
        )

    def start_engine(self) -> bool:
        """Motoru calistirmayi dener (parca durumunu once yeniler)."""
        self.set_parts_from_car_parts(self.car_parts)
        started = self.engine.try_start(self.fuel.level)
        if started:
            _LOG.info("Vehicle %s motoru calisti", self.id)
        else:
            _LOG.info(
                "Vehicle %s motoru calismadi: %s",
                self.id,
                self.engine.start_blocker(),
            )
        return started

    def update_engine(
        self,
        dt: float,
        throttle: float,
        wheel_speed: float,
        load: float,
    ) -> bool:
        """Motor + vitesi ilerletir, yakiti tuketir; motor calisiyor mu doner.

        `wheel_speed` tekerlek yuzey hizidir (m/s); vites kutusu devri bundan
        uretir. `load` 0..1 motor yukudur. Tuketim `fuel.consume` ile depodan
        dusulur; depo bosalirsa motor bir sonraki karede durur.
        """
        step = clamp(float(dt), 0.0, 0.05)
        throttle = clamp(float(throttle), 0.0, 1.0)
        load = clamp(float(load), 0.0, 1.0)
        self.gearbox.update(step, wheel_speed, throttle)
        self.engine.update(step, throttle, load, self.fuel.level)
        if self.engine.running and self.engine.fuel_use > 0.0:
            self.fuel.consume(self.engine.fuel_use * step)
        return self.engine.running

    # -- HUD hedefleme -----------------------------------------------------

    def aim_score(
        self, camera_pos: Sequence[float], forward: Sequence[float]
    ) -> Optional[float]:
        """Depo kapagina mesafe + bakis acisi skoru; bakilmiyorsa None.

        Skor 0..1 araligindadir: kameraya tam orta ve yakin depo daha yuksek
        skor alir. Depo arkada kaliyorsa ya da konum bilinmiyorsa None doner.
        """
        tank = self.tank_position()
        if tank is None:
            return None
        to_tank = sub(tank, camera_pos)
        distance = length(to_tank)
        if distance < 1e-4:
            return None
        direction = mul(to_tank, 1.0 / distance)
        look = normalize(forward)
        facing = dot(direction, look)
        if facing <= 0.0:
            return None
        return facing / (1.0 + distance)

    @staticmethod
    def aimed(
        vehicles: Iterable["Vehicle"],
        camera_pos: Sequence[float],
        forward: Sequence[float],
        max_dist: float = AIM_MAX_DISTANCE,
        min_dot: float = AIM_MIN_DOT,
    ) -> Optional["Vehicle"]:
        """Depoya yakin ve bakis yonunde olan en iyi araci dondurur.

        Kosul: mesafe <= `max_dist` ve bakis dot >= `min_dot` (varsayilan ~10
        derece). Hicbiri saglanmiyorsa None doner; HUD yalnizca bakilan aracin
        yakit barini cizer.
        """
        if vehicles is None:
            return None
        look = normalize(forward)
        limit = float(max_dist)
        threshold = float(min_dot)
        best: Optional["Vehicle"] = None
        best_score = -1.0
        for vehicle in vehicles:
            tank = vehicle.tank_position()
            if tank is None:
                continue
            to_tank = sub(tank, camera_pos)
            distance = length(to_tank)
            if distance < 1e-4 or distance > limit:
                continue
            direction = mul(to_tank, 1.0 / distance)
            if dot(direction, look) < threshold:
                continue
            score = vehicle.aim_score(camera_pos, look)
            if score is None or score <= best_score:
                continue
            best_score = score
            best = vehicle
        return best
