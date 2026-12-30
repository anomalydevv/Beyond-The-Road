"""Rear service, test garage and long-route supply balance."""

import math
import unittest
from collections import Counter

from game import network, sim, survival
from game.interaction import attached
from game.layout import ENGINES, STOPS, stop
from game.physics import vehicle


class Poyraz(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(44)
        self.p = self.w["people"]["0"] = sim.player("Ada")
        self.p.update(x=0, z=-51.4, a=math.pi)

    def face(self, c, slot):
        x, y, z = attached(c, slot)
        p = self.p
        p["a"] = math.atan2(x - p["x"], p["z"] - z)
        p["look"] = math.atan2(y - p["height"] - p["y"], math.hypot(x - p["x"], z - p["z"]))

    def test_rear_engine_service(self):
        w, p = self.w, self.p
        c = w["cars"]["0"] = vehicle("poyraz", 0, 0, -55, True)
        self.face(c, "motor")
        self.assertNotEqual(sim.aim(w, p), ("car", "0", "motor"))
        self.face(c, "trunk")
        sim.action(w, p, "use")
        for _ in range(60):
            sim.tick(w, {})
        self.assertEqual(c["open"]["trunk"], 1)
        self.face(c, "motor")
        sim.action(w, p, "remove")
        self.assertNotIn("motor", c["parts"])
        self.assertEqual(w["items"][p["hold"]]["cylinders"], 12)
        sim.action(w, p, "use")
        self.assertIn("motor", c["parts"])
        sim.test_supply(w, p, "oil")
        self.face(c, "oil")
        sim.action(w, p, "fill")
        sim.tick(w, {"0": ["flow"]})
        self.assertGreater(c["oil"], 4)
        sim.action(w, p, "fill")
        self.assertNotIn("pour", p)

    def test_rocket_switch(self):
        w, p = self.w, self.p
        sim.test_supply(w, p, "rocket_car")
        key, c = next((k, c) for k, c in w["cars"].items() if c["model"] == "poyraz")
        p.update(car=key, seat="seat_0")
        rockets = [o for o in w["items"].values() if o["slot"] == "rocket"]
        self.assertEqual(len(rockets), 2)
        c.update(speed=4, gear=1, running=True)
        sim.tick(w, {})
        self.assertTrue(all(o["weld"][1] == key for o in rockets))
        network.control(w, "0", [c["a"], 0, [], [["power", 0]]])
        sim.tick(w, {})
        self.assertTrue(all("launch" in o and "weld" not in o for o in rockets))
        for _ in range(170):
            sim.tick(w, {})
        self.assertFalse(any(o["slot"] == "rocket" for o in w["items"].values()))

    def test_start_and_route_balance(self):
        w = self.w
        motor = next(o for o in w["items"].values() if o["slot"] == "motor")
        self.assertEqual(motor["cylinders"], min(ENGINES))
        self.assertLess(motor["health"], 100)
        w["items"].clear()
        kinds = set()
        for n in range(1, 1001):
            kind = stop(n, w["seed"])[3]
            kinds.add(kind)
            before = w["serial"]
            sim.populate(w, n)
            batch = [w["items"][str(i)] for i in range(before, w["serial"])]
            if kind == 0:
                self.assertEqual({o.get("diesel") for o in batch if o["slot"] == "fuel"}, {True, False})
            if kind not in (1, 2, 4):
                self.assertNotIn("motor", [o["slot"] for o in batch if not o.get("salvage")])
            if kind in (5, 8):
                self.assertIn("food", [o["slot"] for o in batch])
            after = w["serial"]
            sim.populate(w, n)
            self.assertEqual(w["serial"], after)
        self.assertEqual(kinds, set(range(len(STOPS))))
        loose = [o for o in w["items"].values() if not o.get("salvage")]
        parts = Counter(o["slot"] for o in loose)
        motors = Counter(o["cylinders"] for o in loose if o["slot"] == "motor")
        self.assertEqual(set(motors), set(ENGINES))
        self.assertLess(motors[12] + motors[16], motors[8])
        self.assertTrue(set(survival.GUNS).issubset(parts))
        self.assertLess(parts["motor"], 120)
        self.assertGreater(parts["food"], 500)
        self.assertGreater(parts["fuel"], 300)
        self.assertLess(sum(parts[k] for k in survival.GUNS), 125)
        cars = Counter(c["model"] for c in w["cars"].values())
        self.assertTrue(0 < cars["poyraz"] < cars["sport"] < 60)
