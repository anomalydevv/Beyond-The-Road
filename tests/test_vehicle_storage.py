"""End-to-end storage, carrying and local menu tests."""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from game import carry, network, sim, storage
from game.actors import pose
from game.interaction import attached
from game.layout import CAPS, MODELS, world


class VehicleStorage(unittest.TestCase):
    def setup_car(self, model):
        w = self.w = sim.new_world(33)
        w["items"].clear()
        self.c = w["cars"]["0"] = sim.vehicle(model, 0, 0, -55, True)
        self.p = w["people"]["0"] = sim.player("Test")
        self.p.update(x=1.8 if model == "truck" else 0,
                      z=-55 + (2.3 if model == "truck" else MODELS[model][2] / 2 + 0.9))

    def look(self, x, y, z):
        p = self.p
        p["a"] = math.atan2(x - p["x"], p["z"] - z)
        p["look"] = math.atan2(y - p["y"] - p["height"], math.hypot(x - p["x"], z - p["z"]))

    def hold(self, slot):
        self.p["hold"] = sim.item(self.w, slot, self.c["model"], carry.held_position(self.p))
        sim.tick(self.w, {})
        return self.p["hold"]

    def toggle(self):
        self.look(*attached(self.c, "hood" if self.c["model"] == "poyraz" else "trunk"))
        sim.action(self.w, self.p, "use")
        for _ in range(60):
            sim.tick(self.w, {})

    def test_store_close_drive_and_retrieve(self):
        for model in MODELS:
            with self.subTest(model=model):
                self.setup_car(model)
                w, p, c = self.w, self.p, self.c
                lid = "hood" if model == "poyraz" else "trunk"
                if model == "poyraz":
                    p.update(z=c["z"] - 3.2)
                self.toggle()
                self.assertEqual(c["open"][lid], 1)
                _, start, end, base, _ = carry.BAYS[model]
                self.look(*world(c, 0, base, (start + end) / 2))
                i = self.hold("battery")
                sim.action(w, p, "drop")
                self.assertFalse(p["hold"], p["msg"])
                obj = w["items"][i]
                self.assertEqual(obj["stowed"][0], "0")
                self.toggle()
                self.assertEqual(c["open"][lid], 0)
                self.look(obj["x"], obj["y"], obj["z"])
                if model != "pickup":
                    self.assertNotEqual(sim.aim(w, p), ("item", i, "battery"))
                c.update(running=True, gear=1, speed=4)
                start_z = obj["z"]
                for _ in range(16):
                    sim.tick(w, {})
                self.assertLess(obj["z"], start_z - 0.5)
                self.assertIn(i, network.snapshot(w, p)["items"])
                c.update(speed=0, running=False)
                p["z"] += c["z"] + 55
                self.toggle()
                self.look(obj["x"], obj["y"], obj["z"])
                sim.action(w, p, "use")
                self.assertEqual(p["hold"], i)
                self.assertNotIn("stowed", obj)

    def test_truck_lid_after_save(self):
        self.setup_car("truck")
        self.look(*attached(self.c, "hood" if self.c["model"] == "poyraz" else "trunk"))
        i = self.hold("food")
        sim.action(self.w, self.p, "drop")
        self.assertEqual(self.w["items"][i]["stowed"][1], "trunk")
        with tempfile.TemporaryDirectory() as temp, patch.object(storage, "ROOT", Path(temp)):
            storage.save(self.w, 1)
            w = storage.load(1)
        self.assertTrue(carry.lid_loaded(w, "0", "trunk"))
        self.hold("hood")
        sim.action(self.w, self.p, "drop")
        self.assertTrue(self.p["hold"])
        self.assertIn("sığmıyor", self.p["msg"])

    def test_hood_load_falls_when_panel_breaks(self):
        self.setup_car("sedan")
        self.p.update(z=-58)
        self.look(*attached(self.c, "hood"))
        i = self.hold("food")
        sim.action(self.w, self.p, "drop")
        self.assertTrue(carry.lid_loaded(self.w, "0", "hood"))
        self.c["parts"].remove("hood")
        sim.tick(self.w, {})
        self.assertNotIn("stowed", self.w["items"][i])
        self.assertIn(i, self.w["moving"])

    def test_distance_height_and_arm_length(self):
        self.setup_car("sedan")
        self.p.update(x=10, z=-55)
        i = self.hold("food")
        network.control(self.w, "0", [0, 0, [], [["lift", 0.6], ["reach", 1]]])
        for _ in range(40):
            sim.tick(self.w, {})
        self.assertGreater(self.w["items"][i]["y"], 1.5)
        for name, pos, *_ in pose(carry=1, target=self.p["target"]):
            if name == "hand":
                self.assertLess(math.dist(pos, (0, 1.1, 0)), 1.1)

    def test_local_menu_grants_only_in_solo_play(self):
        self.setup_car("truck")
        w, p = self.w, self.p
        guest = w["people"]["1"] = sim.player("Guest")
        sim.test_supply(w, guest, "sedan")
        self.assertEqual(len(w["cars"]), 1)
        del w["people"]["1"]
        sim.test_supply(w, p, "sedan")
        car = list(w["cars"].values())[-1]
        self.assertEqual(car["model"], "sedan")
        self.assertEqual(car["fuel"], CAPS["fuel"])
        sim.test_supply(w, p, "redcan")
        sim.test_supply(w, p, "bolt")
        self.assertEqual(w["items"][p["hold"]]["slot"], "redcan")
