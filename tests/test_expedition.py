import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from game import disasters, network, sim, storage, survival, weather
from game.interaction import attached, seat_eye
from game.layout import CAPS, MODELS, ROOF, dist, ground, stop
from game.physics import vehicle


def face(p, target):
    x, y, z = target
    dx, dz = x - p["x"], z - p["z"]
    p.update(a=math.atan2(dx, -dz), look=math.atan2(y - p["y"] - p["height"], math.hypot(dx, dz)))


class Expedition(unittest.TestCase):
    def setUp(self):
        w = self.w = sim.new_world(44, 2)
        w["items"].clear()
        self.p = w["people"]["0"] = sim.player("Ece")
        self.c = w["cars"]["0"] = vehicle("sedan", 0, 0, -72, True)
        self.p.update(x=2.4, z=-72)

    def run_ticks(self, n, *keys):
        for _ in range(n):
            sim.tick(self.w, {"0": keys})

    def test_held_flow_precision_limit_and_release(self):
        w, p, c = self.w, self.p, self.c
        p["hold"] = sim.item(w, "fuel", "sedan", (2, 1, -72))
        face(p, attached(c, "fuel"))
        sim.action(w, p, "fill")
        self.run_ticks(30, "flow", "run")
        self.run_ticks(10)
        self.assertNotIn("pour", p)
        self.assertAlmostEqual(c["fuel"], 19.1)
        cmd = [p["a"], p["look"], ["flow"], [["dose", 0.7], ["fill", 0]]]
        self.run_ticks(100, *network.control(w, "0", cmd))
        self.assertAlmostEqual(p["poured"], 0.7)
        self.assertAlmostEqual(c["fuel"], 19.8)
        self.assertAlmostEqual(c["fuel"] + w["items"][p["hold"]]["amount"], 44)
        self.assertNotIn("pour", p)
        c["fuel"] = CAPS["fuel"] - 0.03
        sim.action(w, p, "fill")
        self.run_ticks(5, "flow")
        self.assertEqual(c["fuel"], CAPS["fuel"])
        self.assertAlmostEqual(p["poured"], 0.03)

    def test_target_is_not_reversed_when_held_to_empty(self):
        w, p = self.w, self.p
        p["hold"] = sim.item(w, "oil", "sedan", (2, 1, -72))
        can = w["items"][p["hold"]]
        can["amount"] = 0.08
        peer = w["items"][sim.item(w, "fuel", "sedan", (2.4, 0, -74))]
        peer.update(amount=0)
        face(p, (2.4, 0.36, -74))
        sim.action(w, p, "use")
        self.run_ticks(100, "flow")
        self.assertEqual((can["amount"], peer["slot"]), (0, "oil"))
        self.assertAlmostEqual(peer["amount"], 0.08)
        sim.action(w, p, "fill")
        self.run_ticks(2, "flow")
        self.run_ticks(2)
        self.assertGreater(can["amount"], 0)
        self.assertLess(can["amount"], 0.08)
        self.assertNotIn("pour", p)

    def test_install_occupy_exit_and_remove_all_models(self):
        for model in MODELS:
            with self.subTest(model=model):
                w = sim.new_world(44, 2)
                c = w["cars"]["0"] = vehicle(model, 0, 0, -72, True)
                p = w["people"]["0"] = sim.player("Ece")
                p.update(x=2.4, z=-72)
                face(p, attached(c, ROOF))
                p["hold"] = sim.item(w, "seat_0", model, sim.held_position(p))
                sim.action(w, p, "use")
                self.assertIn(ROOF, c["parts"])
                q = w["people"]["1"] = dict(sim.player("Efe"), x=p["x"], z=p["z"], a=p["a"], look=p["look"])
                sim.action(w, q, "enter")
                self.assertEqual(q["seat"], ROOF)
                sim.action(w, p, "remove")
                self.assertIn(ROOF, c["parts"])
                p["hold"] = sim.item(w, "rifle", model, sim.held_position(p))
                gun = p["hold"]
                face(p, seat_eye(c, ROOF))
                sim.action(w, p, "use")
                self.assertEqual(q["hold"], gun)
                self.assertFalse(p["hold"])
                c["speed"] = 4
                sim.action(w, q, "enter")
                self.assertEqual(q["seat"], ROOF)
                c["speed"] = 0
                sim.action(w, q, "enter")
                self.assertFalse(q["car"])
                self.assertEqual(q["hold"], gun)
                face(p, attached(c, ROOF))
                sim.action(w, p, "remove")
                self.assertNotIn(ROOF, c["parts"])
                self.assertEqual(w["items"][p["hold"]]["slot"], "seat_0")

    def test_passenger_hits_from_eye_and_cannot_drive(self):
        w, p, c = self.w, self.p, self.c
        p["hold"] = sim.item(w, "smg", "sedan", (2, 1, -72))
        sim.action(w, p, "enter")
        self.assertEqual(p["seat"], "seat_1")
        sim.action(w, p, "ignition")
        self.assertFalse(c["running"])
        x, y, z = seat_eye(c, p["seat"])
        enemy = w["zombies"]["test"] = survival.zombie(w, x + 8, z, False)
        p.update(a=math.pi/2, look=math.atan2(enemy["y"] + 0.94 - y, 8))
        self.run_ticks(16, "fire")
        self.assertNotIn("test", w["zombies"])
        self.assertEqual(w["items"][p["hold"]]["ammo"], 68)
        self.assertLess(dist(w["items"][p["hold"]], c), 1.6)

    def test_tornado_pulls_and_releases_without_deleting_parts(self):
        w, p, c = self.w, self.p, self.c
        sim.enter(w, p, "0")
        c["open"]["door_0"] = 1
        c["rust"]["door_0"] = 0.28
        before = set(c["parts"])
        loose = sim.item(w, "lamp_1", "sedan", (0, 0, -69))
        fixed = sim.item(w, "lamp_0", "sedan", (0, 0, -69))
        w["items"][fixed]["weld"] = ("world",)
        disasters.start(w, p, manual=True)
        w["tornado"].update(x=9, z=-73, vx=0, vz=0, born=-300)
        self.run_ticks(65)
        self.assertGreater(c["side"], 0.5)
        self.assertNotIn("door_0", c["parts"])
        self.assertNotIn("door_0", c["open"])
        self.assertGreater(w["items"][loose]["y"], 0.1)
        self.assertNotIn(fixed, w["moving"])
        self.run_ticks(600)
        lost = before - set(c["parts"])
        self.assertLessEqual(len(lost), 3)
        self.assertIn("seat_0", c["parts"])
        self.assertCountEqual(lost, [v["slot"] for k, v in w["items"].items() if k not in (loose, fixed)])
        self.assertEqual(next(v for v in w["items"].values() if v["slot"] == "door_0")["rust"], 0.28)
        w["tick"] = round(w["tornado"]["born"] + 60 * disasters.LIFETIME)
        self.run_ticks(600)
        self.assertNotIn("tornado", w)
        self.assertNotIn(loose, w["moving"])

    def test_storm_clock_shelter_and_persistence(self):
        w, p, c = self.w, self.p, self.c
        c["parts"].append(ROOF)
        p["hold"] = sim.item(w, "rifle", c["model"], sim.held_position(p))
        sim.action(w, p, "enter")
        w["tick"] = int((weather.front(44, 0)[0] + 55) * 60)
        self.run_ticks(31)
        self.assertIn("tornado", w)
        self.assertEqual(p["seat"], ROOF)
        state = network.snapshot(w, p)
        self.assertEqual(state["tornado"]["x"], w["tornado"]["x"])
        with TemporaryDirectory() as d, patch.object(storage, "ROOT", Path(d)):
            storage.save(w, 1)
            resumed = storage.load(1)
            storage.restore(resumed, "0", sim.player("Ece"))
            sim.tick(resumed, {})
            self.assertEqual(resumed["people"]["0"]["seat"], ROOF)
            self.assertIn(p["hold"], resumed["items"])
            self.assertIn("tornado", resumed)
        c.update(x=0, z=0)
        w["tornado"].update(x=0, z=-2, vx=0, vz=0, born=w["tick"]-270)
        self.run_ticks(120)
        self.assertEqual((c["x"], c["z"], p["hp"]), (0, 0, 100))
        self.assertEqual(weather.dust(44, 400*60, 0, 0), 0)
        self.assertGreater(weather.dust(44, 400*60, 0, -90), 0.9)

    def test_clan_alerts_attacks_vehicle_and_rewards_once(self):
        w, p, c = self.w, self.p, self.c
        sim.populate(w, 3)
        group = w["camps"]["3"]
        x, _, z, _ = stop(3, 44)
        self.assertEqual(sum(e["champion"] for e in w["zombies"].values()), 1)
        self.assertGreaterEqual(len(group["members"]), 5)
        c.update(x=x+40, y=ground(x+40, z, 44), z=z, running=True)
        sim.enter(w, p, "0")
        self.run_ticks(1)
        self.assertGreater(group["alert"], w["tick"])
        self.assertTrue(all(e["gait"] for e in w["zombies"].values()))
        enemy = w["zombies"][group["members"][0]]
        enemy.update(x=c["x"]-1.5, z=c["z"], attack=1)
        self.run_ticks(1)
        self.assertLess(c["health"], 100)
        self.assertEqual(p["hp"], 100)
        before = w["serial"]
        for key in group["members"]:
            survival.ragdoll.fall(w, key, 0, 2)
        self.run_ticks(4)
        sim.populate(w, 3)
        self.assertEqual(w["serial"], before+3)
        self.assertFalse(network.snapshot(w, p)["camps"]["3"]["members"])
