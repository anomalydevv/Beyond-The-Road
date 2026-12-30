import math
import socket
import tempfile
import time
import unittest
from pathlib import Path

from game import art, network, storage
from game.interaction import anchor
from game.layout import FLUIDS, SLOTS, ground, missing, road, stop
from game.physics import STEP, shift, step_car, vehicle
from game.sim import (
    action,
    aim,
    blocked,
    drop,
    new_world,
    player,
    populate,
    tick,
)


def face(p, x, y, z):
    dx, dz = x - p["x"], z - p["z"]
    p["a"] = math.atan2(dx, -dz)
    p["look"] = math.atan2(y - p["y"] - p["height"], math.hypot(dx, dz))


class Garage(unittest.TestCase):
    def test_distribution(self):
        for limit in (1, 2, 4, 5, 8):
            for seed in range(100):
                w = new_world(seed, limit)
                c = w["cars"]["0"]
                self.assertEqual(c["model"], "truck")
                self.assertCountEqual(
                    [o["slot"] for o in w["items"].values()],
                    list(SLOTS[c["model"]]) + list(FLUIDS) + ["sandpaper"],
                )
                positions = {(o["x"], o["y"], o["z"]) for o in w["items"].values()}
                self.assertEqual(len(positions), len(w["items"]))
                for x, y, z in positions:
                    if y == 0:
                        self.assertFalse(blocked(w, x, z), (x, z))

    def test_start_door(self):
        w = new_world(7)
        p = w["people"]["0"] = player("Efe")
        self.assertEqual(aim(w, p), ("leaf", "room0", ""))
        action(w, p, "use")
        self.assertFalse(w["targets"])
        action(w, p, "take")
        action(w, p, "release")
        for j in range(100):
            tick(w, {"0": ["gas"]})
        self.assertLess(p["z"], 6)

    def test_assemble_and_drive(self):
        for limit in (1, 8):
            w = new_world(18, limit)
            p = w["people"]["0"] = player("Efe")
            c = w["cars"]["0"]
            for k in ("left", "right"):
                p.update(x=-2 if k == "left" else 2, z=-10, a=0.0, look=0.0)
                self.assertEqual(aim(w, p)[1], k)
                action(w, p, "take")
                action(w, p, "release")
                for _ in range(115):
                    tick(w, {})
                self.assertEqual(w["doors"][k], 1)
            for i, o in sorted(w["items"].items(), key=lambda pair: pair[1]["slot"] == "hood"):
                if o["slot"] == "sandpaper":
                    continue
                x, y, z = o["x"], o["y"], o["z"]
                for j in range(12):
                    p.update(x=x + 2 * math.cos(math.pi * j / 6), z=z + 2 * math.sin(math.pi * j / 6))
                    if blocked(w, p["x"], p["z"]):
                        continue
                    face(p, x, y + 0.36, z)
                    if aim(w, p) == ("item", i, o["slot"]):
                        break
                else:
                    self.fail((i, o))
                action(w, p, "use")
                self.assertEqual(p["hold"], i)
                tx, ty, tz = anchor(c, o["slot"])
                p.update(x=2.5 if tx >= 0 else -2.5, z=tz)
                face(p, tx, ty, tz)
                action(w, p, "use")
                if o["slot"] in FLUIDS:
                    for _ in range(500):
                        if not p.get("pour"):
                            break
                        tick(w, {"0": ["flow"]})
                if p["hold"]:
                    drop(w, p)
            self.assertCountEqual(c["parts"], SLOTS[c["model"]])
            self.assertFalse(missing(c))
            action(w, p, "enter")
            self.assertEqual(p["seat"], "seat_0")
            action(w, p, "ignition")
            self.assertTrue(c["running"])
            action(w, p, "up")
            for j in range(330):
                tick(w, {"0": ["gas"]})
            self.assertLess(c["z"], -20)
            self.assertGreater(c["km"], 0.02)

    def test_competition_and_disassembly(self):
        w = new_world(3, 4)
        a = w["people"]["0"] = player("A")
        b = w["people"]["1"] = player("B")
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, 0, True)
        w["items"].clear()
        for p in (a, b):
            p.update(x=-2, z=0)
            action(w, p, "enter")
        self.assertNotEqual(a["seat"], b["seat"])
        action(w, b, "ignition")
        self.assertFalse(c["running"])
        action(w, a, "enter")
        self.assertTrue(a["car"])
        for _ in range(80):
            tick(w, {})
        action(w, a, "enter")
        self.assertFalse(a["car"])
        a.update(x=-2, z=-1.43)
        face(a, -0.88, 0.36, -1.43)
        action(w, a, "remove")
        self.assertTrue(a["hold"])
        self.assertIn("wheel_0", missing(c))
        action(w, a, "use")
        self.assertFalse(missing(c))
        action(w, a, "remove")
        drop(w, a)
        action(w, b, "enter")
        for _ in range(80):
            tick(w, {})
        action(w, b, "enter")
        self.assertFalse(b["car"])
        o = next(iter(w["items"].values()))
        for p in (a, b):
            p.update(x=o["x"] - 1.5, z=o["z"])
            face(p, o["x"], o["y"] + 0.36, o["z"])
            action(w, p, "take")
        self.assertTrue(a["hold"])
        self.assertFalse(b["hold"])

    def test_cooling_fuel_gears(self):
        w = new_world(10)
        c = vehicle("sedan", 0, 0, -45, True)
        c.update(running=True, coolant=0.0)
        for j in range(14000):
            step_car(w, c, [], STEP)
        self.assertFalse(c["running"])
        c.update(running=True, temp=25, gear=1, fuel=0.000001)
        for j in range(2):
            step_car(w, c, ["gas"], STEP)
        self.assertFalse(c["running"])
        c.update(gear=0, speed=22.0)
        shift(c, -1)
        self.assertEqual(c["gear"], 0)
        c.update(speed=0.0, running=True, fuel=10.0, gear=0)
        for j in range(280):
            step_car(w, c, ["auto", "gas"], STEP)
        self.assertGreaterEqual(c["gear"], 2)

    def test_fixed_time(self):
        result = []
        for fps in (30, 60):
            w = new_world(16)
            c = w["cars"]["0"] = vehicle("sedan", 0, 0, -30, True)
            c.update(gear=1, running=True)
            for i in range(4 * fps):
                for j in range(60 // fps):
                    tick(w, {"0": ["gas"]})
            result.append((c["z"], c["speed"], c["fuel"]))
        self.assertEqual(*result)

    def test_road100km(self):
        seed = 124
        w = new_world(seed)
        prev = 0
        for z in range(0, -100001, -1):
            x = road(z, seed)
            self.assertLess(abs(prev - x), 0.9)
            prev = x
            self.assertTrue(math.isfinite(ground(x, z, seed)))
        for i in (0, -1, -2, -87, -390, -391):
            a = art.desert(i, seed, 0)
            self.assertGreater(len(a.v), 3000)
        populate(w, 1)
        c = w["cars"]["1"]
        c["fuel"] = 1
        populate(w, 1)
        self.assertEqual(c["fuel"], 1)
        self.assertEqual(stop(1, seed)[2], -420)

    def test_eight_drivers_in_distant_locations(self):
        w = new_world(43, 8)
        w["cars"].clear()
        for j, m in enumerate(("sedan", "pickup", "wagon", "van") * 2):
            z = -100 - j * 2200
            x = road(z, 43)
            c = w["cars"][f"convoy{j}"] = vehicle(m, x, ground(x, z, 43), z, True)
            c.update(gear=1, running=True)
            p = w["people"][str(j)] = player(f"P{j}")
            p.update(car=f"convoy{j}", seat="seat_0")
        w["clock"] = 23.99
        inputs = {str(i): ["gas"] for i in range(8)}
        for _ in range(120):
            tick(w, inputs)
        self.assertLess(w["clock"], 1)
        for pid, p in w["people"].items():
            frame = network.snapshot(w, p)
            self.assertGreater(frame["cars"][p["car"]]["km"], 0.003)
            self.assertEqual(frame["people"][pid]["seat"], "seat_0")
            self.assertTrue(all(abs(o["z"] - p["z"]) < 125 for o in frame["items"].values()))

    def test_hinge_and_driver_save(self):
        old = storage.ROOT
        self.addCleanup(setattr, storage, "ROOT", old)
        with tempfile.TemporaryDirectory() as tmp:
            storage.ROOT = Path(tmp)
            w = new_world(7, 4)
            c = w["cars"]["0"] = vehicle("sedan", 0, 0, 0, True)
            w["items"].clear()
            p = w["people"]["0"] = player("QA")
            p.update(x=-3, z=-0.45)
            face(p, -0.9, 0.91, -0.47)
            self.assertEqual(aim(w, p), ("car", "0", "door_0"))
            action(w, p, "use")
            self.assertFalse(c["open"])
            action(w, p, "take")
            action(w, p, "release")
            for _ in range(45):
                tick(w, {})
            self.assertEqual(c["open"]["door_0"], 1)
            action(w, p, "enter")
            action(w, p, "ignition")
            storage.save(w, 3)
            t = storage.load(3)
            storage.restore(t, "0", player("QA"))
            self.assertEqual(t["people"]["0"]["seat"], "seat_0")
            self.assertTrue(t["cars"]["0"]["running"])
            self.assertEqual(t["cars"]["0"]["open"]["door_0"], 1)

    def test_vehicle_stops_at_wall(self):
        w = new_world(6)
        c = w["cars"]["0"] = vehicle("sedan", 0, 0, 0, True)
        c.update(running=True, gear=1)
        for _ in range(300):
            step_car(w, c, ["gas"], STEP)
        self.assertGreater(c["z"], -12)
        self.assertLess(c["health"], 100)

    def test_save_backup(self):
        old = storage.ROOT
        self.addCleanup(setattr, storage, "ROOT", old)
        with tempfile.TemporaryDirectory() as tmp:
            storage.ROOT = Path(tmp)
            w = new_world(876, 5)
            p = w["people"]["0"] = player("A")
            p["hold"] = "1"
            c = w["cars"]["0"]
            c.update(km=67.7, gear=4, lights=True)
            w["doors"]["left"] = 0.5
            storage.save(w, 1)
            w["clock"] = 12
            storage.save(w, 1)
            self.assertEqual(storage.load(1, True)["clock"], 9)
            t = storage.load(1)
            storage.restore(t, "0", player("A"))
            self.assertEqual(t["cars"], w["cars"])
            self.assertEqual(t["people"]["0"]["hold"], "1")
            self.assertEqual(t["items"], w["items"])
            self.assertEqual(t["doors"]["left"], 0.5)
            with self.assertRaises(ValueError):
                storage.load(2)


class LocalNetwork(unittest.TestCase):
    def test_eight_clients(self):
        w = new_world(12, 8)
        w["people"]["0"] = player("A")
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        host = network.Host(w, "Test", "123", port)
        self.addCleanup(host.close)

        def connect(i, code="123"):
            c = network.Client("127.0.0.1", "P" + str(i), code, port)
            self.addCleanup(c.close)
            for _ in range(200):
                host.poll()
                c.poll()
                if c.state:
                    return c
                time.sleep(0.002)
            self.fail("timeout")

        with self.assertRaisesRegex(ConnectionError, "yanlış"):
            connect(10, "ab")
        group = [connect(i) for i in range(1, 8)]
        self.assertEqual(len(w["people"]), 8)
        with self.assertRaisesRegex(ConnectionError, "dolu"):
            connect(8)
        for j in range(28):
            for c in group:
                c.poll([0, 0, ["gas"], []])
            host.poll()
            tick(w, host.keys)
            time.sleep(0.004)
        for c in group:
            self.assertEqual(len(c.view()["people"]), 8)
            self.assertLess(w["people"][c.pid]["z"], 11.0)
        group[-1].close()
        for _ in range(5):
            host.poll()
        self.assertEqual(len(w["people"]), 7)


if __name__ == "__main__":
    unittest.main()
