"""Saf Python dogrulama: `python -m GameCore.colliders_selftest`.

raylib gerektirmez. Duvar itmesi, koridor gecisi, kose itmesi, kutu ici
itme ve yaw'li kutu AABB kapsayicisi test edilir. Cikis kodu 0 = tum
testler gecti.
"""

from __future__ import annotations

import math

from GameCore.colliders import StaticColliders


def _near(a, b, tolerance: float = 1e-6) -> bool:
    return abs(float(a) - float(b)) <= tolerance


def test_wall_push() -> None:
    """Duvara dogru giden daire en yakin yuzeyden disari itilir."""
    colliders = StaticColliders()
    colliders.add_box((1.0, 0.0, -5.0), (2.0, 3.0, 5.0))
    x, z = colliders.resolve_circle(0.9, 0.0, 0.30)
    assert _near(x, 0.7), x
    assert _near(z, 0.0), z
    print("[ok] duvar itmesi: x 0.90 -> %.2f" % x)


def test_corridor_passage() -> None:
    """Iki duvar arasindaki 2 m koridor gecisi engellenmez."""
    colliders = StaticColliders()
    colliders.add_box((-5.0, 0.0, -5.0), (-1.0, 3.0, 5.0))
    colliders.add_box((1.0, 0.0, -5.0), (5.0, 3.0, 5.0))
    for z in (-3.0, 0.0, 3.0):
        x, resolved_z = colliders.resolve_circle(0.0, z, 0.30)
        assert _near(x, 0.0), (z, x)
        assert _near(resolved_z, z), (z, resolved_z)
    print("[ok] koridor gecisi: 0.0 merkezde itme yok")


def test_corner_push() -> None:
    """Kose yakininda itme daire merkezinden koseye dogru olur."""
    colliders = StaticColliders()
    colliders.add_box((0.0, 0.0, 0.0), (1.0, 3.0, 1.0))
    x, z = colliders.resolve_circle(1.1, 1.1, 0.30)
    distance = math.sqrt(0.1 * 0.1 + 0.1 * 0.1)
    expected = 1.1 + 0.1 * ((0.30 - distance) / distance)
    assert _near(x, expected, 1e-6), (x, expected)
    assert _near(z, expected, 1e-6), (z, expected)
    print("[ok] kose itmesi: (1.10, 1.10) -> (%.3f, %.3f)" % (x, z))


def test_inside_push() -> None:
    """Merkez kutunun icindeyse en kucuk ortusme ekseni secilir."""
    colliders = StaticColliders()
    colliders.add_box((-1.0, 0.0, -1.0), (1.0, 3.0, 1.0))
    x, z = colliders.resolve_circle(0.8, 0.0, 0.30)
    assert _near(x, 1.3), x
    assert _near(z, 0.0), z
    print("[ok] kutu ici itme: x 0.80 -> %.2f" % x)


def test_yawed_box_aabb() -> None:
    """Yaw'li kutu AABB'si donmus kutunun tamamini kapsar."""
    colliders = StaticColliders()
    colliders.add_yawed_box((0.0, 1.0, 0.0), (4.0, 1.0, 1.0), 90.0)
    assert colliders.count == 1
    low, high = colliders.boxes[0]
    assert _near(low[0], -0.5) and _near(high[0], 0.5), (low, high)
    assert _near(low[2], -2.0) and _near(high[2], 2.0), (low, high)
    assert _near(low[1], 0.5) and _near(high[1], 1.5), (low, high)
    x, z = colliders.resolve_circle(0.0, 1.9, 0.30)
    assert _near(x, 0.0), x
    assert _near(z, 2.3), z

    colliders.clear()
    colliders.add_yawed_box((0.0, 0.0, 0.0), (4.0, 1.0, 1.0), 45.0)
    low, high = colliders.boxes[0]
    angle = math.radians(45.0)
    corner_x = 2.0 * math.cos(angle) + 0.5 * math.sin(angle)
    corner_z = -2.0 * math.sin(angle) + 0.5 * math.cos(angle)
    assert low[0] <= corner_x <= high[0], (corner_x, low, high)
    assert low[2] <= corner_z <= high[2], (corner_z, low, high)
    print("[ok] yaw'li kutu AABB kapsayicisi (90 ve 45 derece)")


def test_clear_and_count() -> None:
    """clear/count/boxes erisimi tutarli calisir."""
    colliders = StaticColliders()
    colliders.add_box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))
    colliders.add_box((2.0, 0.0, 0.0), (3.0, 1.0, 1.0))
    assert colliders.count == 2
    assert len(colliders.boxes) == 2
    colliders.clear()
    assert colliders.count == 0
    assert colliders.boxes == ()
    print("[ok] clear/count/boxes")


def main() -> None:
    tests = (
        test_wall_push,
        test_corridor_passage,
        test_corner_push,
        test_inside_push,
        test_yawed_box_aabb,
        test_clear_and_count,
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
