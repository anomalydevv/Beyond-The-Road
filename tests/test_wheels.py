"""Wheel attachment, orientation and persistence regressions."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from game import carry, network, sim, storage
from game.interaction import attached
from game.layout import MODELS
from game.physics import vehicle
from game.render import Scene


class WheelTests(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(44, 2)
        self.w["items"].clear()
        self.p = self.w["people"]["0"] = sim.player("Ada")
        self.p.update(x=0, y=0, z=-40)

    def face(self, x, y, z):
        p = self.p
        p["a"] = math.atan2(x - p["x"], p["z"] - z)
        p["look"] = math.atan2(y - p["y"] - p["height"], math.hypot(x - p["x"], z - p["z"]))

    def test_remove_rotate_and_refit_all_wheels(self):
        w, p = self.w, self.p
        for model in MODELS:
            c = w["cars"]["0"] = vehicle(model, 0, 0, -55, True)
            for i in range(4):
                slot = f"wheel_{i}"
                with self.subTest(model=model, slot=slot):
                    pos = attached(c, slot)
                    p.update(x=math.copysign(2.5, pos[0]), z=pos[2])
                    self.face(*pos)
                    self.assertEqual(sim.aim(w, p), ("car", "0", slot))
                    sim.action(w, p, "remove")
                    key = p["hold"]
                    self.assertNotIn(slot, c["parts"])
                    network.control(w, "0", [p["a"], p["look"], [], [["roll", 0.7], ["tilt", -0.8]]])
                    sim.tick(w, {})
                    obj = network.snapshot(w, p)["items"][key]
                    self.assertAlmostEqual(obj["roll"], 0.7)
                    self.assertAlmostEqual(obj["tilt"], -0.8)
                    sim.action(w, p, "use")
                    self.assertFalse(p["hold"], p["msg"])
                    self.assertEqual(c["parts"].count(slot), 1)
                    self.assertNotIn(key, w["items"])
                    self.assertNotIn(key, w["moving"])

    def test_mounted_rotations_near_and_far(self):
        scene = Mock(origin=0, eye=(0, 0, 0), seed=44)
        for model in MODELS:
            c = vehicle(model, 0, 0, -55, True)
            c.update(turn=0.37, spin=2.8, wheel_spin=[1, 2, 3, 4])
            for distance in (9, 65):
                scene.draw.reset_mock()
                Scene.car(scene, c, distance)
                wheels = {args[1][1]: args[5:8] for args, _ in scene.draw.call_args_list
                          if len(args[1]) == 2 and str(args[1][1]).startswith("wheel_")}
                self.assertEqual(wheels, {f"wheel_{i}": (0.37 if i < 2 else 0, 2.8, 0) for i in range(4)})

    def test_loose_wheel_rolling_save_and_pickup(self):
        w, p = self.w, self.p
        w["cars"]["0"]["wheel_spin"] = [1, 2, 3, 4]
        p.update(a=0, look=0)
        key = p["hold"] = sim.item(w, "wheel_0", "sedan", (0, 1.3, -42))
        sim.action(w, p, "drop", 1)
        o = w["items"][key]
        self.assertAlmostEqual(o["y"] + 0.36, 1.3, places=5)
        for _ in range(52):
            sim.tick(w, {})
        self.assertLess(o["tumble"], 0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(storage, "ROOT", Path(tmp)):
            storage.save(w, 1)
            saved = storage.load(1)
        storage.restore(saved, "0", sim.player("Ada"))
        self.assertNotIn("wheel_spin", saved["cars"]["0"])
        for _ in range(300):
            sim.tick(saved, {})
            sim.tick(w, {})
        self.assertEqual(saved["items"][key], o)
        self.assertNotIn(key, w["moving"])
        self.assertAlmostEqual(abs(o["roll"]), math.pi / 2)
        p.update(x=1.5, z=o["z"])
        self.face(0, 0.14, o["z"])
        sim.action(w, p, "use")
        self.assertEqual(p["hold"], key)
        self.assertAlmostEqual(o["y"], carry.spans("sedan", "wheel_0")[0])
        self.assertNotIn("tumble", o)

    def test_flat_wheel_clearance_ignores_axle_spin(self):
        for model in MODELS:
            o = {"model": model, "slot": "wheel_0", "roll": math.pi / 2}
            width, radius, _ = carry.spans(model, "wheel_0")
            for tilt in (0, 0.91, math.pi / 2):
                self.assertAlmostEqual(carry.support_distance(o, tilt, 0, 1, 0), width)
                self.assertAlmostEqual(carry.support_distance(o, tilt, 0, 0, 1), radius)
