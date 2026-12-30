"""Trades, physical panel transfers and reconnects with reused player IDs."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from game import customs, devices, network, physics, ragdoll, sim, storage, survival
from game.interaction import attached
from game.layout import GARAGE_VENDOR, MODELS, ROOF


def point_at(p, c, slot):
    x, y, z = attached(c, slot)
    dx = 0 if slot == "hood" else 1.75 if slot == "door_0" else -1.75
    dz = 2 if slot == "hood" else 0
    p.update(x=x - dx, y=0, z=z - dz, a=math.atan2(dx, -dz),
             look=math.atan2(y - p["height"], math.hypot(dx, dz)))


class StickerTests(unittest.TestCase):
    def setUp(self):
        self.w = sim.new_world(30, 4)
        self.p = self.w["people"]["0"] = sim.player("Ada")
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.home = Path(home.name)
        root = patch.object(storage, "ROOT", self.home)
        root.start()
        self.addCleanup(root.stop)

    def buy(self, name):
        p = self.p
        p.update(x=GARAGE_VENDOR[0], z=GARAGE_VENDOR[1] + 2.1)
        self.assertTrue(devices.counter(self.w, p))
        self.assertFalse(sim.blocked(self.w, p["x"], p["z"]))
        cost = devices.price(self.w, name)
        before = p["cash"]
        cmd = [0, 0, [], [["trade", tuple(devices.PRICES).index(name)]]]
        network.control(self.w, "0", cmd)
        self.assertEqual(p["cash"], before - cost)
        self.assertEqual(self.w["items"][p["hold"]]["slot"], name)

    def test_shop_photos_preview_every_model_and_panel(self):
        w, p = self.w, self.p
        self.assertEqual({f.stem for f in Path("assets").glob("*.png")}, set(customs.PHOTOS))
        self.assertTrue(set(customs.STICKERS) <= devices.PRICES.keys())
        for j, model in enumerate(MODELS):
            c = w["cars"]["0"] = physics.vehicle(model, 0, 0, -75, True)
            p["cash"] = 250
            for i, panel in enumerate(("hood", "door_0", "door_1")):
                name = customs.PHOTOS[(j + i) % len(customs.PHOTOS)]
                self.buy(name)
                point_at(p, c, panel)
                key, view = sim.sticker_preview(w, p)
                self.assertEqual(key, "0")
                self.assertEqual(view["stickers"][panel], name)
                self.assertNotIn(panel, c.get("stickers", {}))
                self.assertNotIn(panel, network.snapshot(w, p)["cars"]["0"].get("stickers", {}))
                sim.action(w, p, "use")
                self.assertFalse(p["hold"])
                self.assertEqual(c["stickers"], view["stickers"])
            self.buy("cleaner")
            point_at(p, c, "hood")
            sim.action(w, p, "use")
            self.assertEqual(set(c["stickers"]), {"door_0", "door_1"})

    def test_moving_car_and_missing_hood_do_not_consume_photo(self):
        w, p = self.w, self.p
        self.buy("ekip")
        c = w["cars"]["0"] = physics.vehicle("sedan", 0, 0, -72, True)
        point_at(p, c, "hood")
        c["speed"] = 6
        for _ in range(2):
            self.assertIsNone(sim.sticker_preview(w, p))
            sim.action(w, p, "use")
            self.assertTrue(p["hold"])
            self.assertFalse(c.get("stickers"))
            c["speed"] = 0
            if "hood" in c["parts"]:
                c["parts"].remove("hood")

    def test_photo_travels_with_removed_and_detached_panels(self):
        w, p = self.w, self.p
        c = w["cars"]["0"] = physics.vehicle("sedan", 0, 0, -71, True)
        c["stickers"] = {"hood": "spor", "door_0": "ismail"}
        point_at(p, c, "hood")
        sim.action(w, p, "remove")
        self.assertEqual(w["items"][p["hold"]]["sticker"], "spor")
        self.assertNotIn("hood", c["stickers"])
        sim.action(w, p, "use")
        self.assertEqual(c["stickers"]["hood"], "spor")
        key = str(w["serial"])
        physics.detach(w, c, "door_0", 0, 0, 0, 0)
        self.assertEqual(w["items"][key]["sticker"], "ismail")
        self.assertNotIn("door_0", c["stickers"])

    def test_cash_on_ground_and_one_collector_after_reload(self):
        w, p = self.w, self.p
        for key, champion in (("a", False), ("b", True), ("c", False)):
            w["zombies"][key] = survival.zombie(w, 0, -63, champion)
            w["zombies"][key]["runner"] = key == "c"
            ragdoll.fall(w, key, 0, 1)
        self.assertEqual(sorted(d["value"] for d in w["cash_drops"].values()), [5, 10, 20])
        storage.save(w, 1)
        t = storage.load(1)
        storage.restore(t, "0", sim.player("Ada"))
        storage.restore(t, "3", sim.player("Deniz"))
        for q in t["people"].values():
            q.update(x=0, z=-63)
        self.assertEqual(len(network.snapshot(t, t["people"]["3"])["cash_drops"]), 3)
        survival.collect_cash(t)
        survival.collect_cash(t)
        self.assertFalse(t["cash_drops"])
        self.assertEqual(sum(q["cash"] for q in t["people"].values()), 35)

    def test_single_sticker_gift_shared_by_entire_world_across_saves(self):
        w, p = self.w, self.p
        q = w["people"]["1"] = sim.player("Efe")
        for shopper in (p, q):
            self.assertEqual(shopper["cash"], 0)
            shopper.update(x=GARAGE_VENDOR[0], z=GARAGE_VENDOR[1] + 2)
        for slot in ("cleaner", "switch"):
            sim.action(w, q, "trade", tuple(devices.PRICES).index(slot))
            self.assertFalse(w["sticker_claimed"])
        p["cash"] = 70
        for pid in ("1", "0"):
            network.control(w, pid, [0, 0, [], [["gift", tuple(devices.PRICES).index("ibo")]]])
        self.assertTrue(q["hold"])
        self.assertFalse(p["hold"])
        self.assertEqual(p["cash"], 70)
        self.assertTrue(network.snapshot(w, p)["sticker_claimed"])
        sim.action(w, q, "trade", -1)
        self.assertTrue(q["hold"])
        self.assertEqual(q["cash"], 0)
        storage.save(w, 2)
        t = storage.load(2)
        storage.restore(t, "0", sim.player("Ada"))
        storage.restore(t, "2", sim.player("Efe"))
        storage.restore(t, "3", sim.player("Yeni"))
        for slot in customs.STICKERS:
            self.assertEqual(devices.price(t, slot), devices.PRICES[slot])
        self.assertTrue(t["items"][t["people"]["2"]["hold"]]["gift"])
        sim.action(t, t["people"]["0"], "trade", tuple(devices.PRICES).index("ibo"))
        self.assertEqual(t["people"]["0"]["cash"], 10)
        self.assertEqual(devices.price(sim.new_world(123), "mahmut"), 0)

    def test_save_full_guest_and_disconnected_guest(self):
        w, p = self.w, self.p
        p.update(z=-82, a=0.13)
        sim.test_supply(w, p, "mahmut_car")
        key = next(i for i in w["cars"] if i != "0")
        c = w["cars"][key]
        c["parts"].append(ROOF)
        c.update(fuel=7.39, decal="race", cylinders=6)
        jet = sim.item(w, "jet", "sedan", (0, 1, -82))
        w["items"][jet].update(weld=["cars", key, 0, 1, 0, 0, 0])
        a = w["people"]["1"] = sim.player("Deniz")
        gun = sim.item(w, "rifle", "sedan", (0, 1, -82))
        w["items"][gun]["ammo"] = 5
        a.update(car=key, seat=ROOF, cash=223, hold=gun, hp=74, food=57, a=1.12, look=-0.18)
        b = w["people"]["2"] = sim.player("Efe")
        b.update(x=-3.04, z=-89, cash=43, hold=sim.item(w, "ibo2", "sedan", (-3, 1, -89)))
        sim.remove_player(w, "2")
        storage.save(w, 3)
        self.assertIn(gun, w["items"])
        t = storage.load(3)
        storage.restore(t, "0", sim.player("Ada"))
        self.assertEqual(t["people"]["0"]["z"], -82)
        self.assertNotIn(gun, t["items"])
        storage.restore(t, "1", sim.player("Efe"))
        storage.restore(t, "3", sim.player("Deniz"))
        rider, walker = t["people"]["3"], t["people"]["1"]
        self.assertEqual((walker["x"], walker["z"], walker["cash"]), (-3.04, -89, 43))
        self.assertEqual(t["items"][walker["hold"]]["slot"], "ibo2")
        for field in ("car", "seat", "hold", "cash", "hp", "food", "a", "look"):
            self.assertEqual(rider[field], a[field])
        self.assertEqual(t["items"][rider["hold"]]["ammo"], 5)
        for field in ("parts", "paint", "stickers", "fuel", "cylinders", "decal"):
            self.assertEqual(t["cars"][key][field], c[field])
        self.assertEqual(t["items"][jet]["weld"], w["items"][jet]["weld"])
        self.assertFalse(t["guests"])
        sim.remove_player(t, "3")
        walker.update(car=key, seat=ROOF)
        storage.restore(t, "2", sim.player("Deniz"))
        self.assertFalse(t["people"]["2"]["car"])
        self.assertEqual(t["people"]["2"]["hold"], gun)
        self.assertLess(sim.dist(t["people"]["2"], c), 13)

    def test_folder_roundtrip_without_opening_network_sockets(self):
        w = self.w
        with patch("socket.socket", side_effect=AssertionError("Socket opened")):
            host = network.Host(w, "Ortak", "test", folder=self.home)
            try:
                with self.assertRaises(ValueError):
                    network.Host(w, "Ortak", "", folder=self.home)
                denied = network.Client("", "Efe", "wrong", folder=self.home, title="Ortak")
                try:
                    with self.assertRaisesRegex(ConnectionError, "Oda şifresi yanlış"):
                        deadline = time.monotonic() + 3
                        while time.monotonic() < deadline:
                            host.poll()
                            denied.poll()
                            time.sleep(0.01)
                finally:
                    denied.close()
                self.assertEqual(list(w["people"]), ["0"])
                client = network.Client("", "Efe", "test", folder=self.home, title="Ortak")
                try:
                    deadline = time.monotonic() + 5
                    bought = False
                    while time.monotonic() < deadline:
                        host.poll()
                        actions = []
                        if client.state and not bought:
                            w["people"][client.pid].update(x=GARAGE_VENDOR[0], z=GARAGE_VENDOR[1] + 2)
                            actions = [["trade", tuple(devices.PRICES).index("mahmut")]]
                            bought = True
                        client.poll([0, 0, [], actions])
                        if client.state and client.state["people"][client.pid]["hold"]:
                            break
                        time.sleep(0.01)
                    else:
                        self.fail("Folder join or trade timed out")
                    guest = client.state["people"][client.pid]
                    self.assertEqual(guest["cash"], 0)
                    self.assertTrue(client.state["sticker_claimed"])
                    self.assertEqual(client.state["items"][guest["hold"]]["slot"], "mahmut")
                finally:
                    client.close()
            finally:
                host.close()
        self.assertFalse(list(self.home.iterdir()))
