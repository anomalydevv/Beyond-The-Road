import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from game import customs, dynamics, network, physics, sim, storage
from game.layout import MODELS, SLOTS, ground
from game.render import bike_contacts


class VehicleTests(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(44)
        self.w["people"]["0"] = self.p = sim.player("Test")
        self.w["items"].clear()

    def tick(self, frames):
        for _ in range(frames):
            sim.tick(self.w, {})

    def car(self, model="sedan", key="0", z=-50):
        c = self.w["cars"][key] = physics.vehicle(model, 0, 0, z, True)
        return c

    def reload(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, "ROOT", Path(folder)):
            storage.save(self.w, 1)
            return storage.load(1)

    def test_paint_once_per_spawn_including_special_models_and_trailers(self):
        with patch.object(customs, "choice", side_effect=list(customs.FINISHES)):
            w = sim.new_world(44)
            sim.populate(w, 1)
            self.assertEqual(len({c["paint"] for c in [*w["cars"].values(), *w["trailers"].values()]}), 5)
        for model in MODELS:
            self.assertIn(self.car(model)["paint"], customs.FINISHES)
        with patch.object(customs, "choice", return_value="plum"):
            sim.test_supply(self.w, self.p, "mahmut_car")
            car = next(c for c in self.w["cars"].values() if c.get("stickers"))
            self.assertEqual(car["paint"], "plum")
            self.assertEqual(car["stickers"]["hood"], "mahmut")
            physics.detach(self.w, car, "hood", 0, 1, 2, 1)
        hood, = self.w["items"].values()
        self.assertEqual(hood["paint"], car["paint"])
        self.assertEqual(customs.finish(hood), customs.finish(car))
        self.assertEqual(self.reload()["cars"], self.w["cars"])
        self.assertEqual(customs.finish({}), (0, 0, 0, 0))

    def test_bike_shadows_follow_fork_lift_and_missing_wheels(self):
        c = self.car("bike")
        front, rear, frame = bike_contacts(c, 44)
        self.assertGreater(front[2], frame[2])
        self.assertGreater(rear[2], frame[2])
        c.update(turn=.42, a=1.7)
        self.assertGreater(next(bike_contacts(c, 44))[0], .08)
        c.update(wheelie=.68)
        front, rear, frame = bike_contacts(c, 44)
        self.assertEqual(front[2], 0)
        self.assertGreater(rear[2], .75)
        c["parts"].remove("wheel_1")
        self.assertEqual(list(bike_contacts(c, 44))[1][2], 0)

    def test_closed_garage_seam_stops_a_fast_bike(self):
        c = self.car("bike", z=-8)
        c["speed"] = 45
        self.tick(7)
        self.assertIn("motion", c)
        self.assertGreater(c["z"], -13)
        self.assertNotIn("wheel_0", c["parts"])

    def test_mass_and_relative_speed_control_impulse(self):
        a, b = self.car(), self.car("truck", "1")
        a["speed"] = b["speed"] = 27
        contact = .01, (0, 0, 1), (0, -52.1)
        self.assertEqual(dynamics.collide(a, b, contact), (0, 0))
        self.assertNotIn("motion", b)
        b["speed"] = 0
        da, db = dynamics.collide(a, b, contact)
        self.assertGreater(da, db)
        ma, mb = MODELS["sedan"][3], MODELS["truck"][3]
        self.assertAlmostEqual(ma*27, ma*a["speed"] + mb*b["speed"])
        self.assertGreater(b["speed"], 0)

    def test_side_hit_rolls_scatters_saves_and_settles(self):
        a, b = self.car(), self.car(key="1", z=-55)
        a.update(speed=48, running=True, gear=4)
        b["a"] = math.pi/2
        self.tick(36)
        self.assertGreater(abs(b["flip"]), 1.5)
        self.assertGreater(abs(a["pitch"]), .6)
        self.assertIn("door_1", [o["slot"] for o in self.w["items"].values()])
        self.assertEqual(len(self.w["moving"]), sum(len(SLOTS["sedan"]) - len(c["parts"]) for c in (a, b)))
        self.assertEqual(self.reload()["cars"], self.w["cars"])
        self.assertEqual(network.snapshot(self.w, self.p)["cars"]["1"]["motion"], b["motion"])
        self.p.update(x=b["x"]+1, z=b["z"])
        sim.action(self.w, self.p, "reset")
        self.assertIn("motion", b)
        self.tick(520)
        self.assertTrue(b["motion"]["asleep"])
        self.assertNotIn("motion", a)
        self.p.update(x=b["x"]+2, z=b["z"])
        sim.action(self.w, self.p, "reset")
        self.assertNotIn("motion", b)
        self.assertEqual((b["pitch"], b["flip"], b["roll"]), (0, 0, 0))
        self.assertAlmostEqual(b["y"], ground(b["x"], b["z"], 44))
        self.assertNotIn("door_1", b["parts"])

    def test_free_fall_has_no_throttle_or_invisible_ground(self):
        c = self.car()
        c.update(y=6, running=True, gear=1)
        for _ in range(30):
            physics.step_car(self.w, c, {"gas", "right"}, physics.STEP)
        self.assertAlmostEqual(c["rise"], -9.81/2)
        self.assertAlmostEqual(c["y"], 6 - 9.81/8, delta=.03)
        self.assertAlmostEqual(c["speed"], 0)
        self.assertAlmostEqual(c["a"], 0)
        self.tick(220)
        self.assertNotIn("motion", c)
        self.assertAlmostEqual(c["y"], 0, delta=.02)
