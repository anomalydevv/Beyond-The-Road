"""Saf Python dogrulama: `python -m GameCore.engine_selftest`.

raylib gerektirmez; CarParts import edilmez. Sahte govde (yalnizca parca
`attached` durumu ve yakit arayuzu) kullanilir. Cikis kodu 0 = tum testler
gecti.
"""

from __future__ import annotations

from GameCore.engine_sim import EngineSim
from GameCore.gearbox import ManualGearbox
from GameCore.interact.fuel import FuelSystem
from GameCore.vehicle import Vehicle

_PART_IDS = ("engine", "radiator", "battery", "steering_wheel")


class _FakeItem:
    """`CarParts.item(...)` sonucunun yalnizca `attached` alanini taklit eder."""

    def __init__(self, attached: bool = True) -> None:
        self.attached = bool(attached)


class _FakeParts:
    """Vehicle'in ihtiyac duydugu CarParts arayuzunu taklit eden stub."""

    def __init__(self, attached=None) -> None:
        attached = attached or {}
        self.items = {
            part_id: _FakeItem(bool(attached.get(part_id, True)))
            for part_id in _PART_IDS
        }
        self.hinge_updates = 0

    def item(self, part_id):
        return self.items.get(str(part_id))

    def fuel_cap_position(self):
        return (0.0, 1.0, 0.0)

    def update_hinges(self, dt: float) -> None:
        self.hinge_updates += 1

    def hinge_id_from_hit(self, hit):
        return None


class _LegacyParts:
    """`item` metodu olmayan eski stub (geriye uyum kontrolu)."""

    def fuel_cap_position(self):
        return None

    def update_hinges(self, dt: float) -> None:
        pass

    def hinge_id_from_hit(self, hit):
        return None


def test_start_blockers() -> None:
    sim = EngineSim(has_engine=False)
    assert not sim.try_start(10.0)
    assert not sim.running
    assert "MOTOR" in sim.start_blocker(), sim.start_blocker()

    sim.set_parts(engine=True, battery=False)
    assert not sim.try_start(10.0)
    assert "AKU" in sim.start_blocker(), sim.start_blocker()

    sim.set_parts(battery=True)
    assert not sim.try_start(0.0)
    assert "YAKIT" in sim.start_blocker(), sim.start_blocker()

    assert sim.try_start(5.0)
    assert sim.running
    assert sim.start_blocker() == ""
    sim.shutdown()
    assert not sim.running and sim.rpm == 0.0

    steerless = EngineSim(has_steering=False)
    assert steerless.try_start(1.0), "direksiyon calismayi engellememeli"
    print("[ok] motor/aku/yakit eksikligi baslatmayi engelliyor, neden metni dogru")


def test_engine_start_and_idle() -> None:
    sim = EngineSim()
    assert sim.try_start(5.0)
    assert sim.running and not sim.stalled
    for _ in range(120):
        sim.update(1.0 / 60.0, 0.0, 0.0, 5.0)
    assert abs(sim.rpm - 800.0) < 30.0, sim.rpm
    assert 25.0 < sim.temperature < 88.0, sim.temperature
    assert not sim.overheated
    assert sim.power_factor == 1.0

    sim.update(1.0 / 60.0, 1.0, 1.0, 5.0)
    assert sim.rpm > 800.0, "gaz devri yukseltmeli"
    print("[ok] motor calisiyor, rolanti ~800 rpm, radyatorlu isinma basliyor")


def test_fuel_consumption() -> None:
    sim = EngineSim()
    assert sim.try_start(10.0)
    used = 0.0
    for _ in range(600):
        sim.update(1.0 / 60.0, 1.0, 1.0, 10.0)
        used += sim.fuel_use / 60.0
    assert abs(sim.fuel_use - 0.0078) < 1e-9, sim.fuel_use
    assert abs(used - 0.078) < 1e-6, used
    print("[ok] yakit tuketimi (0.0008 + gaz*0.004 + yuk*0.003) L/s")


def test_overheat_without_radiator() -> None:
    sim = EngineSim(has_radiator=False)
    assert sim.try_start(40.0)
    crossing = None
    for index in range(120 * 30):
        sim.update(1.0 / 30.0, 0.5, 0.5, 40.0)
        if sim.temperature > 120.0:
            crossing = (index + 1) / 30.0
            break
    assert crossing is not None, "90 sn icinde 120 C asilmadi"
    assert 60.0 <= crossing <= 90.0, crossing
    assert sim.overheated
    assert sim.power_factor == 0.0, "hararette guc kesilmeli"

    sim.shutdown()
    for _ in range(30 * 60):
        sim.update(1.0 / 30.0, 0.0, 0.0, 0.0)
    assert sim.temperature < 105.0, sim.temperature
    assert not sim.overheated, "105 C altina inince hararet kaydi silinmeli"
    print("[ok] radyatorsuz motor 60-90 sn'de hararet yapiyor, guc kesiliyor")


def test_radiator_equilibrium() -> None:
    sim = EngineSim()
    assert sim.try_start(20.0)
    for _ in range(300 * 20):
        sim.update(1.0 / 20.0, 0.0, 0.0, 20.0)
    assert abs(sim.temperature - 88.0) < 2.0, sim.temperature
    assert not sim.overheated
    assert sim.power_factor == 1.0

    loaded = EngineSim()
    assert loaded.try_start(20.0)
    for _ in range(300 * 20):
        loaded.update(1.0 / 20.0, 1.0, 1.0, 20.0)
    assert abs(loaded.temperature - 100.0) < 2.0, loaded.temperature
    assert not loaded.overheated
    print("[ok] radyatorlu motor 88 C (tam yukte 100 C) dengesinde kaliyor")


def test_gearbox_rules() -> None:
    box = ManualGearbox()
    assert box.gear == 0
    state = box.display()
    assert set(state) == {"gear", "rpm", "stalled"}, state
    assert state["gear"] == "N" and state["stalled"] is False
    assert abs(state["rpm"] - 800) <= 1
    box.update(1.0 / 60.0, 0.0, 0.0)
    assert abs(box.rpm - 800.0) < 1e-6

    assert box.set_gear(1)
    box.update(1.0 / 60.0, 2.9, 0.3)
    assert abs(box.rpm - 1020.0) < 1.0, box.rpm
    assert box.shift_up() and box.gear == 2
    box.update(1.0 / 60.0, 2.9, 0.3)
    assert abs(box.rpm - 630.0) < 1.0, box.rpm
    assert box.shift_up() and box.gear == 3
    box.update(1.0 / 60.0, 2.9, 0.3)
    assert abs(box.rpm - 435.0) < 1.0, box.rpm

    fast = ManualGearbox()
    assert fast.set_gear(4)
    fast.update(1.0 / 60.0, 40.0, 0.5)
    assert abs(fast.rpm - 4138.0) < 2.0, fast.rpm
    assert not fast.shift_down(), "yuksek devirde kucultme reddedilmeli"
    assert fast.gear == 4 and fast.last_denied

    entry = ManualGearbox()
    entry.update(1.0 / 60.0, 4.0, 0.5)
    assert not entry.set_gear(1), "1. vites 3 m/s ustunde reddedilmeli"
    assert entry.last_denied
    entry.update(1.0 / 60.0, 2.9, 0.5)
    assert entry.set_gear(1) and entry.last_denied == ""

    free = ManualGearbox()
    free.update(1.0 / 60.0, 50.0, 0.0)
    assert free.set_gear(0)
    assert free.set_gear(-1) and free.display()["gear"] == "R"
    assert free.shift_up() and free.gear == 0
    assert free.shift_down() and free.gear == -1
    assert not free.shift_down(), "R'den asagi vites yok"
    assert free.to_neutral() and free.gear == 0
    assert free.reverse() and free.gear == -1
    print("[ok] vites penceresi (1. vites <3 m/s, 2+ <3500 rpm, R/N serbest)")


def test_gearbox_stall() -> None:
    box = ManualGearbox()
    assert box.set_gear(1)
    box.update(1.0 / 60.0, 0.0, 0.0)
    assert box.stalled and box.display()["stalled"] is True
    assert box.traction_factor == 0.0

    box.update(1.0 / 60.0, 0.0, 0.4)
    assert not box.stalled, "gaz varken otomatik debriyaj stop etmemeli"
    assert box.traction_factor == 0.0

    box.update(1.0 / 60.0, 5.0, 0.0)
    assert not box.stalled
    assert abs(box.rpm - 1758.6) < 2.0, box.rpm
    assert box.traction_factor == 1.0
    print("[ok] stall kosulu (rpm<500 + gaz yok) ve kavrama carpani")


def test_vehicle_parts_and_fuel() -> None:
    parts = _FakeParts()
    vehicle = Vehicle("sim_car", parts, level=10.0)
    assert vehicle.engine.has_engine
    assert vehicle.engine.has_radiator
    assert vehicle.engine.has_battery
    assert vehicle.engine.has_steering

    assert vehicle.start_engine()
    before = vehicle.fuel.level
    for _ in range(120):
        assert vehicle.update_engine(1.0 / 60.0, 0.5, 5.0, 0.5)
    spent = before - vehicle.fuel.level
    assert abs(spent - 0.0086) < 1e-3, spent

    parts.items["engine"].attached = False
    vehicle.set_parts_from_car_parts()
    assert not vehicle.engine.has_engine
    assert not vehicle.engine.running, "motor sokulunce durmali"
    assert not vehicle.start_engine()
    assert "MOTOR" in vehicle.engine.start_blocker()

    empty = Vehicle("empty_car", _FakeParts(), level=0.5)
    assert empty.start_engine()
    empty.fuel.set_level(0.0)
    assert not empty.update_engine(1.0 / 60.0, 1.0, 0.0, 1.0)
    assert not empty.engine.running
    assert empty.engine.stalled
    assert empty.engine.fuel_use == 0.0

    no_rad = Vehicle("no_rad", _FakeParts({"radiator": False}))
    assert no_rad.engine.has_engine and not no_rad.engine.has_radiator

    legacy = Vehicle("legacy", _LegacyParts())
    assert legacy.engine.has_engine, "item metodu yoksa varsayilan korunmali"
    print("[ok] Vehicle parca durumu, yakit tuketimi ve motor durusu entegrasyonu")


def test_fuel_helpers() -> None:
    fuel = FuelSystem(None, level=5.0)
    assert abs(fuel.consume(2.0) - 2.0) < 1e-9
    assert abs(fuel.level - 3.0) < 1e-9
    assert abs(fuel.consume(10.0) - 3.0) < 1e-9
    assert fuel.level == 0.0
    assert fuel.consume(1.0) == 0.0
    assert fuel.consume(-5.0) == 0.0
    assert fuel.consume(0.0) == 0.0

    assert abs(fuel.set_level(99.0) - 40.0) < 1e-9
    assert abs(fuel.set_level(-3.0)) < 1e-9
    assert abs(fuel.set_level(12.5) - 12.5) < 1e-9
    print("[ok] FuelSystem.consume/set_level kelepceleme ve bos depo davranisi")


def main() -> None:
    tests = (
        test_start_blockers,
        test_engine_start_and_idle,
        test_fuel_consumption,
        test_overheat_without_radiator,
        test_radiator_equilibrium,
        test_gearbox_rules,
        test_gearbox_stall,
        test_vehicle_parts_and_fuel,
        test_fuel_helpers,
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
