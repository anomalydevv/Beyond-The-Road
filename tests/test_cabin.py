import math
import unittest
from unittest.mock import patch

from game.actors import pose
from game.layout import MODELS, PROFILE, SLOTS
from game.physics import vehicle
from game.sim import action, enter, new_world, player, tick
from main import Game


class Cabin(unittest.TestCase):
    def setup_car(self, model):
        self.w = new_world(44, 8)
        self.w["items"].clear()
        self.p = self.w["people"]["0"] = player("Test")
        self.c = self.w["cars"]["0"] = vehicle(model, 0, 0, 0, True)
        x, _, z = SLOTS[model]["door_0"]
        self.p.update(x=x - 0.55, z=z + 0.67 * PROFILE[model][3])

    def move(self, *keys, frames=38):
        for _ in range(frames):
            tick(self.w, {"0": keys})

    def test_crouch_crosses_only_a_real_opening(self):
        for model in MODELS:
            for mode in ("closed", "open", "missing", "standing"):
                with self.subTest(model=model, mode=mode):
                    self.setup_car(model)
                    if mode == "missing":
                        self.c["parts"].remove("door_0")
                    elif mode != "closed":
                        self.c["open"]["door_0"] = 1
                    self.move("right", "run" if mode == "standing" else "duck")
                    self.assertFalse(self.p["car"])
                    if mode in ("closed", "standing"):
                        self.assertFalse(self.p.get("cabin"))
                        self.assertLess(self.p["x"], SLOTS[model]["door_0"][0])
                        continue
                    self.assertEqual(self.p["cabin"], "0")
                    self.move()
                    self.assertLess(self.p["height"], 1.2)
                    self.move("left", frames=48)
                    self.assertFalse(self.p["cabin"])

    def test_driver_and_passenger_reach_and_release(self):
        for model in MODELS:
            for index in (0, 1):
                with self.subTest(model=model, index=index):
                    self.setup_car(model)
                    self.c["a"] = 0.35
                    enter(self.w, self.p, "0", f"seat_{index}")
                    self.p["a"] += math.pi * (index - 0.5)
                    action(self.w, self.p, "take")
                    slot = f"door_{index}"
                    self.assertEqual(self.p["drag_car"], ("0", slot))
                    for value in (0.16, -0.16):
                        for _ in range(19):
                            action(self.w, self.p, "drag", value)
                            self.move(frames=1)
                        self.assertEqual(self.c["open"][slot], float(value > 0))
                        parts = list(pose(1, target=self.p["target"], grip=self.p["grip"]))
                        hands = [pos for name, pos, *_ in parts if name == "hand"]
                        self.assertLess(math.dist(self.p["target"], hands[index]), 1e-6)
                    action(self.w, self.p, "release")
                    self.move(frames=12)
                    self.assertFalse(self.p["drag_car"])
                    self.assertNotIn("target", self.p)

    @patch("main.r")
    def test_mouse_direction_and_focus_release(self, ray):
        self.setup_car("sedan")
        game = Game.__new__(Game)
        game.cfg = {"keys": {}, "auto": False, "sens": 1}
        game.yaw = game.look = game.wait = 0
        game.prev_car = ""
        ray.is_key_pressed.return_value = False
        ray.is_mouse_button_pressed.return_value = False
        ray.is_mouse_button_released.return_value = False
        ray.is_mouse_button_down.side_effect = lambda button: button == 0
        self.p["drag_car"] = ("0", "door_0")
        for x, y, sign in ((-5, 0, 1), (0, 5, 1), (5, 0, -1), (0, -5, -1)):
            delta = ray.get_mouse_delta.return_value
            delta.x, delta.y = x, y
            event, amount = game.command(self.p, True)[3][0]
            self.assertEqual(event, "drag")
            self.assertGreater(amount * sign, 0)
        self.assertEqual(game.command(self.p, False)[3], [["release", 0]])
