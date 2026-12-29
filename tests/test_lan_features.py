"""Local LAN integration using this machine's own IPv4 address when available."""

import json
import math
import socket
import time
import unittest
from unittest.mock import patch

from game import customs, network, sim
from game.layout import MODELS, SLOTS, dist
from game.physics import vehicle
from game.vehicles import component


class HostFeatures(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(43, 8)
        self.p = self.w["people"]["0"] = sim.player("Ada")
        self.p.update(z=-55)

    def test_eight_seats_discovery_and_transfer(self):
        w = self.w
        ip = network.address()
        with socket.socket() as sock:
            sock.bind((ip, 0))
            port = sock.getsockname()[1]
        host = network.Host(w, "Sınıf", "test", port)
        self.addCleanup(host.close)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.settimeout(1)
            udp.sendto(network.HELLO, (ip, port))
            for _ in range(8):
                host.poll()
                time.sleep(0.002)
            self.assertEqual(json.loads(udp.recv(512)), ["Sınıf", 1, 8, True])
        clients = []

        def connect(n):
            c = network.Client(ip, "Öğrenci " + str(n), "test", port)
            clients.append(c)
            self.addCleanup(c.close)
            return c

        def until(check):
            end = time.monotonic() + 4
            while time.monotonic() < end:
                host.poll()
                for client in clients:
                    client.poll([0, 0, [], []])
                if check():
                    return
                time.sleep(0.002)
            self.fail("LAN timeout")

        for i in range(7):
            connect(i)
        until(lambda: all(c.state and len(c.state["people"]) == 8 for c in clients))
        a, b = clients[:2]
        src = w["people"][a.pid]
        dest = w["people"][b.pid]
        dest.update(x=0, z=-810)
        network.control(w, a.pid, [0, 0, [], [["teleport", 1], ["tester", 1]]])
        self.assertGreater(dist(src, dest), 500)
        host.move_player(a.pid, b.pid)
        until(lambda: all(dist(c.view()["people"][a.pid], dest) < 4 for c in clients))
        host.move_player(a.pid, "0")
        until(lambda: all(dist(c.view()["people"][a.pid], self.p) < 4 for c in clients))
        clients.remove(b)
        b.close()
        until(lambda: b.pid not in w["people"])
        with self.assertRaises(ValueError):
            host.move_player(a.pid, b.pid)
        rejoined = connect(1)
        until(lambda: rejoined.state and len(rejoined.state["people"]) == 8)
        self.assertEqual(rejoined.state["people"][rejoined.pid]["name"], "Öğrenci 1")

    def test_safe_teleport(self):
        w, p = self.w, self.p
        q = w["people"]["1"] = sim.player("Ali")
        q.update(hp=15, food=34, vy=-25, car="0", seat="seat_0", drag="room0", total_km=8)
        w["cars"]["0"]["running"] = True
        with patch("game.sim.blocked", return_value=True), self.assertRaises(ValueError):
            sim.teleport(w, q, p)
        self.assertEqual(q["car"], "0")
        sim.teleport(w, q, p)
        self.assertFalse(w["cars"]["0"]["running"])
        self.assertEqual(
            (q["hp"], q["food"], q["vy"], q["total_km"], q["car"], q["drag"]), (15, 34, 0, 8, "", "")
        )
        self.assertFalse(sim.blocked(w, q["x"], q["z"]))
        q["dead"] = True
        with self.assertRaises(ValueError):
            sim.teleport(w, q, p)

    def test_cars_and_graphics(self):
        w, p = self.w, self.p
        for model in MODELS:
            car = w["cars"][model] = vehicle(model, 0, 0, -55 - 10 * len(w["cars"]), True)
            self.assertEqual(car["parts"], list(SLOTS[model]))
            self.assertFalse(sim.fault(car))
        car = list(w["cars"].values())[1]
        p.update(x=car["x"] + 2.6, z=car["z"], a=-math.pi / 2, look=-0.5)
        for k in (*customs.SPRAYS, *customs.DECALS):
            self.assertTrue(component("sedan", k).v)
            p["hold"] = sim.item(w, k, "sedan", (p["x"], 1, p["z"]))
            sim.action(w, p, "use")
            self.assertFalse(p["hold"], p["msg"])
            self.assertEqual(car["paint" if k in customs.SPRAYS else "decal"], k)
        self.assertEqual(customs.finish(car, True)[3], 0)

    def test_swing(self):
        w, p = self.w, self.p
        for side in (-1, 1, 0):
            p["hold"] = key = sim.item(w, "food", "truck", (0, 1, -56))
            for _ in range(28):
                p["a"] += side * 0.18
                sim.tick(w, {})
            sim.action(w, p, "drop")
            o = w["items"][key]
            lateral = o["vx"] * math.cos(p["a"]) + o["vz"] * math.sin(p["a"])
            if side:
                self.assertGreater(lateral * side, 8)
            else:
                self.assertAlmostEqual(lateral, 0)
