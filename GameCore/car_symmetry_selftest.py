"""Saf Python simetri testi: `python -m GameCore.car_symmetry_selftest`.

raylib gerektirmez; yalnizca CarParts'in veri tablolarini, GLB model
eslemesini ve yaw donusum yardimcilarini dogrular (mesh yukleme yok).
Cikis kodu 0 = tum testler gecti.

Kapsam:
- `mirror_x` offset/kuaterniyon/normal aynasi ve donus invariant'i.
- 13 parca + GLB model eslemesi (bumper_front/rear, door_left/right farkli
  dosya, seat_passenger ayni dosya); her model dosyasi okunur ve gecerli bbox.
- Sol/sag kapi ve koltuk attach/spawn/half/model_offset simetrisi.
- Merkezli parcalar; aku motor yani; LHD direksiyon seti.
- Soket normalleri (attach_normal) ve aynali kapi normalleri.
- Direksiyon/kolon model yonu (jant surucuye bakar, kolon direksiyona uzanir).
- Govde/tekerlek/yakit kapagi GLB dosyalari.
- yaw 0 ve 90'da nokta, yon, attach, spawn, normal ve mentese merkez donusumu.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from AnomalyEngine.physics import quat_from_axis_angle, quat_from_euler, quat_rotate

from .car_parts import (
    _CHASSIS_MODELS,
    _D,
    _STEERING_COLUMN_Q,
    _STEERING_WHEEL_Q,
    CarParts,
    _build_part_specs,
    _car_model,
    glb_bounds,
    mirror_point,
    mirror_x,
    part_local_bounds,
)

_EPS = 1e-6
_failures = []
_checks = 0


def _check(name: str, condition: bool, detail: str = "") -> None:
    global _checks
    _checks += 1
    if condition:
        print("[ok] %s" % name)
    else:
        suffix = (": " + detail) if detail else ""
        print("[FAIL] %s%s" % (name, suffix))
        _failures.append(name)


def _near(a, b, eps: float = _EPS) -> bool:
    return abs(float(a) - float(b)) <= eps


def _vec_near(a, b, eps: float = _EPS) -> bool:
    return all(_near(a[i], b[i], eps) for i in range(3))


def _quat_near(a, b, eps: float = 1e-5) -> bool:
    """q ve -q ayni donusu temsil eder."""
    direct = all(_near(a[i], b[i], eps) for i in range(4))
    negated = all(_near(a[i], -b[i], eps) for i in range(4))
    return direct or negated


# ---------------------------------------------------------------------------
# Testler
# ---------------------------------------------------------------------------


def test_mirror_helper() -> None:
    offset, orientation = mirror_x((1.25, 0.5, -2.0))
    _check("mirror_x offset x isareti ters", _vec_near(offset, (-1.25, 0.5, -2.0)))
    _check(
        "mirror_x varsayilan donus identity",
        orientation == (0.0, 0.0, 0.0, 1.0),
        str(orientation),
    )
    _check(
        "mirror_x normal x isareti ters",
        _vec_near(mirror_point((-1.0, 0.0, 0.0)), (1.0, 0.0, 0.0)),
    )

    q = quat_from_euler(37.0, 12.0, -20.0)
    _, q_mirror = mirror_x((0.0, 0.0, 0.0), q)
    ok = True
    for vector in ((1.0, 0.0, 0.0), (0.3, -1.2, 2.0), (-0.7, 0.4, 0.1)):
        expected = mirror_point(quat_rotate(q, vector))
        actual = quat_rotate(q_mirror, mirror_point(vector))
        ok = ok and _vec_near(actual, expected, 1e-5)
    _check("mirror_x donusu geometriyi dogru aynalar", ok)


def test_part_specs() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    _check("13 sokulebilir parca", len(specs) == 13, str(sorted(specs)))
    _check(
        "parca kimlikleri guncel",
        set(specs) == {
            "bumper", "windshield", "rear_glass", "hood", "seat",
            "seat_passenger", "steering_wheel", "steering_column",
            "door_left", "door_right", "engine", "radiator", "battery",
        },
        str(sorted(specs)),
    )
    _check(
        "ayri yan cam parcalari kaldirildi",
        "window_left" not in specs and "window_right" not in specs,
    )

    expected_models = {
        "bumper": "bumper_front.glb",
        "windshield": "windshield.glb",
        "rear_glass": "rear_glass.glb",
        "hood": "hood.glb",
        "seat": "seat.glb",
        "seat_passenger": "seat.glb",
        "steering_wheel": "steering_wheel.glb",
        "steering_column": "steering_column.glb",
        "door_left": "door_left.glb",
        "door_right": "door_right.glb",
        "engine": "engine.glb",
        "radiator": "radiator.glb",
        "battery": "battery.glb",
    }
    for part_id, filename in expected_models.items():
        _check(
            "%s -> %s" % (part_id, filename),
            specs[part_id].model_path == _car_model(filename),
            specs[part_id].model_path,
        )

    models_ok = True
    bounds_ok = True
    for part_id, spec in specs.items():
        try:
            low, high = glb_bounds(spec.model_path)
            if not all(high[axis] > low[axis] for axis in range(3)):
                models_ok = False
            local_low, local_high = part_local_bounds(spec)
            if not all(local_high[axis] >= local_low[axis] for axis in range(3)):
                bounds_ok = False
            scale_values = (
                spec.model_scale
                if isinstance(spec.model_scale, tuple)
                else (spec.model_scale,)
            )
            if not all(float(value) > 0.0 for value in scale_values):
                models_ok = False
        except (OSError, ValueError) as exc:
            models_ok = False
            print("  %s: %s" % (part_id, exc))
    _check("tum parca GLB dosyalari okunabilir ve gecerli bbox", models_ok)
    _check("parca yerel gorsel sinirlari gecerli", bounds_ok)

    door_bounds = glb_bounds(specs["door_left"].model_path)
    right_bounds = glb_bounds(specs["door_right"].model_path)
    _check(
        "sag kapi modeli sol kapi modelinin X aynasi",
        _near(right_bounds[0][0], -door_bounds[1][0], 1e-4)
        and _near(right_bounds[1][0], -door_bounds[0][0], 1e-4),
        "%s vs %s" % (door_bounds, right_bounds),
    )
    _check(
        "seat_passenger ayni seat.glb modelini kullanir",
        specs["seat_passenger"].model_path == specs["seat"].model_path,
    )
    _check(
        "sol/sag kapi farkli GLB dosyalari",
        specs["door_left"].model_path != specs["door_right"].model_path,
    )

    for left_id, right_id in (
        ("door_left", "door_right"),
        ("seat", "seat_passenger"),
    ):
        left = specs[left_id]
        right = specs[right_id]
        _check(
            "%s/%s ayni yari boyut" % (left_id, right_id),
            tuple(left.half) == tuple(right.half),
            "%s vs %s" % (left.half, right.half),
        )
        _check(
            "%s/%s attach merkez simetrisi" % (left_id, right_id),
            _near(right.attach[0], -left.attach[0])
            and _near(right.attach[1], left.attach[1])
            and _near(right.attach[2], left.attach[2]),
            "%s vs %s" % (left.attach, right.attach),
        )
        _check(
            "%s/%s spawn simetrisi" % (left_id, right_id),
            _near(right.spawn_x, -left.spawn_x)
            and _near(right.spawn_z, left.spawn_z),
        )
        expected_orientation = mirror_x(left.model_offset, left.model_orientation)[1]
        if isinstance(left.model_scale, tuple):
            scale_same = tuple(right.model_scale) == tuple(left.model_scale)
        else:
            scale_same = _near(right.model_scale, left.model_scale)
        _check(
            "%s/%s model offset/donus aynasi" % (left_id, right_id),
            _vec_near(right.model_offset, mirror_point(left.model_offset))
            and _quat_near(right.model_orientation, expected_orientation)
            and scale_same,
        )

    door = specs["door_left"]
    door_low, door_high = part_local_bounds(door)
    _check(
        "kapi modeli pencere dahil govde acikligini doldurur",
        door_high[1] - door_low[1] > 0.80,
        str((door_low, door_high)),
    )


def test_centered_chassis() -> None:
    for filename in _CHASSIS_MODELS:
        path = _car_model(filename)
        exists = Path(__file__).resolve().parents[1] / path
        _check("govde modeli mevcut: %s" % filename, exists.exists(), path)
    for filename in ("body.glb", "bumper_rear.glb", "bumper_front.glb"):
        spec_path = _car_model(filename)
        try:
            low, high = glb_bounds(spec_path)
            valid = all(high[axis] > low[axis] for axis in range(3))
        except (OSError, ValueError):
            valid = False
        _check("%s gecerli GLB bbox" % filename, valid)

    specs = {spec.part_id: spec for spec in _build_part_specs()}
    for part_id in ("bumper", "windshield", "rear_glass", "hood"):
        spec = specs[part_id]
        part_centered = (
            _near(spec.attach[0], 0.0)
            and _near(spec.model_offset[0], 0.0)
        )
        _check("%s merkezli (attach/model_offset x=0)" % part_id, part_centered)

    for part_id in ("engine", "radiator"):
        _check(
            "%s merkezli (attach x=0)" % part_id,
            _near(specs[part_id].attach[0], 0.0),
            str(specs[part_id].attach),
        )

    battery = specs["battery"]
    _check(
        "aku motor yaninda (attach x>0, model attach etrafinda)",
        battery.attach[0] > 0.3 and _near(battery.model_offset[0], 0.0),
        "%s / %s" % (battery.attach, battery.model_offset),
    )
    _check(
        "yakit kapagi sag arkada konumlanir",
        _D["fuel_cap_x"] > 0.0 and _D["fuel_cap_z"] < 0.0,
    )

    for part_id in ("seat", "steering_wheel", "steering_column"):
        _check(
            "%s sol direksiyonlu (LHD)" % part_id,
            specs[part_id].attach[0] < -0.3,
        )
    _check(
        "yolcu koltugu sofor koltugunun aynasi (attach x=+0.42)",
        _near(specs["seat_passenger"].attach[0], 0.42)
        and _near(specs["seat_passenger"].attach[0], -specs["seat"].attach[0]),
        str(specs["seat_passenger"].attach),
    )
    _check(
        "direksiyon ve kolon ayni x hattinda",
        _near(
            specs["steering_wheel"].attach[0],
            specs["steering_column"].attach[0],
        ),
    )


def test_attach_normals() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    expected = {
        "bumper": (0.0, 0.0, 1.0),
        "windshield": (0.0, 0.0, 1.0),
        "rear_glass": (0.0, 0.0, -1.0),
        "hood": (0.0, 1.0, 0.0),
        "seat": (0.0, 1.0, 0.0),
        "seat_passenger": (0.0, 1.0, 0.0),
        "steering_wheel": (0.0, 0.0, -1.0),
        "steering_column": (0.0, 0.0, -1.0),
        "door_left": (-1.0, 0.0, 0.0),
        "door_right": (1.0, 0.0, 0.0),
        "engine": (0.0, 1.0, 0.0),
        "radiator": (0.0, 0.0, 1.0),
        "battery": (0.0, 1.0, 0.0),
    }
    for part_id, normal in expected.items():
        _check(
            "%s soket normali %s" % (part_id, normal),
            _vec_near(specs[part_id].attach_normal, normal),
            str(specs[part_id].attach_normal),
        )
    _check(
        "kapi normalleri aynali",
        _vec_near(
            specs["door_right"].attach_normal,
            mirror_point(specs["door_left"].attach_normal),
        ),
    )


def test_steering_orientation() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    _check(
        "direksiyon GLB egim kuaterniyonu kullanir",
        specs["steering_wheel"].model_orientation == _STEERING_WHEEL_Q,
    )
    top = quat_rotate(_STEERING_WHEEL_Q, (0.0, 1.0, 0.0))
    _check(
        "direksiyon ustu surucuye bakar (Y janti)",
        top[1] > 0.8 and top[2] < -0.2,
        str(top),
    )
    _check(
        "kolon GLB egim kuaterniyonu kullanir",
        specs["steering_column"].model_orientation == _STEERING_COLUMN_Q,
    )
    column_axis = quat_rotate(
        _STEERING_COLUMN_Q, (0.0, 0.342, -0.94)
    )
    _check(
        "kolon model ekseni direksiyon gobegine uzanir",
        column_axis[1] > 0.85 and column_axis[2] < -0.25,
        str(column_axis),
    )


def test_yaw_transforms() -> None:
    origin = (10.0, 0.30, -5.0)
    car0 = CarParts(None, origin=origin, yaw_deg=0.0)
    _check(
        "yaw 0: nokta donusmez (eski davranis)",
        _vec_near(car0._to_world((1.0, 2.0, 3.0)), (11.0, 2.30, -2.0)),
    )

    car90 = CarParts(None, origin=origin, yaw_deg=90.0)
    _check(
        "yaw 90: yerel +Z dunyada +X",
        _vec_near(car90._to_world((0.0, 0.0, 1.0)), (11.0, 0.30, -5.0), 1e-5),
    )
    _check(
        "yaw 90: yerel +X dunyada -Z",
        _vec_near(car90._to_world((1.0, 0.0, 0.0)), (10.0, 0.30, -6.0), 1e-5),
    )
    front = quat_rotate(car90._world_orientation(), (0.0, 0.0, 1.0))
    _check(
        "yaw 90: araba on yonu cikisa bakiyor",
        _vec_near(front, (1.0, 0.0, 0.0), 1e-5),
        str(front),
    )

    specs = {spec.part_id: spec for spec in _build_part_specs()}
    hood = specs["hood"]
    spawn0 = car0._spawn_position(hood)
    expected0 = (hood.spawn_x, hood.half[1] + 0.02, hood.spawn_z)
    _check("yaw 0: spawn eski davranis", _vec_near(spawn0, expected0))

    origin_at_zero = (0.0, 0.0, 0.0)
    car90_zero = CarParts(None, origin=origin_at_zero, yaw_deg=90.0)
    spawn90 = car90_zero._spawn_position(hood)
    expected90 = (hood.spawn_z, hood.half[1] + 0.02, -hood.spawn_x)
    _check(
        "yaw 90: spawn origin etrafinda donuyor",
        _vec_near(spawn90, expected90, 1e-5),
        "%s vs %s" % (spawn90, expected90),
    )
    attach90 = car90_zero._to_world(hood.attach)
    _check(
        "yaw 90: attach dunya konumu",
        _vec_near(attach90, (1.30, 1.03, 0.0), 1e-5),
        str(attach90),
    )
    door_normal90 = quat_rotate(
        car90_zero._rotation, specs["door_left"].attach_normal
    )
    _check(
        "yaw 90: sol kapi soket normali dunyada +Z",
        _vec_near(door_normal90, (0.0, 0.0, 1.0), 1e-5),
        str(door_normal90),
    )
    radiator_normal90 = quat_rotate(
        car90_zero._rotation, specs["radiator"].attach_normal
    )
    _check(
        "yaw 90: radyator soket normali cikisa (+X)",
        _vec_near(radiator_normal90, (1.0, 0.0, 0.0), 1e-5),
        str(radiator_normal90),
    )

    wheels0 = {wheel.name: wheel for wheel in car0.wheels}
    wheels90 = {wheel.name: wheel for wheel in car90_zero.wheels}
    _check("4 tekerlek bilgisi acik", len(car0.wheels) == 4, str(len(car0.wheels)))
    _check(
        "tekerlekler on/sol-sag bilgisi",
        wheels0["wheel_front_left"].front
        and wheels0["wheel_front_left"].side == "left"
        and not wheels0["wheel_rear_right"].front
        and wheels0["wheel_rear_right"].side == "right"
        and wheels0["wheel_front_left"].local_position[0] < 0.0
        and wheels0["wheel_front_left"].local_position[2] > 0.0,
    )
    _check(
        "yaw 90: tekerlek dunya poziyonlari doner",
        _vec_near(wheels90["wheel_front_left"].position, (1.3, 0.36, 1.0), 1e-5),
        str(wheels90["wheel_front_left"].position),
    )


def _build_hinges_without_raylib(car: CarParts) -> CarParts:
    """Yakit kapagi disindaki menteseleri mesh yuklemeden kurar."""
    car._fuel_cap_piece = None
    car._build_hinges()
    return car


def test_hinge_symmetry() -> None:
    car0 = _build_hinges_without_raylib(CarParts(None, origin=(0.0, 0.0, 0.0)))
    left = car0.hinges["door_left"]
    right = car0.hinges["door_right"]
    _check(
        "kapi menteseleri aynali merkez",
        _vec_near(right.center, mirror_point(left.center)),
        "%s vs %s" % (right.center, left.center),
    )
    _check("kapi menteseleri ters sign", left.sign == -right.sign)
    _check(
        "kapi menteseleri ayni pivot",
        tuple(left.pivot) == tuple(right.pivot),
    )

    car90 = _build_hinges_without_raylib(
        CarParts(None, origin=(0.0, 0.0, 0.0), yaw_deg=90.0)
    )
    hood = car90.hinges["hood"]
    _check(
        "yaw 90: kaput mentese merkezi dondu",
        _vec_near(hood.center, (1.30, 1.03, 0.0), 1e-5),
        str(hood.center),
    )
    door = car90.hinges["door_left"]
    _check(
        "yaw 90: kapi mentese merkezi dondu",
        _vec_near(door.center, (-0.055, 0.895, 0.95), 1e-5),
        str(door.center),
    )

    item = SimpleNamespace(
        attach={"position": (0.0, 0.0, 0.0), "orientation": (0.0, 0.0, 0.0, 1.0)}
    )
    closed = hood.center
    hood.angle = 40.0
    car90._apply_hinge("hood", hood, item)
    _check(
        "yaw 90: kaput mentesesi yukari aciliyor",
        item.attach["position"][1] > closed[1] + 0.05,
        str(item.attach["position"]),
    )


def main() -> None:
    test_mirror_helper()
    test_part_specs()
    test_centered_chassis()
    test_attach_normals()
    test_steering_orientation()
    test_yaw_transforms()
    test_hinge_symmetry()
    if _failures:
        print("\n%d TEST BASARISIZ: %s" % (len(_failures), ", ".join(_failures)))
        raise SystemExit(1)
    print("\nTUM TESTLER GECTI (%d kontrol)" % _checks)


if __name__ == "__main__":
    main()
