"""Saf Python dogrulama: `python -m GameCore.seating_selftest`.

raylib gerektirmez; `CarParts` import edilmez. Sahte car_parts (attach
noktalari + takili bayragi) ve `object.__new__` ile kurulmus karakter
kullanilir. Cikis kodu 0 = tum testler gecti.
"""

from __future__ import annotations

import math

from AnomalyEngine.physics import quat_from_euler

from GameCore.character import Character, CharacterState
from GameCore.seating import (
    AIM_MAX_DISTANCE,
    EXIT_DISTANCE,
    SIT_FORWARD,
    SIT_HEIGHT,
    Seat,
    Seating,
)


class _StubItem:
    """Sadece Seating'in okudugu attach/attached alanlari tasir."""

    def __init__(self, position, orientation=(0.0, 0.0, 0.0, 1.0), attached=True):
        self.attach = {"position": position, "orientation": orientation}
        self.attached = bool(attached)


class _StubCarParts:
    def __init__(self, items, yaw_deg: float = 0.0) -> None:
        self._items = dict(items)
        self.yaw_deg = float(yaw_deg)

    def item(self, part_id):
        return self._items.get(part_id)


def _car_parts(driver_attached: bool = True, passenger_attached: bool = True):
    items = {
        "seat": _StubItem((-0.42, 1.08, 0.0), attached=driver_attached),
        "seat_passenger": _StubItem((0.42, 1.08, 0.0), attached=passenger_attached),
    }
    return _StubCarParts(items)


def _character_stub() -> Character:
    """Rig/pencere olmadan Character durum alanlarini kurar."""
    character = Character.__new__(Character)
    character.position = [0.0, 0.0, 0.0]
    character.velocity_y = 0.0
    character.yaw = 0.0
    character.grounded = True
    character.speed = 0.0
    character.state = CharacterState.IDLE
    character._phase = 0.0
    character._bob = 0.0
    character._arm_left = 0.0
    character._arm_right = 0.0
    character._arm_lower = -100.0
    character._leg_left = 0.0
    character._leg_right = 0.0
    character._tilt = 0.0
    character._tilt_speed = 0.0
    character._hip_height = 0.47 * 1.8
    character._foot_offset = 0.0
    character.scale = 1.0
    return character


def test_seat_list() -> None:
    seating = Seating(_car_parts())
    seats = seating.seats
    assert len(seats) == 2, len(seats)
    driver, passenger = seats
    assert driver.seat_id == "driver" and passenger.seat_id == "passenger"
    assert driver.vehicle_id == passenger.vehicle_id == "car"
    assert abs(driver.position[1] - (1.08 - SIT_HEIGHT)) < 1e-9, driver.position
    assert abs(driver.position[2] - SIT_FORWARD) < 1e-9, driver.position
    assert abs(passenger.position[0] - 0.42) < 1e-9
    assert abs(passenger.position[2] - SIT_FORWARD) < 1e-9
    assert len(driver.exit) == 3 and len(passenger.exit) == 3
    print("[ok] takili iki koltuk listelenir, oturma noktasi attach'ten turetilir")


def test_attach_filter() -> None:
    seating = Seating(_car_parts(passenger_attached=False))
    assert [seat.seat_id for seat in seating.seats] == ["driver"]
    driver = seating.seat("driver")
    seating.refresh()
    assert seating.seat("driver") is driver, "refresh koltuk nesnesini korumali"
    assert len(seating.seats) == 1
    parts = _car_parts(passenger_attached=False)
    other = Seating(parts)
    parts._items["seat_passenger"].attached = True
    other.refresh()
    assert [seat.seat_id for seat in other.seats] == ["driver", "passenger"]
    print("[ok] yalnizca takili koltuklar listelenir; refresh kimligi korur")


def test_aimed() -> None:
    seating = Seating(_car_parts())
    camera = (-0.42, 1.3, 2.0)
    forward = (0.0, 0.0, -1.0)
    best = seating.aimed(camera, forward)
    assert best is not None and best.seat_id == "driver", best
    assert seating.aimed(camera, (0.0, 0.0, 1.0)) is None, "ters yon None"
    assert seating.aimed(camera, (1.0, 0.0, 0.0)) is None, "yanlis aci None"
    far_camera = (-0.42, 1.3, AIM_MAX_DISTANCE + 0.6)
    assert seating.aimed(far_camera, forward) is None, "menzil disi None"
    assert seating.aimed(far_camera, forward, max_dist=5.0) is not None
    print("[ok] aimed yakin koltugu secer; uzak/ters/yanlis aci elenir")


def test_enter_exit() -> None:
    seating = Seating(_car_parts())
    driver = seating.seat("driver")
    passenger = seating.seat("passenger")
    assert not seating.is_seated and seating.current_seat is None
    assert seating.enter(driver) is True
    assert seating.is_seated and seating.current_seat is driver
    assert seating.enter("passenger") is True
    assert seating.current_seat is passenger, "kimlikle gecis"
    assert seating.enter("ghost") is False
    assert seating.current_seat is passenger, "basarisiz giris mevcut oturumu bozmaz"
    assert seating.exit() is passenger
    assert not seating.is_seated and seating.current_seat is None
    assert seating.exit() is None
    print("[ok] enter/exit/is_seated/current_seat dogru calisir")


def test_exit_points() -> None:
    seating = Seating(_car_parts())
    driver = seating.seat("driver")
    passenger = seating.seat("passenger")
    point = seating.exit_position(driver, ground_y=0.30)
    assert abs(point[0] - (driver.position[0] - EXIT_DISTANCE)) < 1e-9, point
    assert abs(point[2] - driver.position[2]) < 1e-9
    assert abs(point[1] - 0.30) < 1e-9, "zemin disaridan gelmeli"
    assert driver.exit == point
    right = seating.exit_position(passenger, ground_y=0.0)
    assert abs(right[0] - (passenger.position[0] + EXIT_DISTANCE)) < 1e-9
    override = seating.exit_position(driver, side=1.0, ground_y=0.0)
    assert abs(override[0] - (driver.position[0] + EXIT_DISTANCE)) < 1e-9
    print("[ok] sofor sol, yolcu sag iner; side/zemin parametreleri isler")


def test_yawed_vehicle() -> None:
    orientation = quat_from_euler(90.0, 0.0, 0.0)
    parts = _StubCarParts(
        {
            "seat": _StubItem((-0.42, 1.08, 0.0), orientation),
            "seat_passenger": _StubItem((0.42, 1.08, 0.0), orientation),
        },
        yaw_deg=90.0,
    )
    seating = Seating(parts)
    driver = seating.seat("driver")
    assert abs(driver.position[0] - (-0.42 + SIT_FORWARD)) < 1e-6, driver.position
    assert abs(driver.position[2]) < 1e-6, driver.position
    assert abs(seating.facing_yaw(driver) - 90.0) < 1e-6
    point = seating.exit_position(driver, ground_y=0.0)
    assert abs(point[0] - driver.position[0]) < 1e-6
    assert abs(point[2] - (driver.position[2] + EXIT_DISTANCE)) < 1e-6, point
    print("[ok] yaw'li aracta ileri/yan eksenler ve inme noktasi doner")


def test_character_seated() -> None:
    character = _character_stub()
    character.sit((1.0, 0.88, -2.0), facing_yaw=45.0)
    assert character.state is CharacterState.SEATED
    assert character.position == [1.0, 0.88, -2.0]
    assert abs(character.yaw - 45.0) < 1e-9
    assert abs(character._leg_left + 85.0) < 1e-9
    assert abs(character._leg_right + 85.0) < 1e-9
    assert abs(character._arm_lower + 96.0) < 1e-9
    before = list(character.position)
    character.update(0.1, 1.0, 1.0, True, True, ground_y=0.0)
    assert character.state is CharacterState.SEATED
    assert character.position == before, "otururken hareket/yercekimi yok"
    character.trigger_ragdoll()
    assert character.state is CharacterState.SEATED, "otururken ragdoll yok"
    character.stand((2.0, 0.30, 3.0))
    assert character.state is CharacterState.IDLE
    assert character.position == [2.0, 0.30, 3.0]
    assert character._leg_left == 0.0 and character._leg_right == 0.0
    assert abs(character._arm_lower + 100.0) < 1e-9
    print("[ok] Character SEATED gecisi, sabit pozisyon ve stand pozu")


def test_seat_dataclass() -> None:
    seat = Seat("driver", (0.0, 1.0, 2.0), (1.2, 0.0, 2.0), "car")
    assert seat.seat_id == "driver"
    assert math.isclose(seat.position[1], 1.0)
    print("[ok] Seat veri alani sozlesmesi")


def main() -> None:
    tests = (
        test_seat_list,
        test_attach_filter,
        test_aimed,
        test_enter_exit,
        test_exit_points,
        test_yawed_vehicle,
        test_character_seated,
        test_seat_dataclass,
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
