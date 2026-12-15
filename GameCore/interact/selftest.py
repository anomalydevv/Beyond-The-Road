"""Saf Python dogrulama: `python -m GameCore.interact.selftest`.

raylib gerektirmez; CarParts import edilmez. Sahte govde (yalnizca mentese ve
yakit arayuzu) kullanilir. Cikis kodu 0 = tum testler gecti.
"""

from __future__ import annotations

from AnomalyEngine.physics import cross, distance, normalize, sub

from .dragger import Dragger, project_drag
from .fuel import FuelSystem
from .hinge import HingedPart, ray_hit_point
from .provider import CompositeHingeProvider


class _FakeCarParts:
    """CarParts'in yalnizca etkilesim arayuzunu taklit eden sahte govde."""

    def __init__(self) -> None:
        self.hinges = {
            "door_left": HingedPart(
                axis="y",
                pivot=(0.0, 0.0, 0.695),
                min_angle=0.0,
                max_angle=80.0,
                sign=1.0,
                stiffness=68.0,
                damping=0.9,
                part_id="door_left",
                center=(-0.95, 0.895, -10.055),
                half_extents=(0.07, 0.225, 0.695),
            ),
            "door_right": HingedPart(
                axis="y",
                pivot=(0.0, 0.0, 0.695),
                min_angle=0.0,
                max_angle=80.0,
                sign=-1.0,
                stiffness=68.0,
                damping=0.9,
                part_id="door_right",
                center=(0.95, 0.895, -10.055),
                half_extents=(0.07, 0.225, 0.695),
            ),
            "hood": HingedPart(
                axis="x",
                pivot=(0.0, 0.0, -0.63),
                min_angle=0.0,
                max_angle=65.0,
                sign=-1.0,
                stiffness=60.0,
                damping=0.9,
                part_id="hood",
                center=(0.0, 1.03, -8.7),
                half_extents=(0.77, 0.08, 0.63),
            ),
            "fuel_cap": HingedPart(
                axis="y",
                pivot=(0.0, 0.0, 0.14),
                min_angle=0.0,
                max_angle=70.0,
                sign=-1.0,
                stiffness=120.0,
                damping=1.0,
                part_id="fuel_cap",
                center=(1.0, 0.90, -11.35),
                half_extents=(0.03, 0.16, 0.16),
                draggable=False,
            ),
        }

    def hinge(self, part_id):
        return self.hinges.get(part_id)

    def set_hinge_angle(self, part_id, angle) -> bool:
        hinge = self.hinges.get(part_id)
        if hinge is None:
            return False
        hinge.set_target(angle)
        return True

    def hinge_from_hit(self, hit):
        point = ray_hit_point(hit)
        if point is None:
            return None
        best = None
        best_distance = float("inf")
        for hinge in self.hinges.values():
            if not hinge.contains_point(point):
                continue
            current = distance(point, hinge.world_pivot())
            if current < best_distance:
                best_distance = current
                best = hinge
        return best

    def hinge_id_from_hit(self, hit):
        hinge = self.hinge_from_hit(hit)
        return None if hinge is None else hinge.part_id

    def fuel_cap_position(self):
        return (1.0, 0.90, -11.35)


class _PlainProvider:
    """Yalnizca `.hinges` tasiyan saglayici (metotsuz tarama testi)."""

    def __init__(self, hinges) -> None:
        self.hinges = hinges


def _run(hinge: HingedPart, seconds: float, rate: float = 240.0) -> None:
    for _ in range(int(round(seconds * rate))):
        hinge.update(1.0 / rate)


def _hit(point):
    return {
        "hit": True,
        "distance": 1.0,
        "point": point,
        "normal": (1.0, 0.0, 0.0),
    }


def test_spring_convergence() -> None:
    hinge = HingedPart(axis="y", max_angle=80.0, stiffness=70.0, damping=1.0)
    hinge.set_target(60.0)
    hinge.update(1.0 / 60.0)
    assert 0.0 < hinge.angle < 60.0, "yay hedefe aninda gitmemeli (TLD gecikmesi)"
    _run(hinge, 2.0)
    assert abs(hinge.angle - 60.0) < 0.5, hinge.angle

    hinge.release()
    _run(hinge, 2.5)
    assert abs(hinge.angle - 60.0) < 0.5, "birakinca aci korunmali (kendi kendine kapanmaz)"
    hinge.apply_external_impulse(-120.0)
    _run(hinge, 1.0)
    assert hinge.angle < 59.0, "dis kuvvet kapatiyor olmali"
    hinge.apply_external(-500.0)
    assert abs(hinge.angle + 4.0) < 1e-6, hinge.angle
    hinge.apply_external(500.0)
    assert abs(hinge.angle - 84.0) < 1e-6, hinge.angle
    print("[ok] mentese hedefe yakinsiyor, birakinca acik kaliyor, dis kuvvetle kapaniyor")


def test_soft_clamp() -> None:
    hinge = HingedPart(axis="y", max_angle=80.0)
    hinge.drag(500.0)
    assert abs(hinge.target - 84.0) < 1e-6, hinge.target
    _run(hinge, 2.0)
    assert hinge.angle <= 84.0001, hinge.angle

    hinge.drag(-1000.0)
    assert abs(hinge.target + 4.0) < 1e-6, hinge.target
    _run(hinge, 2.0)
    assert hinge.angle >= -4.0001, hinge.angle
    print("[ok] aci sinirlarinda yumusak kelepce ve direnc calisiyor")


def test_projection() -> None:
    car = _FakeCarParts()
    door = car.hinge("door_left")
    grab = door.center
    camera = (-3.0, 1.6, -7.0)
    forward = normalize(sub(grab, camera))
    right = normalize(cross(forward, (0.0, 1.0, 0.0)))
    pull_back = project_drag((0.0, 40.0), forward, right, door, grab)
    push = project_drag((0.0, -40.0), forward, right, door, grab)
    assert pull_back > 0.5, pull_back
    assert push < -0.5, push

    right_door = car.hinge("door_right")
    grab_right = right_door.center
    camera_right = (3.0, 1.6, -7.0)
    forward_right = normalize(sub(grab_right, camera_right))
    side = normalize(cross(forward_right, (0.0, 1.0, 0.0)))
    right_pull = project_drag(
        (0.0, 40.0), forward_right, side, right_door, grab_right
    )
    assert right_pull > 0.5, right_pull

    hood = car.hinge("hood")
    grab_hood = hood.center
    camera_hood = (0.0, 1.35, -5.5)
    forward_hood = normalize(sub(grab_hood, camera_hood))
    side_hood = normalize(cross(forward_hood, (0.0, 1.0, 0.0)))
    hood_up = project_drag(
        (0.0, -40.0), forward_hood, side_hood, hood, grab_hood
    )
    hood_down = project_drag(
        (0.0, 40.0), forward_hood, side_hood, hood, grab_hood
    )
    assert hood_up > 0.5, hood_up
    assert hood_down < -0.5, hood_down
    print("[ok] fare deltasi kapi/kaput eksenine dogru projekte ediliyor")


def test_hinge_hit() -> None:
    hinge = HingedPart(
        axis="y",
        pivot=(0.0, 0.0, 0.5),
        max_angle=80.0,
        center=(0.0, 0.0, 0.0),
        half_extents=(0.1, 0.2, 0.5),
    )
    assert hinge.contains_point((0.0, 0.0, 0.0))
    assert not hinge.contains_point((0.0, 0.0, -0.9))
    hinge.angle = 80.0
    assert hinge.contains_point((-0.4924, 0.0, 0.4132), margin=0.02), (
        "acik kapinin donmus kutusu eslesmeli"
    )

    car = _FakeCarParts()
    cap_hit = _hit(car.fuel_cap_position())
    assert car.hinge_id_from_hit(cap_hit) == "fuel_cap"
    assert car.hinge_id_from_hit(_hit((5.0, 5.0, 5.0))) is None
    print("[ok] ray isabeti menteseye (kapali/acik) eslesiyor")


def test_cap_toggle() -> None:
    car = _FakeCarParts()
    fuel = FuelSystem(car)
    cap_hit = _hit(car.fuel_cap_position())
    assert not fuel.cap_open
    fuel.update(1.0 / 60.0, cap_hit, lmb_down=False, lmb_pressed=True)
    assert fuel.cap_open
    assert abs(car.hinge("fuel_cap").target - 70.0) < 1e-6
    fuel.update(1.0 / 60.0, cap_hit, lmb_down=False, lmb_pressed=True)
    assert not fuel.cap_open
    assert abs(car.hinge("fuel_cap").target) < 1e-6
    print("[ok] depo kapagi sol tik ile acilip kapaniyor")


def test_fuel_transfer() -> None:
    car = _FakeCarParts()
    fuel = FuelSystem(car, level=10.0, can_level=10.0)
    cap_hit = _hit(car.fuel_cap_position())
    fuel.update(1.0 / 60.0, cap_hit, False, True)
    assert fuel.cap_open

    for _ in range(120):
        fuel.update(1.0 / 60.0, cap_hit, True, False)
    assert abs(fuel.level - 18.0) < 0.05, fuel.level
    assert abs(fuel.can_level - 2.0) < 0.05, fuel.can_level

    for _ in range(60):
        fuel.update(1.0 / 60.0, cap_hit, True, False)
    assert abs(fuel.level - 20.0) < 0.05, fuel.level
    assert fuel.can_level <= 1e-6, fuel.can_level

    for _ in range(60):
        fuel.update(1.0 / 60.0, cap_hit, True, False)
    assert abs(fuel.level - 20.0) < 1e-6, "bidon bosken aktarim durmali"

    fuel.update(1.0 / 60.0, cap_hit, False, True)
    assert not fuel.cap_open
    for _ in range(60):
        fuel.update(1.0 / 60.0, cap_hit, True, False)
    assert abs(fuel.level - 20.0) < 1e-6, "kapak kapaliyken aktarim olmamali"

    tank = FuelSystem(_FakeCarParts(), level=39.0, can_level=10.0)
    tank_hit = _hit((1.0, 0.90, -11.35))
    tank.update(1.0 / 60.0, tank_hit, False, True)
    for _ in range(60):
        tank.update(1.0 / 60.0, tank_hit, True, False)
    assert abs(tank.level - 40.0) < 1e-6, "depo 40 L'de durmali"
    assert abs(tank.can_level - 9.0) < 0.05, tank.can_level

    state = tank.display_state()
    assert set(state) == {"litre", "kapasite", "kapak_acik", "bidon_litre"}
    print("[ok] yakit aktarimi hizi/limitleri ve display_state dogru")


def test_can_distance() -> None:
    car = _FakeCarParts()
    fuel = FuelSystem(car, level=5.0, can_level=10.0)
    cap = car.fuel_cap_position()
    fuel.update(1.0 / 60.0, _hit(cap), False, True)
    assert fuel.cap_open

    far_hit = _hit((cap[0], cap[1], cap[2] - 5.0))
    for _ in range(60):
        fuel.update(1.0 / 60.0, far_hit, True, False)
    assert abs(fuel.level - 5.0) < 1e-9, "bidon 2 m'den uzaksa aktarim yok"

    fuel.set_can_position((cap[0], cap[1], cap[2] - 1.5))
    for _ in range(60):
        fuel.update(1.0 / 60.0, far_hit, True, False)
    assert abs(fuel.level - 9.0) < 0.05, fuel.level
    print("[ok] bidon mesafe kosulu (2 m) ve set_can_position calisiyor")


def test_composite_provider() -> None:
    car = _FakeCarParts()
    storage = HingedPart(
        axis="y",
        pivot=(0.0, 0.0, 0.45),
        min_angle=0.0,
        max_angle=95.0,
        part_id="storage_door",
        center=(10.0, 1.375, -0.9),
        half_extents=(0.45, 1.0, 0.04),
    )
    plain = _PlainProvider({"storage_door": storage})
    composite = CompositeHingeProvider([car, plain])
    assert set(composite.hinges) == {
        "door_left",
        "door_right",
        "hood",
        "fuel_cap",
        "storage_door",
    }, sorted(composite.hinges)

    storage_hit = _hit(storage.center)
    assert composite.hinge_from_hit(storage_hit) is storage
    assert composite.hinge_id_from_hit(storage_hit) == "storage_door"

    door_hit = _hit(car.hinge("door_left").center)
    assert composite.hinge_id_from_hit(door_hit) == "door_left"
    assert composite.hinge_id_from_hit(_hit((99.0, 99.0, 99.0))) is None
    print("[ok] CompositeHingeProvider metodlu/metotsuz kaynaklari birlestiriyor")


def test_dragger_arm_target() -> None:
    car = _FakeCarParts()
    composite = CompositeHingeProvider([car])
    dragger = Dragger(hinge_provider=composite, reach=5.0)
    door = car.hinge("door_left")
    camera = (-3.0, 1.6, -7.0)
    forward = normalize(sub(door.center, camera))
    hit = _hit(door.center)

    dragger.update(1.0 / 60.0, camera, forward, (0.0, 0.0), False, False, hit)
    aim = dragger.aim_point()
    assert aim is not None, "bakilan mentese noktasi olmali"
    assert abs(aim[0] - door.center[0]) < 1e-6
    assert dragger.arm_target() == (None, False), "tutmadan kol aktif olmamali"

    dragger.update(1.0 / 60.0, camera, forward, (0.0, 0.0), True, True, hit)
    point, active = dragger.arm_target()
    assert active and point is not None
    assert abs(point[2] - door.center[2]) < 1e-6
    assert dragger.aim_point() == point

    dragger.update(1.0 / 60.0, camera, forward, (0.0, 0.0), False, False, None)
    assert dragger.arm_target() == (None, False)
    assert dragger.aim_point() is None
    print("[ok] Dragger arm_target/aim_point kavrama noktasini dogru veriyor")


def test_house_door_limit() -> None:
    hinge = HingedPart(
        axis="y",
        pivot=(-0.55, 0.0, 0.0),
        min_angle=0.0,
        max_angle=95.0,
        stiffness=65.0,
        damping=0.9,
        part_id="front_door",
        center=(0.0, 1.40, 3.38),
        half_extents=(0.55, 1.02, 0.04),
    )
    assert hinge.contains_point((0.0, 1.40, 3.38))
    assert not hinge.contains_point((0.0, 1.40, 4.20))

    hinge.drag(400.0)
    assert abs(hinge.target - 99.0) < 1e-6, hinge.target
    _run(hinge, 2.0)
    assert hinge.angle <= 99.0001, hinge.angle

    hinge.release()
    _run(hinge, 3.0)
    assert abs(hinge.angle - 99.0) < 0.5, "ev kapisi birakinca acik kalmali"
    hinge.apply_external_impulse(-160.0)
    _run(hinge, 1.0)
    assert hinge.angle < 98.0, "carpan kuvvet ev kapisini kapatabilmeli"
    print("[ok] ev kapisi acik kaliyor, dis kuvvetle kapanabiliyor")


def test_external_push() -> None:
    from .push import push_hinges

    hinge = HingedPart(
        axis="y",
        pivot=(0.0, 0.0, -0.5),
        min_angle=0.0,
        max_angle=95.0,
        angle=40.0,
        center=(0.0, 1.0, 0.5),
        half_extents=(0.1, 1.0, 0.5),
        part_id="door_left",
    )
    count = 0
    for _ in range(12):
        count += push_hinges(
            {"door_left": hinge}, (0.8, 0.0, 0.35), (-1.0, 0.0), 4.0, 1.0 / 60.0
        )
    assert count == 12
    _run(hinge, 0.8)
    assert hinge.angle < 39.0, hinge.angle

    away = HingedPart(
        axis="y",
        pivot=(0.0, 0.0, -0.5),
        min_angle=0.0,
        max_angle=95.0,
        angle=40.0,
        center=(0.0, 1.0, 0.5),
        half_extents=(0.1, 1.0, 0.5),
        part_id="door_left",
    )
    count = push_hinges(
        {"door_left": away}, (0.8, 0.0, 0.35), (1.0, 0.0), 4.0, 1.0 / 60.0
    )
    assert count == 0
    assert abs(away.angle - 40.0) < 1e-6
    print("[ok] karakter carpinca menteşe itiliyor, uzaklasirken itilmiyor")


def test_house_door_hit_yaw() -> None:
    from ..structures.house_doors import FRONT_DOOR_ID, HouseDoors

    doors = HouseDoors(None, (10.0, 0.0, 20.0), 90.0)
    hinge = doors.hinges[FRONT_DOOR_ID]
    hinge.snap(0.0)
    assert doors.hinge_id_from_hit(_hit(hinge.center)) == FRONT_DOOR_ID

    # yaw 90: kanat genisligi dunyada z eksenine doner; 0.4 m icinde kalir.
    along = (hinge.center[0], hinge.center[1], hinge.center[2] - 0.4)
    assert doors.hinge_id_from_hit(_hit(along)) == FRONT_DOOR_ID

    # Kalinlik yonu dunyada x olur; 0.3 m disarida kutuya girmez.
    outside = (hinge.center[0] + 0.3, hinge.center[1], hinge.center[2])
    assert doors.hinge_id_from_hit(_hit(outside)) is None
    print("[ok] ev kapisi isabet kutusu yaw ile birlikte donuyor")


def main() -> None:
    test_spring_convergence()
    test_soft_clamp()
    test_projection()
    test_hinge_hit()
    test_cap_toggle()
    test_fuel_transfer()
    test_can_distance()
    test_composite_provider()
    test_dragger_arm_target()
    test_house_door_limit()
    test_house_door_hit_yaw()
    test_external_push()
    print("TUM TESTLER GECTI")


if __name__ == "__main__":
    main()
