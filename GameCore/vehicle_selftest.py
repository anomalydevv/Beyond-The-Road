"""Saf Python dogrulama: `python -m GameCore.vehicle_selftest`.

raylib gerektirmez; `CarParts` import edilmez. Sahte govde (yalnizca depo
konumu, mentese guncellemesi ve cizim sayaci) kullanilir. Cikis kodu 0 = tum
testler gecti.
"""

from __future__ import annotations

from AnomalyEngine.physics import normalize

from GameCore.vehicle import AIM_MAX_DISTANCE, AIM_MIN_DOT, Vehicle


class _FakeCarParts:
    """Vehicle'in ihtiyac duydugu CarParts arayuzunu taklit eden stub."""

    def __init__(self, cap=(0.0, 1.0, 0.0)) -> None:
        self.cap = cap
        self.hinge_updates = 0
        self.last_dt = None
        self.draw_calls = 0

    def fuel_cap_position(self):
        return self.cap

    def update_hinges(self, dt: float) -> None:
        self.hinge_updates += 1
        self.last_dt = float(dt)

    def draw(self, camera) -> None:
        self.draw_calls += 1

    def hinge_id_from_hit(self, hit):
        return None


def test_creation() -> None:
    parts = _FakeCarParts()
    vehicle = Vehicle("car1", parts)
    assert vehicle.id == "car1"
    assert vehicle.car_parts is parts
    assert abs(vehicle.fuel.level - 2.5) < 1e-9, vehicle.fuel.level
    assert abs(vehicle.fuel.capacity - 40.0) < 1e-9
    assert abs(vehicle.fuel.display_state()["litre"] - 2.5) < 1e-9

    other = Vehicle("car2", _FakeCarParts(), level=12.5)
    assert abs(other.fuel.level - 12.5) < 1e-9
    assert other.fuel is not vehicle.fuel, "her aracin kendi deposu olmali"
    print("[ok] Vehicle kimligi, car_parts referansi ve varsayilan 2.5 L depo")


def test_tank_position() -> None:
    parts = _FakeCarParts(cap=(1.0, 0.9, -1.35))
    vehicle = Vehicle("car", parts)
    assert vehicle.tank_position() == (1.0, 0.9, -1.35)
    parts.cap = None
    assert vehicle.tank_position() is None
    print("[ok] tank_position depo kapagi konumunu iletiyor")


def test_update_and_draw() -> None:
    parts = _FakeCarParts()
    vehicle = Vehicle("car", parts)
    for _ in range(5):
        vehicle.update(1.0 / 60.0, None, False, False)
    assert parts.hinge_updates == 5, parts.hinge_updates
    assert abs(parts.last_dt - 1.0 / 60.0) < 1e-12
    assert abs(vehicle.fuel.level - 2.5) < 1e-9, "girdisiz guncelleme yakiti degistirmemeli"
    vehicle.draw(None)
    assert parts.draw_calls == 1
    print("[ok] update her karede yakit + mentese gunceller, draw iletiyor")


def test_aim_score() -> None:
    parts = _FakeCarParts(cap=(0.0, 1.0, 0.0))
    vehicle = Vehicle("car", parts)
    near = vehicle.aim_score((0.0, 1.0, 2.0), (0.0, 0.0, -1.0))
    assert near is not None and 0.0 < near <= 1.0, near
    far = vehicle.aim_score((0.0, 1.0, 8.0), (0.0, 0.0, -1.0))
    assert far is not None and far < near, "uzak depo daha dusuk skor almali"
    assert vehicle.aim_score((0.0, 1.0, 2.0), (0.0, 0.0, 1.0)) is None, "arka None"
    assert vehicle.aim_score((0.0, 1.0, 2.0), (0.0, 1.0, 0.0)) is None, "dik aci None"
    parts.cap = None
    assert vehicle.aim_score((0.0, 1.0, 2.0), (0.0, 0.0, -1.0)) is None
    print("[ok] aim_score mesafe/aci skoru uretir, bakilmayinca None")


def test_aimed_selection() -> None:
    near = Vehicle("near", _FakeCarParts(cap=(0.0, 1.0, 0.0)))
    camera = (0.0, 1.0, 3.0)
    forward = (0.0, 0.0, -1.0)
    assert Vehicle.aimed([near], camera, forward) is near

    far = Vehicle("far", _FakeCarParts(cap=(0.0, 1.0, 0.0)))
    far_camera = (0.0, 1.0, AIM_MAX_DISTANCE + 0.5)
    assert Vehicle.aimed([far], far_camera, forward) is None, "4 m disi secilmemeli"
    assert Vehicle.aimed([far], far_camera, forward, max_dist=5.0) is far

    off_forward = normalize((1.0, 0.0, -1.0))
    assert Vehicle.aimed([near], camera, off_forward) is None, "10 derece disi secilmemeli"
    assert AIM_MIN_DOT > 0.98

    left = Vehicle("left", _FakeCarParts(cap=(0.35, 1.0, 0.0)))
    assert Vehicle.aimed([left, near], camera, forward) is near, "en iyi skor kazanmali"
    assert Vehicle.aimed([], camera, forward) is None
    print("[ok] aimed uzak/yanlis yon/yanlis aci eler, en iyi araci secer")


def main() -> None:
    tests = (
        test_creation,
        test_tank_position,
        test_update_and_draw,
        test_aim_score,
        test_aimed_selection,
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
