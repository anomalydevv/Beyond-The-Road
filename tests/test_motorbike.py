import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from game import carry, devices, network, sim, storage
from game.interaction import attached, fits, label
from game.layout import SLOTS, missing, nearby, stop, world
from game.physics import vehicle


def aim_at(p, eye, point):
    x, y, z = eye
    dx, dy, dz = (b - a for a, b in zip(eye, point))
    p.update(x=x, y=y - p["height"], z=z, a=math.atan2(dx, -dz), look=math.atan2(dy, math.hypot(dx, dz)))


def reload_world(w):
    with tempfile.TemporaryDirectory() as folder, patch.object(storage, "ROOT", Path(folder)):
        storage.save(w, 1)
        return storage.load(1)


class RoadTests(unittest.TestCase):
    def test_stops_and_recoverable_wrecks(self):
        w = sim.new_world(44)
        sites = [n for n in range(1, 106) if n in nearby(stop(n, 44)[2])]
        self.assertEqual(sites[:3], [1, 3, 4])
        self.assertEqual(len(sites), 42)
        self.assertEqual(max(b - a for a, b in zip(sites, sites[1:])), 5)
        for n in sites:
            sim.populate(w, n)
            car = w["cars"].get(str(n))
            if not car:
                continue
            lost = set(SLOTS[car["model"]]) - set(car["parts"])
            parts = [o for o in w["items"].values() if o.get("salvage") == n]
            self.assertCountEqual(lost, [o["slot"] for o in parts])
            self.assertTrue(all(fits(car, o) for o in parts))
            self.assertIn(len(lost), (3,) if car["model"] == "bike" else (8, 9, 10))
            self.assertTrue(missing(car))

    def test_legacy_route_and_lan(self):
        w = sim.new_world(14, 2)
        w["people"]["0"] = sim.player("Efe")
        w.pop("route")
        sim.populate(w, 2)
        w = reload_world(w)
        before = w["serial"]
        sim.populate(w, 2)
        self.assertEqual(w["serial"], before)
        route = network.snapshot(w, sim.player("Efe"))["route"]
        self.assertIn(2, nearby(-840, route))
        self.assertNotIn(5, nearby(-2650, route))

    def test_first_station_repair(self):
        w = sim.new_world(44)
        p = w["people"]["0"] = sim.player("Efe")
        sim.populate(w, 1)
        c = w["cars"]["r4"]
        self.assertCountEqual(missing(c), ["battery", "wheel_0"])
        parts = [(k, o) for k, o in w["items"].items() if o.get("salvage") == "r4"]
        for key, obj in parts:
            self.assertTrue(label(obj).startswith("R4 "))
            self.assertFalse(fits(w["cars"]["1"], obj))
            h = carry.support_distance(obj, 0, 0, 1, 0)
            x, y, z = obj["x"], obj["y"], obj["z"]
            aim_at(p, (x, y + 1.65, z - 1.1), (x, y + h, z))
            sim.action(w, p, "take")
            self.assertEqual(p["hold"], key)
            aim_at(p, world(c, 1.35, 1.65, 0), attached(c, obj["slot"]))
            sim.action(w, p, "use")
            self.assertFalse(p["hold"])
        self.assertFalse(missing(c))
        sim.action(w, p, "enter")
        self.assertEqual(p["car"], "r4")
        sim.action(w, p, "ignition")
        self.assertTrue(c["running"])

    def test_mount_lift_land_lean_and_guest_rejoin(self):
        w = sim.new_world(44, 2)
        host = w["people"]["0"] = sim.player("Efe")
        p = w["people"]["1"] = sim.player("Ada")
        c = w["cars"]["0"] = vehicle("bike", 0, 0, -48, True)
        sim.enter(w, p, "0")
        sim.enter(w, host, "0")
        self.assertFalse(host["car"])
        sim.action(w, p, "ignition")
        for i in range(110):
            sim.tick(w, {"1": ["gas", "auto", "duck"]})
            if i == 15:
                self.assertTrue(0 < p["sit"] < 1)
        self.assertEqual(p["sit"], 1)
        self.assertGreater(network.snapshot(w, host)["cars"]["0"]["wheelie"], .5)
        for _ in range(21):
            sim.tick(w, {"1": ["brake", "auto"]})
        self.assertLess(c["wheelie"], .04)
        for _ in range(40):
            sim.tick(w, {"1": ["gas", "auto", "right"]})
        self.assertLess(c["roll"], -.35)
        self.assertFalse(c["flip"])
        w = reload_world(w)
        guest = sim.player("Ada")
        storage.restore(w, "4", guest)
        self.assertEqual((guest["car"], guest["seat"]), ("0", "seat_0"))
        self.assertEqual(w["cars"]["0"]["model"], "bike")

    def test_missing_wheel_stops_drive_and_seat_is_free_after_exit(self):
        w = sim.new_world(44)
        p = w["people"]["0"] = sim.player("Efe")
        c = w["cars"]["0"] = vehicle("bike", 0, 0, -48, True)
        c["parts"].remove("wheel_0")
        sim.enter(w, p, "0")
        sim.action(w, p, "ignition")
        for _ in range(60):
            sim.tick(w, {"0": ["gas", "auto", "duck"]})
        self.assertAlmostEqual(c["speed"], 0, places=2)
        self.assertEqual(c["wheelie"], 0)
        sim.action(w, p, "enter")
        self.assertFalse(p["car"])
        self.assertFalse(sim.occupied(w, "0"))

    def test_spawn_menu_solo_only(self):
        w = sim.new_world(4)
        p = w["people"]["0"] = sim.player("Efe")
        w["limit"] = 2
        sim.test_supply(w, p, "bike")
        self.assertEqual(len(w["cars"]), 1)
        w["limit"] = 1
        sim.test_supply(w, p, "bike")
        bike, = [c for c in w["cars"].values() if c["model"] == "bike"]
        self.assertFalse(missing(bike))

    def test_panel_switch_wiring_and_driving(self):
        w = sim.new_world(44, 2)
        p = w["people"]["0"] = sim.player("Efe")
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, -65, True)
        c.update(a=1.23, speed=3)
        eye = world(c, -2.1, 1.65, 0)
        aim_at(p, eye, world(c, 0, .97, -.64))
        switch = p["hold"] = sim.item(w, "switch", "sedan", eye)
        sim.action(w, p, "use")
        self.assertEqual(p["hold"], switch)
        c["speed"] = 0
        sim.action(w, p, "use")
        self.assertTrue(w["items"][switch]["panel"])
        extra = p["hold"] = sim.item(w, "switch", "sedan", eye)
        sim.action(w, p, "use")
        self.assertEqual(p["hold"], extra)
        p["hold"] = ""
        lamp = sim.item(w, "spot", "sedan", eye)
        w["items"][lamp]["weld"] = ("cars", "0", 0, 1.69, .4, 0, 0)
        carry.welded(w)
        sim.action(w, p, "wrench")
        sim.action(w, p, "use")
        self.assertEqual(p["source"], switch)
        aim_at(p, eye, world(c, 0, 1.69, .4))
        for connected in (True, False, True):
            sim.action(w, p, "use")
            self.assertEqual(bool(devices.linked(w, switch)), connected)
        sim.action(w, p, "wrench")
        sim.enter(w, p, "0")
        c["speed"] = 8
        sim.action(w, p, "power")
        sim.tick(w, {})
        self.assertTrue(w["items"][lamp]["active"])
        w = reload_world(w)
        p = sim.player("Efe")
        storage.restore(w, "0", p)
        self.assertEqual(devices.drive_switch(w, p), switch)
        sim.action(w, p, "power")
        self.assertFalse(w["items"][switch]["on"])
