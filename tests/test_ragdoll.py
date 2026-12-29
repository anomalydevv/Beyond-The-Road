import json
import math
import random
import unittest

from game import network, ragdoll, survival, weapons
from game.actors import palette
from game.physics import STEP, vehicle
from game.sim import new_world, player
from game.vehicles import component


class FallenTests(unittest.TestCase):
    def setUp(self):
        w = self.w = new_world(44)
        w["people"]["0"] = player("Ada")
        w["cars"]["0"] = vehicle("truck", 0, 0, 0, True)
        survival.spawn(w, 1, 4, -5.2, random.Random(1))

    def test_impact_sleep_and_expiry(self):
        w = self.w
        w["cars"]["0"]["speed"] = 14
        survival.enemies(w, STEP)
        self.assertNotIn("1.0", w["zombies"])
        self.assertIn("1.0", w["bodies"])
        for tick in range(1, ragdoll.SETTLE + 1):
            w["tick"] = tick
            ragdoll.advance(w)
            if tick == 18:
                w = json.loads(json.dumps(w))
        b = w["bodies"]["1.0"]
        self.assertNotIn("prev", b)
        self.assertLess(b["nodes"][2][2], -1)
        for point, radius in zip(b["nodes"], ragdoll.RADII):
            self.assertGreaterEqual(point[1], radius - 0.001)
        rows = palette(ragdoll.fallen_pose(b["nodes"]))
        self.assertEqual(len(rows), 54)
        self.assertTrue(all(math.isfinite(v) for row in rows for v in row))
        frozen = json.dumps(b)
        w["tick"] = ragdoll.LIFETIME - 1
        ragdoll.advance(w)
        self.assertEqual(frozen, json.dumps(w["bodies"]["1.0"]))
        w["tick"] += 1
        ragdoll.advance(w)
        self.assertFalse(w["bodies"])

    def test_local_network_filter(self):
        w = self.w
        ragdoll.fall(w, "1.0", 0, 2)
        p = w["people"]["0"]
        self.assertNotIn("prev", network.snapshot(w, p)["bodies"]["1.0"])
        p["x"] = 150
        self.assertFalse(network.snapshot(w, p)["bodies"])

    def test_weapon_geometry_matches_flash(self):
        for k in survival.GUNS:
            mesh = component("sedan", k)
            self.assertAlmostEqual(min(mesh.v[2::3]), -weapons.MUZZLE[k] - 0.002, places=4)
            self.assertEqual(len(mesh.v), len(mesh.n))
            self.assertEqual(len(mesh.c) * 3, len(mesh.v) * 4)
            self.assertIn(weapons.STEEL, mesh.c[3::4])
