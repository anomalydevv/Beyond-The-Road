import math
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from game import actors, carry, network, physics, sim, storage, survival


def mounted(model="bike", speed=16, z=-65):
    w = sim.new_world(44)
    w["items"].clear()
    c = w["cars"]["0"] = physics.vehicle(model, 0, 0, z, True)
    p = w["people"]["0"] = sim.player("Efe")
    sim.enter(w, p, "0")
    c.update(speed=speed, gear=2, running=True)
    return w, p, c


class RiderTests(unittest.TestCase):
    def test_bank_and_lift_build_gradually(self):
        for key, field, limit in (("right", "roll", .52), ("duck", "wheelie", .63)):
            w, p, c = mounted()
            samples = []
            for frame in range(1, 101):
                sim.tick(w, {"0": ["gas", "auto", key]})
                if frame in (6, 25, 42, 100):
                    samples.append(abs(c[field]))
            self.assertLess(samples[0], .08)
            self.assertTrue(all(a < b for a, b in zip(samples, samples[1:])))
            self.assertTrue(.49 < samples[-1] <= limit)
            for _ in range(48):
                sim.tick(w, {"0": ["brake"]})
            self.assertLess(abs(c[field]), .02)
            self.assertEqual(p["car"], "0")

    def test_light_bump_and_lean_keep_rider_on_bike(self):
        w, p, c = mounted(speed=9, z=-9)
        c["roll"] = .88
        for _ in range(90):
            sim.tick(w, {})
        self.assertEqual(p["car"], "0")
        self.assertNotIn("motion", c)
        self.assertLess(abs(c["speed"]), 2)

    def test_fallen_bike_stops_near_rider(self):
        w, p, c = mounted(speed=55)
        c["roll"] = 1.15
        for _ in range(240):
            sim.tick(w, {})
        self.assertFalse(p["car"])
        self.assertLess(math.hypot(c["x"], c["z"] + 65), 9)
        self.assertLess(abs(c["speed"]), .5)

    def recover(self, w, p):
        self.assertFalse(p["car"] or p["seat"])
        self.assertIn("fall", p)
        start = p["x"], p["y"], p["z"]
        standing = False
        for _ in range(285):
            sim.tick(w, {})
            if "fall" not in p:
                break
            standing |= "stand" in p["fall"]
            self.assertLess(p["y"] - start[1], 2.)
            self.assertLess(math.dist(start, (p["x"], p["y"], p["z"])), 12.)
        self.assertTrue(standing)
        self.assertNotIn("fall", p)
        self.assertTrue(0 < p["hp"] < 100)
        self.assertFalse(sim.blocked(w, p["x"], p["z"]))

    def test_fall_on_roll_or_pitch_even_without_an_impact(self):
        for field, value in (("roll", 1.1), ("roll", -2.8), ("flip", math.pi), ("pitch", -1.55)):
            with self.subTest(field=field, value=value):
                w, p, c = mounted(speed=18)
                c[field] = value
                sim.tick(w, {})
                self.assertFalse(c["running"])
                self.recover(w, p)

    def test_garage_impacts_distinguish_cabin_from_exposed_rider(self):
        for model, speed, fall in (("bike", 5, False), ("bike", 12, True), ("sedan", 12, False),
                                   ("sedan", 22, True), ("truck", 55, True)):
            with self.subTest(model=model, speed=speed):
                w, p, c = mounted(model, speed, -9)
                for _ in range(45):
                    sim.tick(w, {})
                    if p.get("fall"):
                        break
                if fall:
                    self.recover(w, p)
                else:
                    self.assertEqual(p["car"], "0")
                    self.assertEqual(p["hp"], 100)

    def test_fall_survives_save_and_only_pose_goes_to_guests(self):
        w, p, c = mounted(speed=32, z=-50)
        other = w["cars"]["1"] = physics.vehicle("sedan", 0, 0, -56, True)
        other["a"] = math.pi/2
        for _ in range(18):
            sim.tick(w, {})
        self.assertIn("prev", p["fall"])
        guest = network.snapshot(w, p)["people"]["0"]["fall"]
        self.assertNotIn("prev", guest)
        self.assertEqual(len(guest["nodes"]), 11)
        self.assertGreater(p["z"], other["z"])
        sim.action(w, p, "enter")
        self.assertFalse(p["car"])
        with tempfile.TemporaryDirectory() as folder, patch.object(storage, "ROOT", Path(folder)):
            storage.save(w, 1)
            w = storage.load(1)
            p = sim.player("Efe")
            storage.restore(w, "0", p)
        self.recover(w, p)

    def test_passenger_and_driver_leave_distinct_seats_on_hard_hit(self):
        w, driver, car = mounted("sedan", 30, -9)
        passenger = w["people"]["1"] = sim.player("Ada")
        car["speed"] = 0
        sim.enter(w, passenger, "0")
        self.assertEqual(passenger["seat"], "seat_1")
        car["speed"] = 30
        for _ in range(10):
            sim.tick(w, {})
        self.assertIn("fall", passenger)
        self.assertIn("fall", driver)
        self.assertLess(driver["x"], passenger["x"])
        for _ in range(150):
            sim.tick(w, {})
        for p in (driver, passenger):
            self.assertFalse(p["car"] or p.get("fall"))
            self.assertFalse(sim.blocked(w, p["x"], p["z"]))


class SkinTests(unittest.TestCase):
    def test_bar_contact_and_unreachable_door_handle(self):
        bike = physics.vehicle("bike", 0, 0, -65, True)
        for direction in (-1, 1):
            bike.update(speed=26, turn=.18*direction, roll=-.5*direction)
            parts = list(actors.rider_pose(bike, 1, 0))
            for index, side in ((9, -1), (16, 1)):
                x, z = physics.rotate(side*.29, .047, bike["turn"])
                self.assertLess(math.dist(parts[index][1], (x, .982, z-.445)), .001)
            pose = list(actors.pose(target=(5*direction, 1., -2), grip=1))
            hand = pose[9 if direction < 0 else 16][1]
            self.assertLessEqual(math.dist(hand, (direction*.248, 1.09, 0)), .736)

    def test_guns_stay_in_both_hands(self):
        w = sim.new_world(44)
        p = sim.player("Efe")
        for slot in survival.GUNS:
            for duck in (0, 1):
                for look in (-1.5, -.4, 0, .4, 1.5):
                    p.update(x=0, y=0, z=0, a=0, height=1.65-.61*duck, look=look)
                    gun = {"slot": slot}
                    carry.hold_gun(w, p, gun)
                    target = gun["x"], gun["y"], gun["z"]
                    parts = list(actors.pose(carry=1, duck=duck, target=target, weapon=(slot, look)))
                    for index, side in ((9, -1), (16, 1)):
                        grip = actors.weapon_grip(slot, side, look)
                        point = tuple(a+b for a, b in zip(target, grip))
                        self.assertLess(math.dist(parts[index][1], point), .001)

    def test_one_closed_skin_and_bounded_stretch(self):
        points, _, indices, weights = actors.surface(False)
        edges = Counter()
        for a, b, c in zip(*[iter(indices)]*3):
            edges.update(tuple(sorted(edge)) for edge in ((a, b), (b, c), (c, a)))
        self.assertEqual(set(edges.values()), {2})
        self.assertEqual(len(points)-len(edges)+len(indices)//3, 2)
        bike = physics.vehicle("bike", 0, 0, -65, True)
        bike.update(roll=-.48, turn=.15, speed=29)
        for pose in (actors.rider_pose(bike, 1, 0), actors.pose(grip=1, target=(.28, 1., -.68)),
                     actors.pose(carry=1, target=(.22, 1.38, -.37), weapon=("rifle", 0))):
            rows = actors.soft_palette(list(pose))
            self.assertEqual(len(rows)+1, actors.BONE_ROWS)
            moved = []
            for (x, y, z), weight in zip(points, weights):
                i, j, t = actors.binding(weight)
                mat = [actors.mix(rows[i*3+k], rows[j*3+k], t) for k in range(3)]
                moved.append(tuple(a*x+b*y+c*z+d for a, b, c, d in mat))
            for i, j in edges:
                if weights[i][0] in actors.ARMS or weights[j][0] in actors.ARMS:
                    self.assertLess(math.dist(moved[i], moved[j]), 4*math.dist(points[i], points[j]))
