import math
import unittest
from random import Random

from game import devices, haul, network, sim, survival
from game.layout import MODELS, ground, stop
from game.physics import vehicle


class Workshop(unittest.TestCase):
    def setUp(self):
        self.w = w = sim.new_world(47, 4)
        self.p = w["people"]["0"] = sim.player("Ali")
        self.p.update(x=0, y=0, z=-55)
        w["items"].clear()

    def walk(self, key, steps):
        for _ in range(steps):
            sim.tick(self.w, {"0": [key]})

    def test_ramp(self):
        w, p = self.w, self.p
        t = w["trailers"]["2"]
        x, y, z = t["x"], t["y"], t["z"]
        p.update(x=x, z=z + 10.2, y=y)
        self.walk("gas", 99)
        self.assertGreater(p["z"], z + 5)
        p.update(x=x + 2.5, z=z + 6.1)
        sim.action(w, p, "ramp")
        self.assertTrue(t["ramp"], p["msg"])
        self.walk("left", 28)
        self.assertGreater(p["x"], x + 1.3)
        p.update(x=x, z=z + 11)
        self.walk("gas", 50)
        self.assertTrue(y + 0.4 < p["y"] < y + 1.15, p)
        sim.action(w, p, "ramp")
        self.assertTrue(t["ramp"])
        self.walk("gas", 70)
        self.assertAlmostEqual(p["y"], y + haul.DECK, places=2)
        key = p["hold"] = sim.item(w, "food", "sedan", sim.held_position(p))
        sim.action(w, p, "drop")
        self.assertEqual(w["items"][key]["cargo"], "2")
        self.assertAlmostEqual(w["items"][key]["y"], p["y"], places=2)
        sim.action(w, p, "secure")
        self.assertFalse(t["vehicle"])
        sim.action(w, p, "ramp")
        self.assertFalse(t["ramp"], p["msg"])
        self.walk("brake", 55)
        self.assertLess(p["z"], z + 5)
        sim.action(w, p, "ramp")
        self.assertTrue(t["ramp"], p["msg"])
        self.walk("brake", 135)
        self.assertGreater(p["z"], z + 10)
        self.assertAlmostEqual(p["y"], ground(x, p["z"], w["seed"]), places=2)

    def test_exit_door(self):
        w, p = self.w, self.p
        for m in MODELS:
            c = w["cars"]["0"] = vehicle(m, 0, 0, -55, True)
            sim.enter(w, p, "0")
            sim.action(w, p, "enter")
            self.assertEqual(p["car"], "0")
            self.walk("", 75)
            sim.action(w, p, "enter")
            self.assertFalse(p["car"], (m, p["msg"], c["open"]))
            self.assertLess(p["x"], 0)

    def test_market(self):
        w, p = self.w, self.p
        sim.action(w, p, "trade", 0)
        self.assertFalse(p["hold"])
        x, y, z, _ = stop(1, w["seed"])
        p.update(x=x, y=y, z=z + 5.85, a=math.pi)
        self.walk("gas", 50)
        self.assertTrue(devices.counter(w, p))
        p["cash"] = 800  # Fund the paid jet purchase explicitly.
        network.control(w, "0", [0, 0, [], [["trade", 2]]])
        self.assertEqual(w["items"][p["hold"]]["slot"], "jet")
        self.assertEqual(p["cash"], 510)
        sim.action(w, p, "trade", -1)
        self.assertEqual(p["cash"], 655)
        self.assertFalse(p["hold"])
        p["cash"] = 0
        sim.action(w, p, "trade", 2)
        self.assertFalse(p["hold"])
        sim.action(w, p, "trade", 99)
        self.assertFalse(p["hold"])

    def mount(self, slot, x, y, z):
        w, p = self.w, self.p
        key = p["hold"] = sim.item(w, slot, "sedan", (x, y, z))
        sim.action(w, p, "weld")
        self.assertFalse(p["hold"], p["msg"])
        return w["items"][key]

    def look(self, o):
        p = self.p
        p["a"] = math.atan2(o["x"] - p["x"], p["z"] - o["z"])
        p["look"] = math.atan2(o["y"] - p["y"] - p["height"], sim.dist(o, p))

    def test_switch(self):
        w, p = self.w, self.p
        switch = self.mount("switch", -1, 1, -57)
        gun = self.mount("rifle", 0, 0.94, -57)
        rocket = self.mount("rocket", 1, 1, -57)
        lamp = self.mount("spot", 2, 1, -57)
        survival.spawn(w, 1, 4, -65, Random(1))
        sim.action(w, p, "wrench")
        for obj in (switch, gun, rocket, lamp):
            self.look(obj)
            sim.action(w, p, "use")
        self.assertEqual(len(devices.linked(w, p["source"])), 3)
        sim.action(w, p, "wrench")
        self.look(switch)
        sim.action(w, p, "use")
        self.walk("", 1)
        self.assertEqual(gun["ammo"], 11)
        self.assertTrue(lamp["active"])
        self.assertTrue("launch" in rocket)
        self.assertTrue(w.get("bodies"))
        sim.action(w, p, "weld")
        self.assertNotIn("control", gun)
        self.walk("", 177)
        self.assertFalse(lamp["active"])
        self.assertNotIn(rocket, w["items"].values())

    def test_snap_and_jet(self):
        w, p = self.w, self.p
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, -58, True)
        p.update(x=2.5, z=-58, a=-math.pi / 2, look=-0.45)
        key = p["hold"] = sim.item(w, "jet", "sedan", (2, 1, -58))
        sim.action(w, p, "snap")
        self.walk("", 2)
        jet = w["items"][key]
        self.assertEqual(jet["snapped"], ("cars", "0"))
        self.assertGreater(jet["x"], 0.92)
        sim.action(w, p, "weld")
        self.assertEqual(jet["weld"][0], "cars")
        switch = self.mount("switch", 1.1, 1, -57)
        jet["control"] = next(k for k, o in w["items"].items() if o is switch)
        sim.enter(w, p, "0")
        sim.action(w, p, "power")
        self.walk("", 60)
        self.assertLess(c["z"], -59)
        self.assertAlmostEqual(jet["z"], c["z"], places=1)
        sim.action(w, p, "power")
        self.walk("", 1)
        self.assertNotIn("thrust", c)
