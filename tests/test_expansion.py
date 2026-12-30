import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from game import haul, network, storage, survival
from game.layout import ground, stop, world
from game.physics import STEP, efficiency, shift, step_car, vehicle
from game.sim import action, die, enter, item, new_world, player, populate, tick


class Expansion(unittest.TestCase):
    def setUp(self):
        self.w = new_world(44)
        self.w["items"].clear()
        self.p = self.w["people"]["0"] = player("Ada")
        self.c = self.w["cars"]["0"] = vehicle("truck", 0, 0, 0, True)

    def test_gearbox_temperature_and_drift(self):
        c = self.c
        for _ in range(10):
            shift(c, 1)
        self.assertEqual(c["gear"], 8)
        self.assertEqual(efficiency(c), 1)
        self.assertLess(efficiency(dict(c, cylinders=12)), 1)
        c.update(gear=2, speed=22, z=-63, rpm=5000, running=True, nitro=2)
        step_car(self.w, c, ["gas", "boost", "hand", "left"], STEP)
        self.assertTrue(c["boost"] and c["handbrake"])
        self.assertGreater(c["slide"], 0)
        self.assertLess(c["nitro"], 2)
        step_car(self.w, c, [], STEP)
        self.assertGreater(c["pop"], 0)
        c.update(speed=0, gear=0, temp=110, coolant=4)
        step_car(self.w, c, [], STEP)
        self.assertLess(c["coolant"], 4)
        self.assertLess(c["temp"], 110)

    def test_slam_and_recovery(self):
        w, p, c = self.w, self.p, self.c
        enter(w, p, "0")
        c["open"]["door_0"] = 0.04
        c["hinges"]["door_0"] = -4.0
        tick(w, {})
        self.assertGreater(c["shake"], 0)
        for _ in range(32):
            tick(w, {})
        self.assertEqual(c["shake"], 0)
        die(w, p)
        action(w, p, "respawn", 0)
        self.assertTrue(p["dead"])
        action(w, p, "respawn", -1)
        self.assertFalse(p["dead"])
        self.assertLess(math.hypot(p["x"], p["z"]), 6)
        friend = w["people"]["1"] = player("Ali")
        friend.update(x=200, z=-400)
        die(w, p)
        action(w, p, "respawn", 0)
        self.assertLess(math.hypot(p["x"] - 200, p["z"] + 400), 6)
        die(w, p)
        action(w, p, "respawn", 1)
        self.assertAlmostEqual(p["z"], 10.5)

    def test_loading_and_unloading(self):
        w, p, c = self.w, self.p, self.c
        t = w["trailers"]["2"]
        x, y, z = t["x"], t["y"], t["z"]
        p.update(x=x + 2.5, y=y, z=z + 6)
        cargo = w["cars"]["test"] = vehicle("pickup", x, y, z + 14, True)
        action(w, p, "ramp")
        self.assertTrue(t["ramp"], p["msg"])
        cargo.update(running=True, gear=1)
        p.update(car="test", seat="seat_0")
        for _ in range(600):
            step_car(w, cargo, {"gas"} if cargo["z"] - z > 1.8 else {"hand"}, STEP)
        action(w, p, "secure")
        self.assertEqual(t["vehicle"], "test", p["msg"])
        action(w, p, "ramp")
        c.update(x=x, y=y, z=z - haul.FIFTH + haul.KINGPIN)
        self.assertIn("kilitlendi", haul.hitch(w, "0"))
        c.update(speed=5, running=True, gear=1)
        for _ in range(60):
            tick(w, {})
        self.assertLess(cargo["z"], z)
        self.assertAlmostEqual(cargo["a"], t["a"])
        c.update(speed=0, running=False)
        p["x"], p["y"], p["z"] = world(t, 2.5, 0, 6)
        action(w, p, "ramp")
        action(w, p, "secure")
        self.assertFalse(t["vehicle"], p["msg"])
        self.assertFalse(cargo["carrier"])

    def test_z_weld_and_detach(self):
        w, p, c = self.w, self.p, self.c
        key = p["hold"] = item(w, "battery", "truck", (1.45, 1.0, 0))
        o = w["items"][key]
        p.update(x=3, z=0, a=-math.pi / 2, look=-0.39)
        action(w, p, "weld")
        self.assertFalse(p["hold"])
        c.update(z=-2)
        tick(w, {})
        self.assertAlmostEqual(o["z"], -2)
        p["z"] = -2
        action(w, p, "weld")
        self.assertEqual(p["hold"], key, p["msg"])
        self.assertNotIn("weld", o)

    def test_zombie_food_and_weapon(self):
        w, p = self.w, self.p
        p.update(x=40, z=-100, hp=50, food=40)
        for slot in ("medkit", "food"):
            p["hold"] = item(w, slot, "sedan", (40, 0, -100))
            action(w, p, "use")
            self.assertFalse(p["hold"])
        self.assertEqual(p["hp"], 100)
        self.assertEqual(p["food"], 85)
        populate(w, 7)
        z = next(iter(w["zombies"].values()))
        y = ground(40, -101, 44)
        z.update(x=40, z=-101, y=y, attack=1.0)
        p.update(y=y)
        tick(w, {})
        self.assertLess(p["hp"], 100)
        p["hold"] = item(w, "rifle", "sedan", (40, y, -100))
        action(w, p, "shoot")
        self.assertNotIn(z, w["zombies"].values())
        self.assertEqual(w["items"][p["hold"]]["ammo"], 11)
        self.assertIn("zombies", network.snapshot(w, p))
        self.assertAlmostEqual(stop(7, 44)[2], -3710)

    def test_lan_copy_and_loot(self):
        with TemporaryDirectory() as d:
            self.addCleanup(setattr, storage, "ROOT", storage.ROOT)
            storage.ROOT = Path(d)
            storage.save(self.w, 1)
            copy = storage.load(1)
            copy["limit"] = 4
            storage.restore(copy, "0", player("Ada"))
            storage.save(copy, 2, new_only=True)
            self.assertEqual(storage.load(1)["limit"], 1)
            self.assertEqual(storage.load(2)["limit"], 4)
        for n in range(1, 51):
            populate(self.w, n)
        slots = [o["slot"] for o in self.w["items"].values()]
        self.assertIn("pistol", slots)
        self.assertLess(sum(slots.count(k) for k in survival.GUNS), slots.count("food"))
        self.assertTrue(0 < slots.count("nitro") < 15)
        self.assertIn("medkit", slots)
