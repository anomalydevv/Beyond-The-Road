import math
import unittest

from game import actors, carry, sim
from game.interaction import anchor, attached
from game.layout import biome, ground, missing, road, stop
from game.physics import STEP, step_car, vehicle


class RoadEvents(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(44)
        self.p = self.w["people"]["0"] = sim.player("Ada")
        self.c = self.w["cars"]["0"] = vehicle("sedan", 0, 0, -26, True)

    def install(self, key):
        c, p = self.c, self.p
        slot = self.w["items"][key]["slot"]
        x, y, z = attached(c, slot)
        p.update(hold=key, x=c["x"] + (2.4 if anchor(c, slot)[0] >= 0 else -2.4), y=c["y"], z=z)
        p.update(a=math.atan2(x - p["x"], 0), look=math.atan2(y - p["y"] - p["height"], abs(x - p["x"])))
        sim.action(self.w, p, "use")

    def test_diesel_swap_and_manual_fill(self):
        w, c, p = self.w, self.c, self.p
        c["parts"].remove("motor")
        c["open"]["hood"] = 1
        sim.test_supply(w, p, "motor")
        self.install(p["hold"])
        self.assertTrue(c["diesel"])
        self.assertEqual(c["fuel"], 0)
        petrol = next(i for i, o in w["items"].items() if o["slot"] == "fuel" and o["amount"] == 19)
        self.install(petrol)
        self.assertEqual(p["msg"], "Motorin gerekli")
        p["hold"] = ""
        for choice in ("diesel", "oil"):
            sim.test_supply(w, p, choice)
            self.install(p["hold"])
            self.assertIn("pour", p)
            sim.pour(w, p, 0.5)
            sim.action(w, p, "fill")
            self.assertNotIn("pour", p)
            p["hold"] = ""
        self.assertAlmostEqual(c["fuel"], 1.6)
        self.assertAlmostEqual(c["oil"], 4.475)

    def test_interrupted_rescue_and_timeout(self):
        w, c, p = self.w, self.c, self.p
        p.update(car="0", seat="seat_0")
        c.update(diesel=True, oil=5, running=True, parked=True)
        for _ in range(120):
            sim.tick(w, {"0": ["gas", "hand"]})
        sim.tick(w, {"0": ["gas"]})
        self.assertEqual(c["rescue"], 0)
        for _ in range(179):
            sim.tick(w, {"0": ["gas", "hand"]})
        self.assertTrue(c["running"])
        sim.tick(w, {"0": ["gas", "hand"]})
        self.assertFalse(c["running"])
        self.assertEqual(c["oil"], 4)
        c.update(oil=5, running=True)
        for _ in range(420):
            sim.tick(w, {})
        self.assertIn("blast_tick", c)
        self.assertEqual(c["parts"], ["seat_0"])

    def test_pump_crash_rebuild_and_drive(self):
        w, c = self.w, self.c
        x, y, z, kind = stop(1, 44)
        self.assertEqual(kind, 0)
        c.update(x=x + 5, y=y, z=z + 3.3, speed=8, running=True)
        expected = c["parts"].copy()
        before = set(w["items"])
        for _ in range(25):
            step_car(w, c, (), STEP)
        self.assertIn("blast_tick", c)
        scattered = set(w["items"]) - before
        self.assertCountEqual([w["items"][i]["slot"] for i in scattered], expected)
        for _ in range(480):
            carry.loose(w, STEP)
        for key in sorted(scattered, key=lambda k: w["items"][k]["slot"] == "hood"):
            self.assertNotIn(key, w["moving"])
            self.install(key)
            self.assertFalse(self.p["hold"], self.p["msg"])
        self.assertFalse(missing(c))
        c.update(running=True, gear=-1)
        for _ in range(60):
            step_car(w, c, ["gas"], STEP)
        self.assertLess(c["speed"], -0.3)

    def test_free_rotation_and_rolling(self):
        w, p, c = self.w, self.p, self.c
        key = sim.item(w, "wheel_0", "sedan", (0, 0, -30))
        p.update(hold=key, tilt=3.1)
        sim.action(w, p, "tilt", 0.3)
        sim.action(w, p, "roll", 0.2)
        self.assertAlmostEqual(math.sin(p["tilt"]), math.sin(3.4))
        o = w["items"][key]
        self.assertAlmostEqual(o["roll"], 0.2)
        p["hold"] = ""
        w["moving"][key] = True
        o.update(vx=0, vy=0, vz=-3, spin=0)
        for _ in range(60):
            carry.loose(w, STEP)
        self.assertLess(o["z"], -32)
        self.assertNotEqual(o["tilt"], 0)
        for _ in range(220):
            carry.loose(w, STEP)
        self.assertNotIn(key, w["moving"])
        self.assertAlmostEqual(abs(o["roll"]), math.pi / 2)
        step_car(w, c, ["right"], STEP)
        self.assertGreater(c["turn"], 0)
        c.update(speed=6)
        step_car(w, c, ["right"], STEP)
        self.assertNotIn("wheel_spin", c)
        self.assertNotEqual(c["spin"], 0)

    def test_route_and_first_person(self):
        self.assertEqual([biome(z) for z in (0, -800, -1600)], [0, 1, 2])
        x = road(-640, 44)
        self.assertGreater(ground(x, -640, 44) - ground(x + 12, -640, 44), 6)
        _, _, indices, weights = actors.surface(True)
        self.assertEqual({weights[i][0] for i in indices}, {7, 8, 9, 14, 15, 16})
        for n in range(3, 110):
            sim.populate(self.w, n)
            if self.w["cars"].get(str(n), {}).get("model") == "sport":
                self.assertGreater(self.w["zombies"][f"{n}.guard"]["health"], 300)
                return
        self.fail("Spor araç bulunamadı")
