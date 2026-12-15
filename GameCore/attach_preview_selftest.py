"""Attach onizleme testi: `python -m GameCore.attach_preview_selftest`.

Raylib penceresi/GPU kaynagi kullanmaz; `Grabber._find_preview` esiklerini ve
`PropField` onizleme transformunun takili cizimle birebir ayni oldugunu
dogrular. Cikis kodu 0 = tum testler gecti.

Kapsam:
- yaw 0/90, sol/sag kapi, kaput, motor, radyator ve diger parcalarda tam
  bakista onizleme doner.
- 12 derece sapmada donmez; 9 derece sapmada doner.
- 4.6 m uzakta donmez, 4.4 m'de doner.
- soket normali ters yondeyken donmez (yanlis taraf).
- onizleme cizimi attach position/orientation ile takili cizimle aynidir.
"""

from __future__ import annotations

from AnomalyEngine.physics import (
    AABB,
    RigidBody,
    add,
    mul,
    normalize,
    quat_from_axis_angle,
    quat_from_euler,
    quat_rotate,
    sub,
)

import GameCore.props as props_module
from GameCore.car_parts import CarParts, _build_part_specs
from GameCore.grabber import GrabInput, Grabber
from GameCore.props import Piece, PropField

_EPS = 1e-5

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


def _near(a: float, b: float, eps: float = _EPS) -> bool:
    return abs(float(a) - float(b)) <= eps


def _vec_near(a, b, eps: float = _EPS) -> bool:
    return all(_near(a[i], b[i], eps) for i in range(3))


def _quat_near(a, b, eps: float = 1e-5) -> bool:
    direct = all(_near(a[i], b[i], eps) for i in range(4))
    negated = all(_near(a[i], -b[i], eps) for i in range(4))
    return direct or negated


class _StubDrawing:
    """`PropField._draw_target_box` icin raylib'siz cizim vekili."""

    @staticmethod
    def lines_3d(segments, *args, **kwargs) -> None:
        return None

    @staticmethod
    def line_3d(*args, **kwargs) -> None:
        return None


class _StubMesh:
    """draw_rotated/draw_wires_rotated cagrilarini kaydeden sahte mesh."""

    def __init__(self) -> None:
        self.calls = []

    def draw_rotated(self, position, scale, camera, orientation, pivot, tint=None) -> None:
        self.calls.append(("solid", tuple(position), tuple(orientation), tuple(pivot)))

    def draw_wires_rotated(self, position, scale, camera, orientation, pivot, tint=None) -> None:
        self.calls.append(("wires", tuple(position), tuple(orientation), tuple(pivot)))


class _StubProps:
    """`_find_preview` icin sabit preview hedefi donen sahte PropField."""

    def __init__(self, target) -> None:
        self._target = target

    def preview_target(self, body):
        return dict(self._target)


def _aim_target(target, distance: float):
    """Soket normali boyunca `distance` uzakta, tam sokete bakan kamera."""
    position = target["position"]
    normal = target["normal"]
    eye = add(position, mul(normal, distance))
    forward = normalize(sub(position, eye))
    return eye, forward


def _preview(grabber: Grabber, target, eye, forward):
    data = GrabInput(ray_origin=tuple(eye), forward=tuple(forward))
    return grabber._find_preview(data, _StubProps(target))


def _tilt(forward, degrees: float, axis) -> tuple:
    return quat_rotate(quat_from_axis_angle(axis, degrees), forward)


def _target_from_car(car: CarParts, spec) -> dict:
    return car.attach_data(spec)


def test_exact_aim_parts() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    part_ids = (
        "door_left", "door_right", "hood", "engine", "radiator",
        "bumper", "windshield", "rear_glass", "seat", "battery",
    )
    grabber = Grabber(None)
    grabber._held = object()
    for yaw in (0.0, 90.0):
        car = CarParts(None, origin=(3.0, 0.0, -6.0), yaw_deg=yaw)
        for part_id in part_ids:
            target = _target_from_car(car, specs[part_id])
            eye, forward = _aim_target(target, 2.5)
            result = _preview(grabber, target, eye, forward)
            _check(
                "yaw %.0f %s: tam bakista preview" % (yaw, part_id),
                result is not None,
            )
            eye_bad, forward_bad = _aim_target(target, -2.5)
            result_bad = _preview(grabber, target, eye_bad, forward_bad)
            _check(
                "yaw %.0f %s: ters tarafta preview yok" % (yaw, part_id),
                result_bad is None,
            )


def test_angle_tolerance() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    car = CarParts(None, origin=(0.0, 0.0, 0.0), yaw_deg=90.0)
    target = car.attach_data(specs["door_left"])
    grabber = Grabber(None)
    grabber._held = object()
    eye, forward = _aim_target(target, 2.5)

    ok_forward = _tilt(forward, 9.0, (0.0, 1.0, 0.0))
    _check(
        "9 derece sapmada preview doner",
        _preview(grabber, target, eye, ok_forward) is not None,
    )
    bad_forward = _tilt(forward, 12.0, (0.0, 1.0, 0.0))
    _check(
        "12 derece sapmada preview donmez",
        _preview(grabber, target, eye, bad_forward) is None,
    )


def test_distance_limits() -> None:
    specs = {spec.part_id: spec for spec in _build_part_specs()}
    car = CarParts(None, origin=(0.0, 0.0, 0.0), yaw_deg=90.0)
    target = car.attach_data(specs["door_left"])
    grabber = Grabber(None)
    grabber._held = object()

    eye, forward = _aim_target(target, 4.4)
    _check(
        "4.4 m'de preview doner",
        _preview(grabber, target, eye, forward) is not None,
    )
    eye, forward = _aim_target(target, 4.6)
    _check(
        "4.6 m'de preview donmez",
        _preview(grabber, target, eye, forward) is None,
    )


def _build_transform_field():
    mesh = _StubMesh()
    pieces = [
        Piece(
            mesh=mesh,
            material=None,
            offset=(0.25, 0.30, -0.10),
            orientation=quat_from_axis_angle((1.0, 0.0, 0.0), 30.0),
            pivot=(0.0, 0.5, 0.0),
        ),
        Piece(mesh=mesh, material=None),
    ]
    body = RigidBody(
        AABB.from_center((4.0, 1.0, -2.0), (0.35, 0.7, 0.2)),
        mass=2.0,
        name="stub_door",
    )
    attach = {
        "position": (10.0, 2.0, -3.0),
        "orientation": quat_from_euler(90.0, 0.0, 0.0),
        "normal": (0.0, 0.0, 1.0),
    }
    field = PropField(None, spawn_cubes=False)
    item = field.add_item(body, pieces, attach)
    return field, item, mesh


def test_preview_transform_matches_attached() -> None:
    field, item, mesh = _build_transform_field()
    _check("attach onizleme icin attach tanimi var", item.attach is not None)

    field.attach(item.body)
    mesh.calls.clear()
    field.draw(None)
    attached = [call for call in mesh.calls if call[0] == "solid"]

    item.attached = False
    item.body.teleport((100.0, 100.0, 100.0))
    mesh.calls.clear()
    field.draw_preview(item.body, None)
    preview = [call for call in mesh.calls if call[0] == "solid"]

    _check(
        "takili ve onizleme ayni parca sayisini cizer",
        len(attached) == len(preview) == len(item.pieces),
        "%d vs %d" % (len(attached), len(preview)),
    )
    same = True
    for solid_call, ghost_call in zip(attached, preview):
        if (
            not _vec_near(solid_call[1], ghost_call[1])
            or not _quat_near(solid_call[2], ghost_call[2])
            or not _vec_near(solid_call[3], ghost_call[3])
        ):
            same = False
            break
    _check("preview transformu attach transformuyla ayni", same)
    _check(
        "preview wires cizimi attach donusunu kullanir",
        any(
            call[0] == "wires" and _quat_near(call[2], item.attach["orientation"])
            for call in mesh.calls
        ),
    )

    target = field.preview_target(item.body)
    _check(
        "preview_target attach position/orientation kopyasi",
        target is not None
        and _vec_near(target["position"], item.attach["position"])
        and _quat_near(target["orientation"], item.attach["orientation"]),
    )


def main() -> None:
    original_drawing = props_module.Drawing
    props_module.Drawing = _StubDrawing
    try:
        test_exact_aim_parts()
        test_angle_tolerance()
        test_distance_limits()
        test_preview_transform_matches_attached()
    finally:
        props_module.Drawing = original_drawing
    if _failures:
        print("\n%d TEST BASARISIZ: %s" % (len(_failures), ", ".join(_failures)))
        raise SystemExit(1)
    print("\nTUM TESTLER GECTI (%d kontrol)" % _checks)


if __name__ == "__main__":
    main()
