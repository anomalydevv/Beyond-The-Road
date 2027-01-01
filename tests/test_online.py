import asyncio
import unittest

from game import network, server


class RoomTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_world_and_rejoin(self):
        request = dict(protocol=network.PROTOCOL, room="Anadolu", name="Ada", create=2, code="çöl")
        room, first = server.enter(request, object())
        try:
            with self.assertRaisesRegex(ValueError, "kullanımda"):
                server.enter(request, object())
            join = dict(request, create=0, name="Efe")
            with self.assertRaisesRegex(ValueError, "yanlış"):
                server.enter(dict(join, code=""), object())
            with self.assertRaisesRegex(ValueError, "kullanılıyor"):
                server.enter(dict(join, name="ada"), object())
            other, second = server.enter(join, object())
            self.assertIs(room, other)
            with self.assertRaisesRegex(ValueError, "dolu"):
                server.enter(dict(join, name="Can"), object())
            room.world["people"][first]["cash"] = 21
            room.remove(first)
            self.assertIn(second, room.world["people"])
            _, returning = server.enter(dict(request, create=0), object())
            self.assertEqual(room.world["people"][returning]["cash"], 21)
        finally:
            for pid in list(room.writers):
                room.remove(pid)
            await asyncio.wait_for(room.task, 1)
        self.assertFalse(server.rooms)

    async def test_invalid_requests_do_not_allocate_rooms(self):
        request = dict(protocol=network.PROTOCOL, room="Test", name="Ada", create=2, code="")
        for change in (dict(create=9), dict(create=True), dict(name=" "), dict(protocol=-1),
                       dict(room=""), dict(code=[]), dict(create=0)):
            with self.assertRaises(ValueError):
                server.enter(dict(request, **change), object())
        self.assertFalse(server.rooms)
