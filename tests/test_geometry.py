"""Regression checks for metre-scale alignment in all vehicle families."""

import unittest
from math import cos, hypot, isfinite, sin

from game import art, haul, vehicles
from game.actors import person
from game.layout import (
    FLUIDS,
    HATCH,
    LEAVES,
    MODELS,
    CAR_SLOTS,
    PROFILE,
    SLOTS,
    cabin,
    ground,
    hinged_pose,
    leaf,
    panel,
    panel_center,
    stop,
    world,
)
from game.mesh import Geo, cross, sub
from game.physics import vehicle
from game.render import Scene, resting


def points(g):
    values = iter(g.v)
    return zip(values, values, values)


def vertices(g, sign=1):
    return {(round(sign * x, 4), round(y, 4), round(z, 4)) for x, y, z in points(g)}


class BarePanel(Geo):
    # Plates and badges are readable in the same direction on both sides.
    def lettering(self, *args, **kwargs):
        pass


class Geometry(unittest.TestCase):
    def test_mirrored_pairs_and_attachment_points(self):
        for model, slots in CAR_SLOTS.items():
            for k in ("wheel", "lamp", "door"):
                for j in (0, 2):
                    a, b = f"{k}_{j}", f"{k}_{j + 1}"
                    if a not in slots:
                        self.assertNotIn(b, slots)
                        continue
                    with self.subTest(model=model, slot=a):
                        x, y, z = slots[a]
                        self.assertEqual((-x, y, z), slots[b])
                        self.assertSetEqual(
                            vertices(art.component(model, a), -1), vertices(art.component(model, b))
                        )
            for label, render in (("nose", vehicles.fascia), ("roof", vehicles.upper)):
                with self.subTest(model=model, area=label):
                    g = BarePanel()
                    render(g, model)
                    self.assertSetEqual(vertices(g), vertices(g, -1))
            for front in (False, True):
                g = BarePanel()
                vehicles.lid(g, model, front)
                self.assertSetEqual(vertices(g), vertices(g, -1))
            for j in (-1, 1):
                a, b = Geo(), Geo()
                vehicles.arch(a, model, -1, j)
                vehicles.arch(b, model, 1, j)
                self.assertSetEqual(vertices(a, -1), vertices(b))
            self.assertSetEqual(
                vertices(art.component(model, "rear")), vertices(art.component(model, "rear"), -1)
            )

    def test_axles_clearance_and_scale(self):
        for model, slots in CAR_SLOTS.items():
            _, width, length, *_ = MODELS[model]
            for i in range(4):
                with self.subTest(model=model, wheel=i):
                    slot = "wheel_" + str(i)
                    x, y, z = slots[slot]
                    self.assertAlmostEqual(abs(x), width * 0.45)
                    self.assertAlmostEqual(abs(z), length * 0.315)
                    g = art.component(model, slot)
                    self.assertAlmostEqual(min(g.v[1::3]) + y, 0, places=5)
                    radius = max(hypot(v, w) for _, v, w in points(g))
                    self.assertAlmostEqual(radius, 0.49 if model == "truck" else 0.36, places=5)
                    self.assertLess(radius, 0.55 if model == "truck" else 0.404)
                    self.assertLess(len(vehicles.road_wheel(model, slot).v), len(g.v) * 0.16)
            for k in ("battery", "radiator", "motor"):
                top = slots[k][1] + max(art.component(model, k).v[1::3])
                self.assertLess(top, slots["hood"][1] - 0.061, (model, k, top))
            # A seated player has a clear sightline above the dashboard and below the headliner.
            eye = slots["seat_0"][1] + 0.873
            self.assertGreater(eye, slots["glass"][1] + 0.17)
            self.assertLess(eye, cabin(model)[2] - 0.085)

    def test_openings_follow_hinges(self):
        for m, slots in CAR_SLOTS.items():
            c = vehicle(m, 5, 0, 12, True)
            c["a"] = 0.731
            _f, _e, h = cabin(m)
            for fraction in (0, 0.2, 0.5, 0.8, 1):
                c["open"].update(hood=fraction, trunk=fraction)
                for k in slots:
                    if k.startswith("door"):
                        u, _, v = slots[k]
                        angle = fraction * (1.28 if u < 0 else -1.28)
                        length = PROFILE[m][3]
                        x, _, z = world(c, u - sin(angle) * length * 0.5, 0, v + cos(angle) * length * 0.5)
                        px, pz, _, span, yaw = panel(c, k, fraction)
                        self.assertAlmostEqual(x, px)
                        self.assertAlmostEqual(z, pz)
                        self.assertEqual(length, span)
                        self.assertAlmostEqual(yaw, c["a"] + angle)
                if m in HATCH:
                    _, y, z, a = hinged_pose(c, "rear")
                    dy, dz = h - 0.049 - PROFILE[m][2], -PROFILE[m][1]
                    _, hy, hz = slots["trunk"]
                    self.assertAlmostEqual(y + dy * cos(a) - dz * sin(a), hy, delta=0.0011)
                    self.assertAlmostEqual(z + dy * sin(a) + dz * cos(a), hz, delta=0.0011)
            self.assertGreater(panel_center(c, "hood")[1], slots["hood"][1] + 0.45)
            _, ty, tz = panel_center(c, "trunk")
            if m == "pickup":
                self.assertGreater(tz, MODELS[m][2] / 2 + 0.15)
                self.assertLess(ty, 0.60)
            elif m in ("sport", "poyraz"):
                # The low deck hinges at the foot of the back glass, below the roof.
                half = (MODELS[m][2] / 2 - _e) / 2
                self.assertAlmostEqual(ty, slots["trunk"][1] + half * sin(1.22))
                self.assertAlmostEqual(tz, _e + half * cos(1.22))
                self.assertGreater(ty + half * sin(1.22), 1.72)
            else:
                self.assertGreater(ty, 1.38)
            if m not in HATCH:
                self.assertEqual(hinged_pose(c, "rear")[:3], slots["rear"])

    def assert_mesh(self, g):
        self.assertTrue(g.v)
        self.assertEqual(len(g.v) % 9, 0)
        self.assertEqual(len(g.n), len(g.v))
        self.assertEqual(len(g.c) * 3, len(g.v) * 4)
        self.assertTrue(all(isfinite(a) for a in g.v))
        pts = points(g)
        for a, b, c in zip(pts, pts, pts):
            self.assertGreater(hypot(*cross(sub(b, a), sub(c, a))), 1e-10, (a, b, c))
        for i in range(0, len(g.n), 9):
            self.assertAlmostEqual(hypot(*g.n[i : i + 3]), 1, places=5)

    def test_surfaces_and_item_ground_contact(self):
        for m, slots in SLOTS.items():
            for detail in (True, False):
                with self.subTest(model=m, body=detail):
                    self.assert_mesh(art.chassis(m, detail))
            for s in (*slots, *FLUIDS):
                with self.subTest(model=m, part=s):
                    g = art.component(m, s)
                    self.assert_mesh(g)
                    x, _, z, offset, _, _ = resting(g)
                    self.assertAlmostEqual(min(g.v[1::3]) + offset, 0)
                    self.assertAlmostEqual(max(g.v[::3]) - x, x - min(g.v[::3]))
                    self.assertAlmostEqual(max(g.v[2::3]) - z, z - min(g.v[2::3]))
        for draw in (art.garage, vehicles.steering, lambda: person(True), lambda: person(False)):
            self.assert_mesh(draw())
        for k in LEAVES:
            self.assert_mesh(art.door_geo(k))
        for i in (0, 1, 2):
            self.assert_mesh(art.desert(-2, 44, i))
        for t in (0, 0.4, 1):
            self.assertAlmostEqual(leaf("drawer", t)[0], 11)
            self.assertAlmostEqual(leaf("left", t)[0], -leaf("right", t)[0])
            self.assertAlmostEqual(leaf("left", t)[1], leaf("right", t)[1])

    def test_tractor_and_supplies(self):
        for v in (4, 8, 12, 16):
            self.assert_mesh(art.component("truck", "motor", v))
        self.assert_mesh(art.component("truck", "sandpaper"))
        for attached in (False, True):
            self.assert_mesh(haul.flatbed(attached))
            self.assertEqual(vertices(haul.tyre(-1, attached), -1), vertices(haul.tyre(1, attached)))
        for phase in range(12):
            self.assert_mesh(person(False, phase))
        # The leading corner stays behind both exhaust stacks at full articulation.
        for step in range(78):
            a = step / 100
            front = haul.FIFTH - (3.57 + haul.KINGPIN) * cos(a) - 1.25 * sin(a)
            self.assertGreater(front, 1.82)

    def test_parking_pads(self):
        for seed in (44, 5, 831):
            for n in range(-20, 21):
                if not n:
                    continue
                x, y, z, _ = stop(n, seed)
                for dx in (-4, 0, 4):
                    for dz in (-2.6, 0, 2.6):
                        self.assertAlmostEqual(ground(x + dx, z + dz, seed), y)

    def test_adaptive_rendering(self):
        scene = Scene.__new__(Scene)
        scene.profile = None
        settings = {"detail": 1, "adaptive": True}
        for _ in range(48):
            scene.adjust_quality(0.036, settings)
        self.assertEqual(scene.scale_step, 2)
        for _ in range(240):
            scene.adjust_quality(1 / 60, settings)
        self.assertEqual(scene.scale_step, 1)
        scene.adjust_quality(0.05, dict(settings, adaptive=False))
        self.assertEqual(scene.scale_step, 0)

    def test_incremental_sections_are_identical(self):
        g = art.desert(-2, 714, 1)
        steps = list(art.desert_steps(-2, 714, 1))
        self.assertGreater(len(steps), 40)
        self.assertEqual(g.v, steps[-1].v)
        self.assertEqual(g.c, steps[-1].c)


if __name__ == "__main__":
    unittest.main()
