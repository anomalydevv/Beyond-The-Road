"""End-to-end checks for car transport, passengers, daylight and rain."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyray as r

from game import haul, network, storage, weather
from game.layout import CARS, MODELS, SLOTS, ground, stop, world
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

    def approach(self, model="sedan", offset=0):
        x, _, z = world(self.t, offset, 0, 14)
        self.c = self.w["cars"]["a"] = vehicle(model, x, ground(x, z, 44), z, True)
        self.c.update(a=self.t["a"], running=True, gear=1, rpm=950)

    def drive_to(self, depth):
        reverse = self.c["gear"] == -1
        for _ in range(int(10 / STEP)):
            step_car(self.w, self.c, {"gas"}, STEP)
            v = haul.loading_offset(self.t, self.c)[1]
            if (v >= depth if reverse else v <= depth):
                return
        self.fail(f"{self.c['model']} stopped at {v:.2f}, expected {depth}")

    def test_drive_up_and_secure(self):
        for model in MODELS:
            if model == "truck":
                continue
            with self.subTest(model=model):
                self.approach(model, 0.35)
                self.p.update(car="a", seat="seat_0")
                self.t.update(ramp=True, vehicle="", payload=0)
                self.drive_to(7)
                self.assertGreater(self.c["pitch"], 0.1)
                self.drive_to(1.6)
                for _ in range(70):
                    step_car(self.w, self.c, {"hand"}, STEP)
                self.assertAlmostEqual(self.c["y"], self.t["y"] + haul.DECK, places=2)
                self.assertIn("Y", haul.driver_tip(self.w, self.c, "Y"))
                network.control(self.w, "0", [0, 0, [], [["secure", 0]]])
                self.assertEqual(self.t["vehicle"], "a", self.p["msg"])
                self.assertTrue(self.t["ramp"])
                self.assertAlmostEqual(haul.loading_offset(self.t, self.c)[0], 0.35)
                action(self.w, self.p, "ramp")
                self.assertFalse(self.t["ramp"])
                action(self.w, self.p, "ramp")
                action(self.w, self.p, "secure")
                self.assertEqual(self.p["car"], "a", self.p["msg"])
                self.c.update(gear=-1, running=True)
                self.drive_to(14)
                self.assertEqual(self.c["health"], 100)

    def test_wet_slope_stop_rollback_and_restart(self):
        self.approach()
        self.t["ramp"] = True
        self.w["tick"] = 3000
        self.c["a"] += 0.025
        self.drive_to(8.9)
        for _ in range(130):
            step_car(self.w, self.c, {"auto", "hand"}, STEP)
        self.assertAlmostEqual(self.c["speed"], 0)
        self.assertGreater(self.c["pitch"], 0.2)
        for _ in range(30):
            step_car(self.w, self.c, {"auto"}, STEP)
        self.assertLess(self.c["speed"], -0.2)
        self.drive_to(1.8)
        self.assertGreater(haul.loading_offset(self.t, self.c)[0], 0.2)

    def test_reverse_down_and_prevent_closing_on_car(self):
        self.approach()
        self.t["ramp"] = True
        self.drive_to(6)
        q = self.w["people"]["1"] = player("Yaya")
        q["x"], _, q["z"] = world(self.t, 2, 0, 6)
        action(self.w, q, "ramp")
        self.assertTrue(self.t["ramp"])
        self.c["gear"] = -1
        self.drive_to(14)
        self.assertAlmostEqual(self.c["y"], ground(self.c["x"], self.c["z"], 44), delta=0.1)

    def test_closed_or_misaligned_ramp_blocks_car(self):
        for opened, offset in ((False, 0), (True, 0.8)):
            self.approach(offset=offset)
            self.t["ramp"] = opened
            for _ in range(int(5 / STEP)):
                step_car(self.w, self.c, {"gas"}, STEP)
            self.assertGreater(haul.loading_offset(self.t, self.c)[1], 10 if opened else 7)

    def test_no_loading_from_outside_or_on_slope(self):
        self.approach()
        self.t["ramp"] = True
        for depth in (14, 8, 5.6):
            self.c["x"], _, self.c["z"] = world(self.t, 0, 0, depth)
            action(self.w, self.p, "secure")
            self.assertFalse(self.t["vehicle"])
            self.assertEqual(self.p["car"], "a")
            self.assertNotIn("Y", haul.driver_tip(self.w, self.c, "Y"))

    def test_no_securing_if_moving_or_occupied(self):
        self.approach()
        self.t["ramp"] = True
        self.drive_to(1.8)
        action(self.w, self.p, "secure")
        self.assertFalse(self.t["vehicle"])
        self.c["speed"] = 0
        q = self.w["people"]["1"] = player("Yolcu")
        q.update(car="a", seat="seat_1")
        for user in (self.p, q):
            action(self.w, user, "secure")
            self.assertFalse(self.t["vehicle"])
        q.update(car="", seat="", cabin="a")
        action(self.w, self.p, "secure")
        self.assertFalse(self.t["vehicle"])
        q["cabin"] = ""
        for depth in (1, 6.5, 9):
            q["x"], _, q["z"] = world(self.t, 0, 0, depth)
            action(self.w, self.p, "secure")
            self.assertFalse(self.t["vehicle"])

    def test_ramp_cannot_open_through_car_or_person(self):
        q = self.w["people"]["1"] = player("Yaya")
        q["x"], _, q["z"] = world(self.t, 2.6, 0, 6)
        self.c["x"], _, self.c["z"] = world(self.t, 0, 0, 10)
        action(self.w, q, "ramp")
        self.assertFalse(self.t["ramp"])
        self.approach()
        q["x"], _, q["z"] = world(self.t, 0, 0, 9)
        action(self.w, q, "ramp")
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

    def test_rare_repairable_gt_and_revisits(self):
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
            loose = [o["slot"] for o in w["items"].values() if o.get("salvage") == n]
            self.assertTrue(loose)
            self.assertCountEqual(c["parts"] + loose, SLOTS["sport"])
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
        for model in CARS:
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
