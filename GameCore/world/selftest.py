"""Saf Python dogrulama: `python -m GameCore.world.selftest`.

raylib/CsgModel gerektirmez (surface=None ile yalnizca matematik ve mesh
verisi test edilir). Cikis kodu 0 = tum testler gecti.
"""

from __future__ import annotations

import math
import time

from .powerlines import POLE_SPACING, PowerLines, WIRE_SEGMENTS
from .road import Road
from .scatter import BUSH_COUNT, CACTUS_COUNT, GRASS_COUNT, ROCK_COUNT, Scatter
from .terrain import CHUNK_SIZE, GRID_COUNT, MAX_HEIGHT, Terrain


def _world(seed: int = 1337):
    road = Road(seed)
    terrain = Terrain(road, seed)
    return road, terrain


def test_road_continuity() -> None:
    road, _terrain = _world()
    max_slope = road.a1 * road.f1 + road.a2 * road.f2
    previous = road.center_x(-2500.0)
    for step in range(-2500, 2501):
        z = float(step)
        current = road.center_x(z)
        assert math.isfinite(current)
        assert abs(current - previous) <= max_slope + 1e-9, "yol merkezi sicramamali"
        assert abs(current) <= road.a1 + road.a2 + 1e-9, "merkez genlik siniri"
        previous = current

    for step in range(-800, 801, 13):
        z = float(step)
        dx, dz = road.tangent(z)
        assert abs(dx * dx + dz * dz - 1.0) < 1e-9, "teget birim olmali"
        assert abs(dz - math.cos(math.radians(road.yaw_at(z)))) < 1e-9, "yaw tegete uymali"
        assert road.distance_to_road(road.center_x(z), z) == 0.0, "merkez yol uzerinde"

    for step in range(-400, 401, 29):
        z = float(step)
        slope = road.slope_at(z)
        nx, nz = road.lateral_at(z, slope)
        distance = 12.5
        x = road.center_x(z) + nx * (3.5 + distance)
        probe_z = z + nz * (3.5 + distance)
        measured = road.distance_to_road(x, probe_z)
        assert abs(measured - distance) < 0.6, (measured, distance)
    print("[ok] yol surekli, teget birim, mesafe fonksiyonu tutarli")


def test_terrain_corridor() -> None:
    road, terrain = _world()
    for step in range(-1200, 1201, 31):
        z = float(step)
        assert terrain.height_at(road.center_x(z), z) == 0.0, "yol koridoru tam duz"
        for offset in (-3.0, -1.5, 0.0, 1.5, 3.0):
            assert terrain.height_at(road.center_x(z) + offset, z) == 0.0

    peak = 0.0
    for cx in range(-4, 5):
        for cz in range(-4, 5):
            for i in range(0, GRID_COUNT, 4):
                for j in range(0, GRID_COUNT, 4):
                    x = cx * CHUNK_SIZE + i * 2.0
                    z = cz * CHUNK_SIZE + j * 2.0
                    height = terrain.height_at(x, z)
                    assert abs(height) <= MAX_HEIGHT + 1e-9, height
                    peak = max(peak, height)
    assert peak > 0.05, "yol disinda kum tepeleri olusmali"
    print("[ok] zemin yol koridorunda 0, disarida +/-0.35 m icinde (tepe %.2f)" % peak)


def test_chunk_seed_determinism() -> None:
    road, terrain = _world()
    first = Scatter(None, road, terrain.height_at, 1337)
    second = Scatter(None, road, terrain.height_at, 1337)
    other = Scatter(None, road, terrain.height_at, 4242)
    keys = [(0, 0), (3, -2), (-2, 5), (7, 7)]
    identical = True
    differs = False
    for key in keys:
        a = first.for_chunk(*key)
        b = second.for_chunk(*key)
        c = other.for_chunk(*key)
        if (a.cacti, a.rocks, a.bushes, a.grass) != (b.cacti, b.rocks, b.bushes, b.grass):
            identical = False
        if (a.cacti, a.rocks, a.bushes, a.grass) != (c.cacti, c.rocks, c.bushes, c.grass):
            differs = True
    assert identical, "ayni seed + ayni chunk ayni ornekleri vermeli"
    assert differs, "farkli seed farkli yerlesim uretmeli"

    power_a = PowerLines(road, terrain.height_at, 1337)
    power_b = PowerLines(road, terrain.height_at, 1337)
    for index in range(-40, 41):
        assert power_a.pole_item(index) == power_b.pole_item(index)
    print("[ok] chunk seed determinizmi (scatter + direk) dogru")


def test_scatter_rules() -> None:
    road, terrain = _world()
    scatter = Scatter(None, road, terrain.height_at, 1337)
    limits = (
        ("cacti", CACTUS_COUNT),
        ("rocks", ROCK_COUNT),
        ("bushes", BUSH_COUNT),
        ("grass", GRASS_COUNT),
    )
    for cx in range(-3, 4):
        for cz in range(-3, 4):
            samples = scatter.for_chunk(cx, cz)
            for name, bounds in limits:
                items = getattr(samples, name)
                assert bounds[0] <= len(items) <= bounds[1], (name, len(items))
                for item in items:
                    x, z = item[0], item[2]
                    assert road.distance_to_road(x, z) >= 8.0 - 1e-9, (name, x, z)
                    assert math.hypot(x, z) >= 26.0 - 1e-9, (name, x, z)
    print("[ok] scatter sayilari ve yol/ev mesafe kurallari dogru")


def test_pole_spacing() -> None:
    road, terrain = _world()
    power = PowerLines(road, terrain.height_at, 1337)
    poles = {}
    for cz in range(-8, 9):
        for pole in power.poles_in_chunk(0, cz):
            poles[round(pole[2] / 1e-3)] = pole
    ordered = [poles[key] for key in sorted(poles)]
    assert len(ordered) >= 20, len(ordered)
    for previous, current in zip(ordered, ordered[1:]):
        gap = math.hypot(current[0] - previous[0], current[2] - previous[2])
        assert 32.5 <= gap <= 37.5, gap

    tilted = 0
    for index in range(-200, 201):
        pole = power.pole_item(index)
        x, _y, z, _yaw, tilt_x, tilt_z = pole
        assert abs(road.distance_to_road(x, z) - 6.0) < 0.3, "direk yoldan ~6 m uzakta"
        for tilt in (tilt_x, tilt_z):
            assert tilt == 0.0 or 3.0 - 1e-9 <= abs(tilt) <= 5.0 + 1e-9, tilt
        if tilt_x != 0.0:
            tilted += 1
    fraction = tilted / 401.0
    assert 0.10 <= fraction <= 0.30, fraction

    segments = power.wire_segments(power.pole_item(0), power.pole_item(1))
    assert len(segments) == 2 * WIRE_SEGMENTS, len(segments)
    first_wire = segments[:WIRE_SEGMENTS]
    start = first_wire[0][0]
    end = first_wire[-1][1]
    middle = first_wire[1][1]
    average_end = (start[1] + end[1]) * 0.5
    assert 0.30 <= average_end - middle[1] <= 0.70, "catenary sarkmasi ~0.5 m"
    for za, zb in ((a[2], b[2]) for a, b in ((s[0], s[1]) for s in first_wire)):
        assert za <= zb + 1e-9
    chunk_wires = power.wire_segments_in_chunk(0, 0)
    assert chunk_wires, "chunk 0,0 tel icermeli"
    print("[ok] direk araligi 35 m, {:.0f} yamukluk, teller sarkik".format(fraction * 100))


def test_meshes() -> None:
    road, terrain = _world()
    terrain_mesh = terrain.mesh_for_chunk(0, 0)
    assert len(terrain_mesh.verts) == GRID_COUNT * GRID_COUNT
    assert terrain_mesh.triangle_count == (GRID_COUNT - 1) ** 2 * 2
    assert "sand" in terrain_mesh.groups
    minimum, maximum = terrain_mesh.bounds()
    assert abs(minimum[0]) < 1e-9 and abs(minimum[2]) < 1e-9
    assert abs(maximum[0] - CHUNK_SIZE) < 1e-9 and abs(maximum[2] - CHUNK_SIZE) < 1e-9
    assert -MAX_HEIGHT - 1e-9 <= minimum[1] and maximum[1] <= MAX_HEIGHT + 1e-9
    for normal in terrain_mesh.normals:
        assert normal[1] > 0.0, "zemin normalleri yukari bakmali"

    road_mesh = road.strip_mesh(0, 0)
    assert road_mesh.triangle_count > 0
    assert set(road_mesh.groups) == {"asphalt", "edge"}
    road_min, road_max = road_mesh.bounds()
    assert -1.0 <= road_min[2] and road_max[2] <= CHUNK_SIZE + 1.0
    assert abs(road_min[1] - 0.02) < 1e-9 or abs(road_max[1] - 0.02) < 1e-9
    for normal in road_mesh.normals:
        assert abs(normal[1] - 1.0) < 1e-9
    print("[ok] zemin/yol mesh boyutlari, gruplari ve normalleri dogru")


def test_mesh_performance() -> None:
    road, terrain = _world()
    terrain.mesh_for_chunk(1, 1)
    road.strip_mesh(1, 1)
    started = time.perf_counter()
    terrain.mesh_for_chunk(2, 2)
    terrain_ms = (time.perf_counter() - started) * 1000.0
    started = time.perf_counter()
    road.strip_mesh(2, 2)
    road_ms = (time.perf_counter() - started) * 1000.0
    assert terrain_ms < 45.0, "zemin mesh uretimi cok yavas: %.1f ms" % terrain_ms
    assert road_ms < 15.0, "yol mesh uretimi cok yavas: %.1f ms" % road_ms
    print("[ok] mesh uretimi: zemin %.1f ms, yol %.1f ms (hedef <~30 ms)" % (terrain_ms, road_ms))


def main() -> None:
    test_road_continuity()
    test_terrain_corridor()
    test_chunk_seed_determinism()
    test_scatter_rules()
    test_pole_spacing()
    test_meshes()
    test_mesh_performance()
    print("TUM TESTLER GECTI")


if __name__ == "__main__":
    main()
