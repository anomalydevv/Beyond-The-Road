"""End-to-end checks for car transport, passengers, daylight and rain."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyray as r

from game import haul, network, storage, weather
from game.layout import MODELS, SLOTS, ground, stop, world
from game.physics import STEP, shift, step_car, vehicle
from game.sim import action, new_world, player, populate, tick
from game.ui import defaults
from game.vehicles import mirror_position
from main import read_settings


class Transport(unittest.TestCase):
    def setUp(self):
        self.w = new_world(44, 4)
        self.t = self.w["trailers"]["2"]
        self.t["a"] = 0.21
        x, _, z = world(self.t, 3.26, 0, 13.35)
        self.c = self.w["cars"]["a"] = vehicle("sport", x, ground(x, z, 44), z, True)
        self.c.update(a=1.12, running=True, gear=2, rpm=950, lights=True)
        self.p = self.w["people"]["0"] = player("Sürücü")
        self.p.update(car="a", seat="seat_0", x=x, z=z)

    def test_offset_driver_load_and_unload(self):
        self.assertTrue(haul.in_range(self.t, self.c))
        self.assertIn("Y", haul.driver_tip(self.w, self.c, "Y"))
        network.control(self.w, "0", [0, 0, [], [["winch", 0]]])
        self.assertEqual((self.t["vehicle"], self.c["carrier"]), ("a", "2"))
        self.assertFalse(self.t["ramp"] or self.p["car"] or self.c["running"] or self.c["lights"])
        self.assertEqual(self.t["payload"], MODELS["sport"][3])
        self.assertEqual(self.c["a"], self.t["a"])
        self.assertIsNone(haul.walkway(self.t, self.p["x"], self.p["z"]))
        action(self.w, self.p, "winch")
        self.assertFalse(self.t["vehicle"] or self.c["carrier"])
        self.assertAlmostEqual(haul.loading_offset(self.t, self.c)[0], 0)
        self.assertTrue(self.t["ramp"])
        action(self.w, self.p, "winch")
        self.assertEqual(self.t["vehicle"], "a")

    def test_offset_approach_does_not_skip_pedestrian(self):
        self.c["x"], _, self.c["z"] = world(self.t, 3.65, 0, 8.43)
        q = self.w["people"]["1"] = player("Yaya")
        q["x"], _, q["z"] = world(self.t, 2.25, 0, 7.8)
        action(self.w, self.p, "winch")
        self.assertEqual(self.p["car"], "a")
        self.assertFalse(self.t["vehicle"])
        q["x"], _, q["z"] = world(self.t, -5, 0, 8.0)
        action(self.w, self.p, "winch")
        self.assertEqual(self.t["vehicle"], "a")

    def test_no_winch_if_moving_or_occupied(self):
        self.c["speed"] = 2
        action(self.w, self.p, "winch")
        self.assertFalse(self.t["vehicle"])
        self.c["speed"] = 0
        q = self.w["people"]["1"] = player("Yolcu")
        q.update(car="a", seat="seat_1")
        for user in (self.p, q):
            action(self.w, user, "winch")
            self.assertFalse(self.t["vehicle"])
            self.assertTrue(self.c["running"])
        q.update(car="", seat="", cabin="a")
        action(self.w, self.p, "winch")
        self.assertFalse(self.t["vehicle"])
        q["cabin"] = ""
        for depth in (1, 6.5, 9):
            q["x"], _, q["z"] = world(self.t, 0, 0, depth)
            action(self.w, self.p, "winch")
            self.assertFalse(self.t["vehicle"])
        self.assertEqual(self.p["car"], "a")

    def test_unload_checks_nearby_cars(self):
        action(self.w, self.p, "winch")
        x, y, z = world(self.t, 0, 0, 12.65)
        self.w["cars"]["blocked"] = vehicle("sedan", x, y, z, True)
        action(self.w, self.p, "winch")
        self.assertEqual(self.t["vehicle"], "a")
        self.assertFalse(self.t["ramp"])

    def test_passenger_brake_is_shared_without_other_inputs(self):
        for order in (("0", "1"), ("1", "0")):
            w = new_world(44, 3)
            c = w["cars"]["0"] = vehicle("sedan", 0, 0, -52, True)
            c.update(speed=16, gear=2, running=True)
            for pid in order:
                q = w["people"][pid] = player(pid)
                q.update(car="0", seat="seat_" + pid)
            cmd = [0, 0, ["left", "gas", "hand"], [["ignition", 0], ["down", 0]]]
            tick(w, {"0": {"gas"}, "1": network.control(w, "1", cmd)})
            self.assertTrue(c["handbrake"] and c["brake"] and c["running"])
            self.assertEqual(c["turn"], 0)
            self.assertEqual(c["gear"], 2)
            self.assertLess(c["speed"], 16)
            tick(w, {"0": {"hand"}, "1": set()})
            self.assertTrue(c["handbrake"])
            tick(w, {"0": {"gas"}, "1": set()})
            self.assertFalse(c["handbrake"] or c["brake"])
            w["people"]["0"].update(car="", seat="", z=0)
            tick(w, {"1": {"hand"}})
            self.assertTrue(c["handbrake"])
            w["people"].pop("1")
            tick(w, {})
            self.assertFalse(c["handbrake"])


class Road(unittest.TestCase):
    def test_front_survives_save_and_lan(self):
        w = new_world(44, 2)
        p = w["people"]["0"] = player("Deneme")
        w["cars"]["gt"] = vehicle("sport", 0, 0, -54, True)
        start, duration, *_ = weather.front(44, 0)
        w["tick"] = round((start + 54) * 60)
        active = weather.conditions(44, w["tick"])
        self.assertGreater(active.storm, 0.5)
        self.assertGreater(active.rain, 0.5)
        self.assertEqual(active.name, "Fırtına")
        with tempfile.TemporaryDirectory() as root, patch.object(storage, "ROOT", Path(root)):
            storage.save(w, 1)
            for state in (storage.load(1), network.snapshot(w, p)):
                self.assertEqual(weather.conditions(state["seed"], state["tick"]), active)
                self.assertEqual(state["cars"]["gt"]["model"], "sport")
        after = weather.conditions(44, round((start + duration + 8) * 60))
        self.assertEqual(after.rain, 0)
        self.assertGreater(after.wet, 0)
        self.assertEqual(weather.conditions(44, 479 * 60).wet, 0)
        self.assertEqual(weather.conditions(44, 0).rain, 0)
        self.assertTrue(weather.sheltered(-11, 5))

    def test_stopping_distance(self):
        def distance(frame):
            w = new_world(44)
            w["tick"] = frame
            c = w["cars"]["0"] = vehicle("sport", 0, 0, -32, True)
            c.update(speed=20, running=True)
            for i in range(225):
                step_car(w, c, {"brake"}, STEP)
                if abs(c["speed"]) < 0.01:
                    return -32 - c["z"]
            self.fail("Brakes did not stop the vehicle")

        dry = distance(0)
        wet = distance(round((weather.front(44, 0)[0] + 60) * 60))
        self.assertGreater(wet, 1.1 * dry)
        self.assertLess(wet, 1.35 * dry)

    def test_rare_complete_gt_and_revisits(self):
        w = new_world(44)
        self.assertEqual(w["cars"]["0"]["model"], "truck")
        for n in range(1, 251):
            populate(w, n)
        sports = [(int(i), c) for i, c in w["cars"].items() if c["model"] == "sport"]
        self.assertGreater(len(sports), 0)
        self.assertLess(len(sports), len(w["cars"]) * 0.1)
        for n, c in sports:
            self.assertGreater(n, 2)
            self.assertNotIn(stop(n, 44)[3], (0, 2, 4))
            self.assertEqual(set(c["parts"]), set(SLOTS["sport"]))
            self.assertEqual(c["cylinders"], 8)
            for _ in range(8):
                shift(c, 1)
            self.assertEqual(c["gear"], 6)
            populate(w, n)
            self.assertIs(w["cars"][str(n)], c)
            again = new_world(44)
            populate(again, n)
            self.assertEqual(again["cars"][str(n)]["model"], "sport")

    def test_visible_mirror_bounds(self):
        for model in MODELS:
            x, y, z, size = mirror_position(model)
            sx, sy, sz = SLOTS[model]["seat_0"]
            depth = sz + 0.096 - z - 0.017
            self.assertLess((x - sx + 0.16 * size) / depth, math.tan(math.radians(34)) * 16 / 9, model)
            self.assertLess(
                (y - sy - 0.873 + 0.052 * size) / depth, math.tan(math.radians(34) - 0.054), model
            )

    def test_legacy_bindings(self):
        keys = defaults()["keys"]
        del keys["map"], keys["mirror"]
        keys.update(guide=r.KEY_TAB, use=r.KEY_J, lights=r.KEY_P)
        with patch.object(storage, "settings", return_value={"keys": keys}):
            actual = read_settings()["keys"]
        self.assertEqual(actual["map"], r.KEY_TAB)
        self.assertEqual(actual["use"], r.KEY_J)
        self.assertEqual(actual["lights"], r.KEY_P)
        for k in ("guide", "map", "mirror"):
            self.assertEqual(list(actual.values()).count(actual[k]), 1)
