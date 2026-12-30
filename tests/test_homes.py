import math
import unittest

from game import network, sim
from game.interaction import attached, through_wall
from game.layout import CAN_CAPS, FURNITURE, HOUSES, SLOTS, ground, stop
from game.physics import vehicle


class Homes(unittest.TestCase):
    def test_walk_in_and_out_but_not_through_windows(self):
        for n in (4, 7, 8, 13, 22, 31):
            with self.subTest(stop=n):
                w = sim.new_world(44)
                x, y, z, kind = stop(n, 44)
                sim.populate(w, n)
                w["zombies"].clear()
                p = w["people"]["0"] = sim.player("Ada")
                p.update(x=x, y=y, z=z+3.2, a=math.pi)
                for _ in range(100):
                    sim.tick(w, {"0": ["gas"]})
                self.assertGreater(p["z"], z+9)
                for _ in range(100):
                    sim.tick(w, {"0": ["brake"]})
                self.assertLess(p["z"], z+4)
                p.update(x=x+3.45, z=z+4)
                for _ in range(70):
                    sim.tick(w, {"0": ["gas"]})
                self.assertLess(p["z"], z+5.7)
                self.assertTrue(through_wall(w, p, (x+3.45, y+1, z+7)))
                self.assertTrue(through_wall(w, dict(p, x=x-7, z=z+9), (x-5, y+1, z+9)))
                if kind in HOUSES:
                    for a, b, _, _ in FURNITURE.values():
                        self.assertTrue(sim.blocked(w, x+a, z+b))

    def test_corner_clearance_on_bends(self):
        for seed in (17, 423, 44):
            for n in (22, 80, 304, 413, 688, 746, 916):
                x, y, z, _ = stop(n, seed)
                for dx in (-5.5, 5.5):
                    self.assertAlmostEqual(ground(x+dx, z+11.5, seed), y)

    def test_flat_houses_and_recoverable_parts(self):
        w = sim.new_world(44)
        w["items"].clear()
        for n in range(1, 251):
            sim.populate(w, n)
            x, y, z, kind = stop(n, 44)
            if kind in HOUSES:
                for dx in (-5.5, 0, 5.5):
                    for dz in (6.5, 9, 11.5):
                        self.assertAlmostEqual(ground(x+dx, z+dz, 44), y)
            c = w["cars"].get(str(n))
            if not c:
                continue
            parts = [o for o in w["items"].values() if o.get("salvage") == n]
            self.assertTrue(parts)
            self.assertCountEqual(c["parts"]+[o["slot"] for o in parts], SLOTS[c["model"]])
            for o in parts:
                self.assertEqual(o["model"], c["model"])
                self.assertFalse(sim.blocked(w, o["x"], o["z"]))
                self.assertGreater(math.hypot(o["x"]-x, o["z"]-z), 4)


class Transfer(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(44, 2)
        self.w["items"].clear()
        self.p = self.w["people"]["0"] = sim.player("Ada")
        self.p.update(x=0, z=-45, a=0, look=math.atan2(0.36-1.65, 2))
        self.p["hold"] = sim.item(self.w, "fuel", "truck", sim.held_position(self.p))
        self.held = self.w["items"][self.p["hold"]]
        self.held["amount"] = 0
        self.key = sim.item(self.w, "oil", "sedan", (0, 0, -47))
        self.other = self.w["items"][self.key]

    def test_take_then_send_and_stop(self):
        self.other["amount"] = 0.6
        sim.action(self.w, self.p, "fill")
        for _ in range(50):
            sim.tick(self.w, {"0": ["flow"]})
        self.assertAlmostEqual(self.held["amount"], 0.6)
        self.assertEqual(self.held["slot"], "oil")
        self.assertEqual(self.other["amount"], 0)
        sim.action(self.w, self.p, "fill")
        for _ in range(10):
            sim.tick(self.w, {"0": ["flow"]})
        self.assertGreater(self.other["amount"], 0)
        self.p["a"] = math.pi
        sim.tick(self.w, {"0": ["flow"]})
        self.assertNotIn("pour", self.p)
        self.assertAlmostEqual(self.held["amount"] + self.other["amount"], 0.6)

    def test_diesel_mix_capacity_and_pickup(self):
        self.held.update(amount=3, diesel=True)
        self.other.update(slot="fuel", amount=1)
        sim.action(self.w, self.p, "fill")
        self.assertNotIn("pour", self.p)
        self.assertIn("karıştırılamaz", self.p["msg"])
        self.other.update(diesel=True, amount=24.9)
        sim.action(self.w, self.p, "fill")
        sim.pour(self.w, self.p, 1)
        self.assertEqual(self.other["amount"], CAN_CAPS["fuel"])
        self.assertAlmostEqual(self.held["amount"], 2.9)
        self.other["amount"] = 0
        sim.action(self.w, self.p, "fill")
        self.w["people"]["1"] = dict(sim.player("Efe"), hold=self.key)
        sim.tick(self.w, {"0": ["flow"]})
        self.assertNotIn("pour", self.p)
        self.assertEqual(self.other["amount"], 0)

    def test_empty_can_accepts_oil_from_engine(self):
        self.w["items"].pop(self.key)
        c = self.w["cars"]["0"] = vehicle("poyraz", 0, 0, -45, True)
        c["open"]["trunk"] = 1
        x, y, z = attached(c, "oil")
        self.p.update(x=x, z=z+1.5, a=0, look=math.atan2(y-1.65, 1.5))
        sim.action(self.w, self.p, "fill")
        for _ in range(40):
            sim.tick(self.w, {"0": ["flow"]})
        sim.action(self.w, self.p, "fill")
        self.assertNotIn("pour", self.p)
        self.assertEqual(self.held["slot"], "oil")
        self.assertGreater(self.held["amount"], 0)
        self.assertAlmostEqual(c["oil"] + self.held["amount"], 4)

    def test_vehicle_fill_and_reuse(self):
        self.w["items"].pop(self.key)
        c = self.w["cars"]["0"] = vehicle("sedan", 0, 0, -45, True)
        x, y, z = attached(c, "fuel")
        self.p.update(x=x+1.65, z=z, a=-math.pi/2, look=math.atan2(y-1.65, 1.65))
        c.update(diesel=True, fuel=2)
        for expected in (0, 2):
            network.control(self.w, "0", [self.p["a"], self.p["look"], [], [["fill", 0]]])
            self.assertIn("pour", self.p)
            for _ in range(50):
                sim.tick(self.w, {"0": ["flow"]})
            self.assertAlmostEqual(c["fuel"], expected)
            self.assertAlmostEqual(self.held["amount"]+c["fuel"], 2)
            self.assertTrue(self.p["hold"])
            self.assertTrue(self.held["diesel"])
