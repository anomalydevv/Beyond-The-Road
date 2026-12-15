"""Saf Python dogrulama: `python -m GameCore.drive_selftest`.

Kapsam:
- DriveControl: atesleme (I), otomatik vites (1 -> 2), gaz/fren, durup S
  basili tutunca geri vites (R), R'deyken gazla tekrar 1. vites.
- CarParts.detach_on_crash: carpisma siddetine gore parca kopma esikleri ve
  kopan parcalarin serbest fizik govdesine donmesi.
- Cam/ayna/simmetri: cam GLB dosyalari ve saydam parca tanimlari mevcut.
"""

from __future__ import annotations

import math
from pathlib import Path
from types import SimpleNamespace

from AnomalyEngine.physics import AABB, RigidBody

from GameCore.car_parts import CarParts, _build_part_specs
from GameCore.drive_control import DriveControl
from GameCore.vehicle import Vehicle

_ROOT = Path(__file__).resolve().parents[1]


def _near(a: float, b: float, eps: float = 1e-5) -> bool:
    return abs(float(a) - float(b)) <= eps


class _StubCarParts:
    def __init__(self, origin=(0.0, 0.0, 0.0), yaw_deg=0.0) -> None:
        self._origin = tuple(float(v) for v in origin)
        self._yaw_deg = float(yaw_deg)
        self.poses = []

    def set_pose(self, position, yaw_deg, pitch_deg=0.0, roll_deg=0.0) -> None:
        self._origin = tuple(float(v) for v in position)
        self._yaw_deg = float(yaw_deg)
        self.poses.append((self._origin, self._yaw_deg))

    def update_wheels(self, dt, speed, steer) -> None:
        pass

    def fuel_cap_position(self):
        return (0.0, 1.0, 0.0)

    def update_hinges(self, dt) -> None:
        pass


def test_drive_control_auto_gears() -> None:
    parts = _StubCarParts()
    vehicle = Vehicle("test", parts, level=20.0)
    control = DriveControl()
    dt = 1.0 / 60.0

    assert not vehicle.engine.running
    control.update(dt, vehicle, False, False, 0.0, False, ignition=True)
    assert vehicle.engine.running, "I ile motor calismali"

    start = vehicle.physics.position
    for _ in range(180):
        control.update(dt, vehicle, True, False, 0.0, False)
    moved = math.hypot(
        vehicle.physics.position[0] - start[0],
        vehicle.physics.position[2] - start[2],
    )
    assert moved > 5.0, moved
    assert vehicle.gearbox.gear >= 2, vehicle.gearbox.gear
    assert vehicle.physics.speed > 5.0, vehicle.physics.speed
    forward_speed = vehicle.physics.speed

    # Frenle dur, S basili tut -> geri vites.
    for _ in range(240):
        control.update(dt, vehicle, False, True, 0.0, False)
    assert vehicle.gearbox.gear == -1, vehicle.gearbox.gear
    reverse_start = vehicle.physics.position
    for _ in range(120):
        control.update(dt, vehicle, False, True, 0.0, False)
    assert vehicle.physics.speed < -1.0, vehicle.physics.speed
    assert vehicle.physics.position[2] < reverse_start[2] - 0.5

    # Geri giderken W basili tut -> fren yapip 1. vitese doner.
    for _ in range(180):
        control.update(dt, vehicle, True, False, 0.0, False)
    assert vehicle.gearbox.gear >= 1, vehicle.gearbox.gear
    assert vehicle.physics.speed > 0.3, vehicle.physics.speed
    assert control.display(vehicle)["speed_kmh"] > 1.0

    # I tekrar bas -> motor kapanir.
    control.update(dt, vehicle, False, False, 0.0, False, ignition=True)
    assert not vehicle.engine.running
    print(
        "  surus: ileri %.2f m/s (%s), geri %.2f m/s, otomatik vitesler gecti"
        % (forward_speed, vehicle.gearbox.display()["gear"], vehicle.physics.speed)
    )


def _crash_car() -> CarParts:
    car = CarParts(None, origin=(0.0, 0.0, 0.0), yaw_deg=0.0)
    items = {}
    for part_id in ("windshield", "hood", "bumper", "engine", "seat", "steering_wheel"):
        position = (0.0, 1.0, 1.0)
        body = RigidBody(AABB.from_center(position, (0.2, 0.2, 0.2)), mass=5.0)
        body.active = False
        items[part_id] = SimpleNamespace(
            attach={"position": position, "orientation": (0.0, 0.0, 0.0, 1.0)},
            attached=True,
            body=body,
        )
    car._items = items
    return car


def test_crash_detach() -> None:
    car = _crash_car()
    # 12 km/h yavas carpisma: sadece camlar (esik 9) kopar.
    detached = car.detach_on_crash(12.0 / 3.6, forward=(1.0, 0.0, 0.0), right=(0.0, 0.0, -1.0))
    assert detached == ["windshield"], detached
    assert car.item("windshield").attached is False
    assert car.item("windshield").body.active is True
    wind = car.item("windshield").body
    assert wind.velocity[0] > 1.0 and wind.velocity[1] > 0.5, wind.velocity
    assert car.item("hood").attached is True
    assert car.item("engine").attached is True

    # 25 km/h: kaput + tampon da kopar, motor/sasi parcalari kalir.
    detached = car.detach_on_crash(25.0 / 3.6, forward=(1.0, 0.0, 0.0), right=(0.0, 0.0, -1.0))
    assert "hood" in detached and "bumper" in detached, detached
    assert car.item("windshield").attached is False, "zaten kopan cam tekrar kopmaz"
    assert "engine" not in detached and "seat" not in detached

    # 60 km/h: motor ve koltuk da dahil her sey kopar.
    detached = car.detach_on_crash(60.0 / 3.6, forward=(0.0, 0.0, 1.0), right=(1.0, 0.0, 0.0))
    assert "engine" in detached and "seat" in detached and "steering_wheel" in detached
    assert not car.attached_ids()
    print("  dagilma: 12/25/60 km/h esiklerinde parcalar dogru koptu")


def test_glass_and_interior_specs() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    for part_id in ("windshield", "rear_glass", "door_left", "door_right"):
        spec = specs[part_id]
        assert spec.glass_model_path, part_id
        path = _ROOT / spec.glass_model_path
        assert path.exists(), str(path)
        assert path.stat().st_size > 1000, str(path)
    # Simetri: sol/sag kapi camlari ve koltuk esikleri ayni.
    assert specs["door_left"].fragility == specs["door_right"].fragility
    assert specs["seat"].fragility == specs["seat_passenger"].fragility
    # Tekerlek/sasi parcalarinin cam parcası yok.
    assert not specs["bumper"].glass_model_path
    car = CarParts(None)
    assert car._fragility["engine"] > car._fragility["windshield"]
    print("  cam/simmetri: 4 saydam cam GLB'si + esik tablosu tutarli")


def main() -> None:
    tests = (
        test_drive_control_auto_gears,
        test_crash_detach,
        test_glass_and_interior_specs,
    )
    failures = 0
    for test in tests:
        try:
            test()
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print("[FAIL] %s: %s" % (test.__name__, exc))
        else:
            print("[PASS] %s" % test.__name__)
    if failures:
        print("%d TEST BASARISIZ" % failures)
        raise SystemExit(1)
    print("TUM TESTLER GECTI (%d)" % len(tests))


if __name__ == "__main__":
    main()
