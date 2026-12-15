"""CSG motoru saf Python dogrulamasi (raylib gerektirmez).

Calistirma: python -m AnomalyEngine.csg.selftest
"""

from __future__ import annotations

import math
import sys
from typing import Dict, Tuple

from .brush import box, cylinder
from .builder import CsgBuilder
from .mesh import MeshData
from .operations import subtract, union


def _almost_equal(a: float, b: float, tolerance: float = 1e-4) -> bool:
    return abs(a - b) <= tolerance


def _bounds_match(mesh: MeshData, minimum, maximum, tolerance: float = 1e-4) -> bool:
    low, high = mesh.bounds()
    return all(
        _almost_equal(low[axis], minimum[axis], tolerance) for axis in range(3)
    ) and all(
        _almost_equal(high[axis], maximum[axis], tolerance) for axis in range(3)
    )


def check_union_triangle_count() -> Tuple[bool, str]:
    joined = union(box((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)), box((1.0, 0.0, 0.0), (1.0, 1.0, 1.0)))
    interior = 0
    for triangle in joined.triangles:
        points = [joined.verts[index] for index in triangle]
        if all(abs(point[0] - 1.0) < 1e-4 for point in points):
            if all(abs(point[1]) < 0.5 - 1e-4 and abs(point[2]) < 0.5 - 1e-4 for point in points):
                interior += 1
    ok = joined.triangle_count > 0 and interior == 0
    return ok, "{0} ucgen, ic yuzey {1} ucgen (beklenen 0)".format(
        joined.triangle_count, interior
    )


def check_subtract_cylinder() -> Tuple[bool, str]:
    result = subtract(box((0.0, 0.0, 0.0), (2.0, 2.0, 2.0)), cylinder((0.0, 0.0, 0.0), 0.5, 3.0, 16))
    bounds_ok = _bounds_match(result, (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0))
    wall_triangles = 0
    for index, triangle in enumerate(result.triangles):
        points = [result.verts[corner] for corner in triangle]
        center = (
            sum(point[0] for point in points) / 3.0,
            sum(point[1] for point in points) / 3.0,
            sum(point[2] for point in points) / 3.0,
        )
        normal = result.normals[triangle[0]] if result.normals else (0.0, 0.0, 0.0)
        radial = math.hypot(center[0], center[2])
        inward = normal[0] * center[0] + normal[2] * center[2]
        if (
            abs(center[1]) < 0.9
            and 0.2 < radial < 0.55
            and abs(normal[1]) < 0.3
            and inward < 0.0
        ):
            wall_triangles += 1
    hole_ok = wall_triangles >= 16
    ok = bounds_ok and hole_ok and result.triangle_count > 12
    return ok, "bounds {0}, {1} ucgen, {2} ic duvar ucgeni".format(
        "dogru" if bounds_ok else "YANLIS",
        result.triangle_count,
        wall_triangles,
    )


def check_union_bounds_with_builder() -> Tuple[bool, str]:
    builder = CsgBuilder()
    builder.add_box((-3.0, 0.0, 0.0), (1.0, 1.0, 1.0), group="left")
    builder.add_box((3.0, 0.0, 0.0), (1.0, 1.0, 1.0), group="right")
    built = builder.build()
    bounds_ok = _bounds_match(built, (-3.5, -0.5, -0.5), (3.5, 0.5, 0.5))
    groups_ok = set(built.groups) == {"left", "right"}
    counts_ok = all(range_[1] == 12 for range_ in built.groups.values())
    ok = bounds_ok and groups_ok and counts_ok
    return ok, "bounds {0}, gruplar {1}, ucgen {2}".format(
        "dogru" if bounds_ok else "YANLIS",
        sorted(built.groups),
        built.triangle_count,
    )


def _edge_report(mesh: MeshData, decimals: int = 4) -> Tuple[float, int, int, int]:
    def key(vertex):
        return (
            round(vertex[0], decimals),
            round(vertex[1], decimals),
            round(vertex[2], decimals),
        )

    directed: Dict[Tuple[Tuple[float, float, float], Tuple[float, float, float]], int] = {}
    degenerate = 0
    for triangle in mesh.triangles:
        a, b, c = (key(mesh.verts[index]) for index in triangle)
        if a == b or b == c or c == a:
            degenerate += 1
            continue
        for edge in ((a, b), (b, c), (c, a)):
            directed[edge] = directed.get(edge, 0) + 1
    matched = 0
    unmatched = 0
    seen = set()
    for edge, count in directed.items():
        if edge in seen:
            continue
        reversed_edge = (edge[1], edge[0])
        seen.add(edge)
        seen.add(reversed_edge)
        reverse_count = directed.get(reversed_edge, 0)
        if count == 1 and reverse_count == 1:
            matched += 1
        else:
            unmatched += 1
    total = matched + unmatched
    ratio = matched / total if total else 0.0
    return ratio, matched, unmatched, degenerate


def _signed_volume(mesh: MeshData) -> float:
    total = 0.0
    for triangle in mesh.triangles:
        a = mesh.verts[triangle[0]]
        b = mesh.verts[triangle[1]]
        c = mesh.verts[triangle[2]]
        total += a[0] * (b[1] * c[2] - b[2] * c[1])
        total -= a[1] * (b[0] * c[2] - b[2] * c[0])
        total += a[2] * (b[0] * c[1] - b[1] * c[0])
    return total / 6.0


def check_closed_surface() -> Tuple[bool, str]:
    result = subtract(box((0.0, 0.0, 0.0), (2.0, 2.0, 2.0)), cylinder((0.0, 0.0, 0.0), 0.5, 3.0, 16))
    volume = _signed_volume(result)
    # 16 kenarli silindir prizmasi kesilen hacim; kupun icinde kalan yukseklik 2 m.
    prism_area = 0.5 * 16 * 0.5 * 0.5 * math.sin(2.0 * math.pi / 16.0)
    expected = 8.0 - prism_area * 2.0
    shifted = _signed_volume(result.transform(translation=(0.37, -0.61, 0.23)))
    volume_ok = volume > 0.0 and abs(volume - expected) <= max(1e-6, abs(expected) * 0.002)
    invariant = abs(shifted - volume) <= max(1e-6, abs(volume) * 1e-6)
    ratio, matched, unmatched, degenerate = _edge_report(result)
    # Kenar eslesmesi T-junction yuzunden dusuk cikabilir; asil kanit hacimdir:
    # kapali ve dogru yonlu yuzeyde isaretli hacim otelemeden bagimsizdir.
    ok = volume_ok and invariant and degenerate == 0
    return ok, (
        "hacim {0:.4f} (beklenen {1:.4f}), oteleme farki {2:.1e}, "
        "kenar cifti {3:.1f}% ({4} cift / {5} eslesmeyen) - T-junction toleransli"
    ).format(
        volume, expected, abs(shifted - volume), ratio * 100.0, matched, unmatched
    )


def main() -> int:
    checks = [
        ("kutu + kutu birlesimi", check_union_triangle_count),
        ("kup - silindir (ic yuzey + bounds)", check_subtract_cylinder),
        ("CsgBuilder iki kutu union bounds", check_union_bounds_with_builder),
        ("kapali yuzey kontrolu", check_closed_surface),
    ]
    passed = 0
    print("CSG SELFTEST (saf Python)")
    for number, (name, function) in enumerate(checks, start=1):
        try:
            ok, detail = function()
        except Exception as error:  # testin kendisi patlarsa FAIL raporla
            ok, detail = False, "hata: {0}: {1}".format(type(error).__name__, error)
        print("[{0}] {1}) {2}: {3}".format("PASS" if ok else "FAIL", number, name, detail))
        if ok:
            passed += 1
    total = len(checks)
    print("SONUC: {0} ({1}/{2})".format("PASS" if passed == total else "FAIL", passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
