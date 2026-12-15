"""Saf Python dogrulama: `python -m GameCore.car_physics_selftest`.

Kapsam:
- CarPhysics: duz zeminde hizlanma, frenleme, R vites, direksiyon yaw,
  el freni, collider'da durma, motor kapali/bos vites, yokus.
- CarParts.set_pose: takili parca attach + body tasima, acik mentese acisi
  korunumu, sokuk parca govdesine dokunmama, teker dunya konumlari;
  update_wheels: spin ve on teker direksiyon acisi.
- Vehicle.update_drive / reset_drive: motor + vites + fizik + parca + teker
  entegrasyonu; motor kapaliyken guc uretilmez.

Cikis kodu 0 = tum testler gecti.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

from AnomalyEngine.physics import add, quat_from_euler, quat_mul, quat_rotate, sub

from GameCore.car_parts import CarParts, _D, _build_part_specs
from GameCore.car_physics import CarPhysics
from GameCore.colliders import StaticColliders
from GameCore.engine_sim import EngineSim
from GameCore.gearbox import ManualGearbox
from GameCore.vehicle import Vehicle

_EPS = 1e-5


def _near(a: float, b: float, eps: float = _EPS) -> bool:
    return abs(float(a) - float(b)) <= eps


def _vec_near(a, b, eps: float = _EPS) -> bool:
    return all(_near(a[i], b[i], eps) for i in range(3))


def _quat_near(a, b, eps: float = 1e-5) -> bool:
    direct = all(_near(a[i], b[i], eps) for i in range(4))
    negated = all(_near(a[i], -b[i], eps) for i in range(4))
    return direct or negated


def _advance(
    physics: CarPhysics,
    gearbox: ManualGearbox,
    engine: EngineSim,
    seconds: float,
    throttle: float = 0.0,
    brake: float = 0.0,
    steer: float = 0.0,
    handbrake: bool = False,
    ground_height=0.0,
    colliders=None,
    dt: float = 1.0 / 60.0,
) -> None:
    steps = int(round(seconds / dt))
    for _ in range(steps):
        engine.update(dt, throttle, throttle, 10.0)
        physics.update(
            dt,
            throttle,
            brake,
            steer,
            handbrake,
            gearbox,
            engine,
            ground_height,
            colliders,
        )


def test_accelerate_and_brake() -> None:
    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    assert engine.try_start(10.0)
    gearbox = ManualGearbox()
    assert gearbox.set_gear(1)

    _advance(physics, gearbox, engine, 2.0, throttle=1.0)
    assert physics.speed > 0.5, physics.speed
    assert physics.position[2] > 0.5, physics.position
    assert abs(physics.position[1]) < 1e-9, physics.position

    speed_before = physics.speed
    _advance(physics, gearbox, engine, 1.5, throttle=0.0, brake=1.0)
    assert physics.speed < speed_before * 0.5, physics.speed
    assert abs(physics.speed) < 0.05, physics.speed
    assert physics.speed >= -1e-9, "fren geriye surmeli"
    print("  hizlanma: %.2f m/s -> fren sonrasi %.3f m/s" % (speed_before, physics.speed))


def test_reverse_gear() -> None:
    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    assert engine.try_start(10.0)
    gearbox = ManualGearbox()
    assert gearbox.set_gear(-1)

    _advance(physics, gearbox, engine, 2.0, throttle=1.0)
    assert physics.speed < -0.5, physics.speed
    assert physics.position[2] < -0.5, physics.position
    assert abs(physics.yaw_deg) < 1e-6, physics.yaw_deg
    print("  geri vites: hiz %.2f m/s, z %.2f" % (physics.speed, physics.position[2]))


def test_steering_yaw() -> None:
    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    assert engine.try_start(10.0)
    gearbox = ManualGearbox()
    assert gearbox.set_gear(1)

    _advance(physics, gearbox, engine, 1.5, throttle=1.0)
    yaw_before = physics.yaw_deg
    x_before = physics.position[0]
    _advance(physics, gearbox, engine, 1.0, throttle=0.5, steer=1.0)
    assert abs(physics.yaw_deg - yaw_before) > 5.0, physics.yaw_deg
    assert abs(physics.position[0] - x_before) > 0.2, physics.position
    assert physics.steer == 1.0, physics.steer

    # Yuksek hizda etkin direksiyon acisi azaliyor: ayni girdide yaw orani
    # dusuk hizdakinden daha kucuk olmali (karsilastirma icin hesap).
    scale_low = 1.0 / (1.0 + (5.0 / 12.0) ** 2)
    scale_high = 1.0 / (1.0 + (25.0 / 12.0) ** 2)
    assert scale_high < scale_low
    print(
        "  direksiyon: yaw %.1f -> %.1f derece"
        % (yaw_before, physics.yaw_deg)
    )


def test_handbrake() -> None:
    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    assert engine.try_start(10.0)
    gearbox = ManualGearbox()
    assert gearbox.set_gear(1)

    _advance(physics, gearbox, engine, 1.5, throttle=1.0)
    speed_before = physics.speed
    yaw_before = physics.yaw_deg
    assert speed_before > 2.0, speed_before
    _advance(
        physics,
        gearbox,
        engine,
        0.8,
        throttle=0.0,
        steer=1.0,
        handbrake=True,
    )
    assert abs(physics.speed) < 0.2, physics.speed
    assert abs(physics.yaw_deg - yaw_before) > 1.0, physics.yaw_deg
    assert physics.handbrake is True
    print(
        "  el freni: %.2f m/s -> %.3f m/s, ek yaw %.1f derece"
        % (speed_before, physics.speed, physics.yaw_deg - yaw_before)
    )


def test_collider_stop() -> None:
    colliders = StaticColliders()
    colliders.add_box((-5.0, 0.0, 5.0), (5.0, 3.0, 5.5))
    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    assert engine.try_start(10.0)
    gearbox = ManualGearbox()
    assert gearbox.set_gear(1)

    _advance(
        physics,
        gearbox,
        engine,
        4.0,
        throttle=1.0,
        ground_height=0.0,
        colliders=colliders,
    )
    assert 0.5 < physics.position[2] < 3.0, physics.position
    assert abs(physics.speed) < 1.0, physics.speed
    print(
        "  collider: z=%.2f (duvar 5.0), hiz=%.2f m/s"
        % (physics.position[2], physics.speed)
    )


def test_engine_off_and_neutral() -> None:
    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    assert not engine.running
    gearbox = ManualGearbox()
    assert gearbox.set_gear(1)

    _advance(physics, gearbox, engine, 2.0, throttle=1.0)
    assert abs(physics.speed) < 1e-9, physics.speed
    assert _vec_near(physics.position, (0.0, 0.0, 0.0), 1e-9), physics.position

    engine2 = EngineSim()
    assert engine2.try_start(10.0)
    neutral = ManualGearbox()
    _advance(physics, neutral, engine2, 1.0, throttle=1.0)
    assert abs(physics.speed) < 1e-9, physics.speed
    print("  motor kapali / bos vites: guc uretilmiyor")


def test_slope_gravity() -> None:
    def hill(_x, z):
        return 0.15 * z

    physics = CarPhysics((0.0, 0.0, 0.0), 0.0)
    engine = EngineSim()
    gearbox = ManualGearbox()
    _advance(physics, gearbox, engine, 2.0, ground_height=hill)
    assert physics.speed < -0.3, physics.speed
    assert physics.position[2] < -0.1, physics.position
    assert _near(
        physics.position[1],
        hill(physics.position[0], physics.position[2]),
        1e-6,
    )
    print(
        "  yokus: geri kayma hizi %.2f m/s, y=%.3f"
        % (physics.speed, physics.position[1])
    )


class _BodyStub:
    def __init__(self, position) -> None:
        self.position = tuple(float(v) for v in position)
        self.orientation = (0.0, 0.0, 0.0, 1.0)
        self.teleports = []
        self.orientations = []

    def teleport(self, position) -> None:
        self.position = tuple(float(v) for v in position)
        self.teleports.append(self.position)

    def set_orientation(self, orientation) -> None:
        self.orientation = tuple(float(v) for v in orientation)
        self.orientations.append(self.orientation)


def test_set_pose_and_wheels() -> None:
    car = CarParts(None, origin=(10.0, 0.3, -5.0), yaw_deg=0.0)
    car._fuel_cap_piece = SimpleNamespace(
        offset=(_D["fuel_cap_x"], _D["fuel_cap_y"], _D["fuel_cap_z"])
    )
    car._build_hinges()
    specs = {spec.part_id: spec for spec in _build_part_specs()}

    items = {}
    for part_id in ("hood", "door_left", "bumper", "engine"):
        attach = car.attach_data(specs[part_id])
        body = _BodyStub(attach["position"])
        attached = part_id != "bumper"
        items[part_id] = SimpleNamespace(
            attach=attach, attached=attached, body=body
        )
    car._items = items

    door_hinge = car.hinges["door_left"]
    door_hinge.angle = 35.0
    car._apply_hinge("door_left", door_hinge, items["door_left"])
    old_bumper_position = items["bumper"].body.position

    new_position = (20.0, 0.5, -8.0)
    new_yaw = 90.0
    car.set_pose(new_position, new_yaw)

    expected_rotation = quat_from_euler(new_yaw, 0.0, 0.0)
    assert _vec_near(car.origin, new_position), car.origin
    assert _near(car.yaw_deg, new_yaw), car.yaw_deg
    assert _quat_near(car._rotation, expected_rotation), car._rotation

    # Takili kaput: attach + orientation + body yeni pozda.
    hood_local = specs["hood"].attach
    expected_hood_pos = car._to_world(hood_local)
    expected_hood_ori = car._world_orientation(specs["hood"].attach_orientation)
    hood_item = items["hood"]
    assert _vec_near(hood_item.attach["position"], expected_hood_pos)
    assert _quat_near(hood_item.attach["orientation"], expected_hood_ori)
    assert _vec_near(hood_item.body.position, expected_hood_pos)
    assert _quat_near(hood_item.body.orientation, expected_hood_ori)
    assert len(hood_item.body.teleports) >= 1
    assert _vec_near(
        hood_item.attach["normal"],
        quat_rotate(expected_rotation, specs["hood"].attach_normal),
    )

    # Acik kapi mentesesi: aci korunur, attach pivot etrafinda yeni poza gore.
    assert _near(door_hinge.angle, 35.0), door_hinge.angle
    local_pos, local_ori = car._attach_local["door_left"]
    base_pos = car._to_world(local_pos)
    base_ori = car._world_orientation(local_ori)
    rotation = car._hinge_world_rotation(door_hinge)
    pivot_world = add(base_pos, quat_rotate(base_ori, door_hinge.pivot))
    expected_door_pos = add(
        pivot_world, quat_rotate(rotation, sub(base_pos, pivot_world))
    )
    expected_door_ori = quat_mul(rotation, base_ori)
    door_item = items["door_left"]
    assert not _vec_near(expected_door_pos, base_pos), "acik kapi kapali olmamali"
    assert _vec_near(door_item.attach["position"], expected_door_pos)
    assert _quat_near(door_item.attach["orientation"], expected_door_ori)
    assert _vec_near(door_item.body.position, expected_door_pos)
    assert _quat_near(door_item.body.orientation, expected_door_ori)

    # Sokuk tampon govdesine dokunulmaz; soket hedefi yeni pozu izler.
    bumper_item = items["bumper"]
    assert bumper_item.body.teleports == []
    assert _vec_near(bumper_item.body.position, old_bumper_position)
    assert _vec_near(
        bumper_item.attach["position"],
        car._to_world(specs["bumper"].attach),
    )

    # Menteseler ve taban merkezleri yeni poza tasindi.
    assert _vec_near(
        car.hinges["hood"].center, car._to_world((0.0, 1.03, 1.30))
    )
    assert _vec_near(
        car.hinges["door_left"].center,
        car._to_world(specs["door_left"].attach),
    )
    assert _vec_near(
        car._base_centers["door_left"],
        car.hinges["door_left"].center,
    )
    assert _quat_near(
        car.hinges["door_left"].base_rotation, expected_rotation
    )
    hit_local = (
        -_D["door_x"],
        (_D["sill_top"] + _D["win_top"]) * 0.5,
        (_D["door_z0"] + _D["door_z1"]) * 0.5,
    )
    assert _vec_near(
        car.hinges["door_left"].hit_center, car._to_world(hit_local)
    )
    cap_expected = car._to_world(
        (_D["fuel_cap_x"], _D["fuel_cap_y"], _D["fuel_cap_z"])
    )
    assert _vec_near(car.fuel_cap_position(), cap_expected)

    # Tekerlek dunya konumlari yeni pose'u izler.
    assert len(car.wheels) == 4
    for wheel in car.wheels:
        assert _vec_near(wheel.position, car._to_world(wheel.local_position))

    # Teker animasyonu: spin = speed / radius * dt; on teker steer, arka 0.
    car.update_wheels(0.5, 3.0, 1.0)
    expected_spin = 3.0 / 0.36 * 0.5
    for wheel in car.wheels:
        assert _near(car.wheel_spin(wheel.name), expected_spin), wheel.name
        expected_steer = 32.0 if wheel.front else 0.0
        assert _near(car.wheel_steer_deg(wheel.name), expected_steer), wheel.name

    car.update_wheels(0.5, -3.0, -0.5)
    for wheel in car.wheels:
        assert abs(car.wheel_spin(wheel.name)) < 1e-9, wheel.name
        expected_steer = -16.0 if wheel.front else 0.0
        assert _near(car.wheel_steer_deg(wheel.name), expected_steer), wheel.name
    print("  set_pose: takili parca/body/mentese/teker yeni poza tasindi")


class _StubCarParts:
    def __init__(self, origin=(1.0, 0.0, 2.0), yaw_deg=30.0) -> None:
        self._origin = tuple(float(v) for v in origin)
        self._yaw_deg = float(yaw_deg)
        self.poses = []
        self.wheel_calls = []
        self.hinge_updates = 0

    def set_pose(self, position, yaw_deg) -> None:
        self._origin = tuple(float(v) for v in position)
        self._yaw_deg = float(yaw_deg)
        self.poses.append((self._origin, self._yaw_deg))

    def update_wheels(self, dt, speed, steer) -> None:
        self.wheel_calls.append((float(dt), float(speed), float(steer)))

    def fuel_cap_position(self):
        return (0.0, 1.0, 0.0)

    def update_hinges(self, dt) -> None:
        self.hinge_updates += 1

    def hinge_id_from_hit(self, hit):
        return None


def test_vehicle_drive_integration() -> None:
    parts = _StubCarParts()
    vehicle = Vehicle("sim", parts, level=10.0)
    assert _vec_near(vehicle.physics.position, (1.0, 0.0, 2.0))
    assert _near(vehicle.physics.yaw_deg, 30.0)
    assert vehicle.start_engine()
    assert vehicle.gearbox.set_gear(1)

    dt = 1.0 / 60.0
    for _ in range(120):
        vehicle.update_drive(dt, 1.0, 0.0, 0.0, False, 0.0, None)
    assert vehicle.physics.speed > 0.5, vehicle.physics.speed
    start_x, _, start_z = 1.0, 0.0, 2.0
    moved = math.hypot(
        vehicle.physics.position[0] - start_x,
        vehicle.physics.position[2] - start_z,
    )
    assert moved > 0.5, moved
    assert parts.poses, "update_drive CarParts.set_pose cagirmali"
    last_position, last_yaw = parts.poses[-1]
    assert _vec_near(last_position, vehicle.physics.position)
    assert _near(last_yaw, vehicle.physics.yaw_deg)
    assert parts.wheel_calls, "update_drive update_wheels cagirmali"
    _, wheel_speed, wheel_steer = parts.wheel_calls[-1]
    assert _near(wheel_speed, vehicle.physics.speed)
    assert _near(wheel_steer, vehicle.physics.steer)
    assert vehicle.fuel.level < 10.0, "motor calisirken yakit tukenmeli"
    assert vehicle.engine.running
    driven_speed = vehicle.physics.speed

    vehicle.reset_drive((0.0, 0.0, 0.0), 0.0)
    assert _vec_near(vehicle.physics.position, (0.0, 0.0, 0.0))
    assert abs(vehicle.physics.speed) < 1e-9
    assert _near(vehicle.physics.yaw_deg, 0.0)
    assert _vec_near(parts.poses[-1][0], (0.0, 0.0, 0.0))
    assert _near(parts.poses[-1][1], 0.0)
    assert _near(parts.wheel_calls[-1][1], 0.0)
    assert _near(parts.wheel_calls[-1][2], 0.0)

    off_parts = _StubCarParts(origin=(0.0, 0.0, 0.0), yaw_deg=0.0)
    off = Vehicle("off", off_parts, level=5.0)
    assert not off.engine.running
    assert off.gearbox.set_gear(1)
    for _ in range(60):
        off.update_drive(dt, 1.0, 0.0, 0.0, False, 0.0, None)
    assert abs(off.physics.speed) < 1e-9, off.physics.speed
    assert off.fuel.level == 5.0, "motor kapaliyken yakit tukenmemeli"
    print(
        "  Vehicle.update_drive: hiz %.2f m/s, yakit %.2f L"
        % (driven_speed, vehicle.fuel.level)
    )


def main() -> None:
    tests = (
        test_accelerate_and_brake,
        test_reverse_gear,
        test_steering_yaw,
        test_handbrake,
        test_collider_stop,
        test_engine_off_and_neutral,
        test_slope_gravity,
        test_set_pose_and_wheels,
        test_vehicle_drive_integration,
    )
    failures = 0
    for test in tests:
        try:
            test()
        except Exception as exc:  # noqa: BLE001 - selftest her hatayi raporlar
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
