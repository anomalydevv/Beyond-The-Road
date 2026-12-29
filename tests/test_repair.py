"""Driving, physical object and workshop regression tests for 0.2."""

import itertools
import math
import tempfile
import unittest
from pathlib import Path

from game import haul, network, storage
from game.actors import person, skin
from game.interaction import anchor
from game.layout import MODELS, ground, rotate, world
from game.physics import STEP, step_car, vehicle
from game.sim import action, aim, item, new_world, player, populate, tick


def look(p, point):
    x, y, z = point
    dx, dz = x - p["x"], z - p["z"]
    p.update(a=math.atan2(dx, -dz), look=math.atan2(y - p["height"] - p["y"], math.hypot(dx, dz)))


class Repair(unittest.TestCase):
    def setUp(self):
        self.w = new_world(44, 8)
        self.p = self.w["people"]["0"] = player("Ada")
        self.w["items"].clear()
        self.c = self.w["cars"]["0"] = vehicle("truck", 0, 0, 0, True)
        self.t = self.w["trailers"]["1"]

    def hold(self, slot):
        self.p["hold"] = item(self.w, slot, "truck", (self.p["x"], 1, self.p["z"]))
        return self.w["items"][self.p["hold"]]

    def act(self, k, value=0):
        action(self.w, self.p, k, value)

    def step(self, n=1):
        for _ in range(n):
            tick(self.w, {})

    def test_targeting_requires_aim_side_and_visibility(self):
        c, p = self.c, self.p
        c["parts"].remove("wheel_0")
        self.hold("wheel_0")
        p.update(x=-2.5, z=-2.268)
        self.act("use")
        self.assertTrue(p["hold"])
        p.update(x=1.7)
        look(p, anchor(c, "wheel_0"))
        self.act("use")
        self.assertTrue(p["hold"])
        p.update(x=-2.5)
        look(p, anchor(c, "wheel_0"))
        self.act("use")
        self.assertFalse(p["hold"])
        self.assertIn("wheel_0", c["parts"])
        self.hold("motor")["cylinders"] = 16
        c["parts"].remove("motor")
        p.update(z=-2.6)
        look(p, anchor(c, "motor"))
        self.act("use")
        self.assertIn("kaputu", p["msg"])
        c["open"]["hood"] = 1.0
        c.update(x=-4.7, z=2.647)
        p.update(x=-8, z=0)
        look(p, world(c, *anchor(c, "motor")))
        self.act("use")
        self.assertTrue(p["hold"])
        self.assertIn("engel", p["msg"])
        p.update(x=-2.5)
        look(p, world(c, *anchor(c, "motor")))
        self.act("use")
        self.assertEqual(c["cylinders"], 16)
        self.assertFalse(p["hold"])

    def test_sanding_persists_and_breaks(self):
        c, p = self.c, self.p
        p.update(x=-2.87, z=-1.08)
        paper = self.hold("sandpaper")
        look(p, anchor(c, "door_0"))
        self.assertEqual(aim(self.w, p), ("car", "0", "door_0"))
        for _ in range(5):
            self.act("use")
        self.assertEqual(paper["life"], 117)
        self.assertEqual(c["rust"]["door_0"], 0)
        self.act("drop")
        self.act("remove")
        self.assertEqual(self.w["items"][p["hold"]]["rust"], 0)
        self.act("use")
        self.assertEqual(c["rust"]["door_0"], 0)
        self.hold("sandpaper")["life"] = 1
        look(p, anchor(c, "door_2"))
        self.act("take")
        self.assertFalse(p["hold"])
        self.assertIn("yırtıldı", p["msg"])

    def test_manual_hinge_coasts_and_stops(self):
        c, p = self.c, self.p
        p.update(x=-3.2, z=-1.0)
        look(p, anchor(c, "door_0"))
        self.act("take")
        self.act("drag", 0.12)
        self.step(3)
        mid = c["open"]["door_0"]
        self.act("release")
        self.act("drag", -0.5)
        self.step(100)
        self.assertGreater(c["open"]["door_0"], mid)
        self.assertLess(c["open"]["door_0"], 1)
        self.assertFalse(c["hinges"])

    def test_carry_throw_wall_and_sleep(self):
        p = self.p
        p.update(x=0, z=9)
        obj = self.hold("battery")
        self.act("reach", 1)
        self.act("tilt", 0.7)
        self.step(50)
        self.assertGreater(obj["z"], 7.05)
        self.assertAlmostEqual(obj["tilt"], 0.7)
        self.act("drop", 1)
        self.step(160)
        self.assertGreater(obj["z"], 7.0)
        self.assertAlmostEqual(obj["y"], 0.0)
        self.assertFalse(self.w["moving"])

    def test_hitch_load_corner_save_unhitch(self):
        c, t, p, w = self.c, self.t, self.p, self.w
        self.assertFalse(t["tow"])
        self.assertFalse(c["trailer"])
        self.assertIn("yanaş", haul.hitch(w, "0"))
        p.update(x=t["x"] + 2, y=t["y"], z=t["z"], a=-math.pi / 2)
        obj = self.hold("motor")
        self.act("drop")
        self.assertEqual(obj["cargo"], "1")
        c.update(x=t["x"], z=t["z"] - haul.FIFTH + haul.KINGPIN, y=t["y"])
        p.update(car="0", seat="seat_0")
        self.act("fill")
        self.assertEqual(c["trailer"], "1")
        c.update(speed=7.0, gear=1, running=True)
        for j in range(145):
            tick(w, {"0": ["gas", "right"] if j < 73 else ["gas"]})
            self.assertLess(haul.pin_distance(c, t), 0.0001)
        self.assertGreater(abs(c["a"] - t["a"]), 0.025)
        x, z = rotate(obj["x"] - t["x"], obj["z"] - t["z"], -t["a"])
        self.assertAlmostEqual(x, obj["load"][0])
        self.assertAlmostEqual(z, obj["load"][1], delta=0.22)
        self.assertIn("1", network.snapshot(w, p)["trailers"])
        self.addCleanup(setattr, storage, "ROOT", storage.ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            storage.ROOT = Path(tmp)
            storage.save(w, 1)
            saved = storage.load(1)
            self.assertEqual(saved["trailers"]["1"], t)
            self.assertEqual(saved["cars"]["0"]["trailer"], "1")
            self.assertTrue(saved["moving"])
        c["speed"] = 0
        self.act("fill")
        self.assertFalse(t["tow"])
        self.assertFalse(c["trailer"])
        p.update(car="", seat="", x=t["x"] + 2, y=t["y"], z=t["z"])
        look(p, (obj["x"], obj["y"] + 0.36, obj["z"]))
        self.act("take")
        self.assertTrue(p["hold"])
        self.assertNotIn("cargo", obj)

    def test_reverse_into_hitch_and_pull_away_on_sand(self):
        for seed in (1, 11, 29, 44, 166, 3871, 1234, 2026, 12345, 5678):
            w = new_world(seed)
            t = w["trailers"]["1"]
            x, z = t["x"], t["z"] - haul.FIFTH + haul.KINGPIN - 3.4
            c = w["cars"]["0"] = vehicle("truck", x, ground(x, z, seed), z, True)
            p = w["people"]["0"] = player("Test")
            p.update(car="0", seat="seat_0")
            action(w, p, "ignition")
            action(w, p, "down")
            for _ in range(510):
                gap = haul.pin_distance(c, t)
                tick(w, {"0": ["gas"] if gap > 0.84 else ["brake"]})
                if gap <= 0.84 and abs(c["speed"]) < 0.05:
                    break
            action(w, p, "fill")
            self.assertEqual(c["trailer"], "1", seed)
            action(w, p, "up")
            action(w, p, "up")
            start = c["z"]
            for _ in range(240):
                tick(w, {"0": ["gas"]})
            self.assertGreater(start - c["z"], 12, seed)
            self.assertLess(haul.pin_distance(c, t), 0.001)

    def test_crash_severity_and_recovery(self):
        c = self.c
        c.update(speed=4, z=-9.36)
        self.step(4)
        self.assertFalse(self.w["items"])
        c.update(speed=32, z=-9.36)
        self.step()
        parts = list(self.w["items"].values())
        self.assertGreaterEqual(len(parts), 4)
        self.assertTrue(all(o["slot"] not in c["parts"] and o["vy"] > 0 for o in parts))
        self.step(235)
        self.assertFalse(self.w["moving"])
        for o in parts:
            self.assertAlmostEqual(o["y"], ground(o["x"], o["z"], 44))

    def test_engines_and_fast_turns(self):
        w = self.w
        for n in range(1, 5):
            populate(w, n)
        self.assertEqual(
            {o["cylinders"] for o in w["items"].values() if o["slot"] == "motor"}, {4, 8, 12, 16}
        )
        speeds = []
        fuel = []
        for cylinders in (4, 8, 12, 16):
            c = w["cars"]["0"] = vehicle("pickup", 0, 0, -45, True)
            c.update(running=True, gear=1, cylinders=cylinders)
            for j in range(110):
                step_car(w, c, ["gas"], STEP)
            speeds.append(c["speed"])
            fuel.append(c["fuel"])
        self.assertTrue(all(x < y for x, y in itertools.pairwise(speeds)))
        self.assertTrue(all(x > y for x, y in itertools.pairwise(fuel)))
        for m in MODELS:
            c = w["cars"]["0"] = vehicle(m, 0, 0, -55, True)
            c.update(speed=36, gear=4, running=True)
            for i in range(240):
                step_car(w, c, ["gas", "left" if i % 90 < 45 else "right"], STEP)
                self.assertFalse(c["flip"], m)

    def test_mannequin_poses(self):
        poses = [
            person(False),
            person(False, 3),
            person(True),
            person(False, 0, True),
            person(False, 0, False, True),
        ]
        self.assertEqual(len({g.v.tobytes() for g in poses}), 5)
        for g in poses:
            self.assertEqual(set(zip(*[iter(g.c)] * 4)), {(255, 255, 255, 255), (16, 16, 24, 255)})

    def test_plain_player_and_distinct_zombies(self):
        for first in (False, True):
            mesh = skin(first)
            self.assertEqual(set(zip(*[iter(mesh.c)] * 4)), {(255, 255, 255, 230)})
        self.assertEqual(skin(False, True).c[:4], bytes((130, 149, 114, 230)))
