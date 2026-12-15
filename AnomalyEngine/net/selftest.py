"""Ag iskeleti saf Python dogrulamasi: `python -m AnomalyEngine.net.selftest`.

raylib gerektirmez. Loopback turu, mesaj dict turu, sunucu yer cekimi,
determinizm ve istemci apply kurallari test edilir. Cikis kodu 0 = gecti.
"""

from __future__ import annotations

import math

from AnomalyEngine.physics import AABB, PhysicsWorld, Plane, RigidBody

from .client import GameClient
from .loopback import Loopback
from .messages import BodyState, InputCommand, Snapshot, deserialize, serialize
from .server import GameServer


class _StubItem:
    """`PropField` item'ini taklit eden minimal kayit."""

    def __init__(self, body) -> None:
        self.body = body
        self.attached = False


class _StubField:
    """`PropField` yerine gecen raylibsiz fizik alani."""

    def __init__(self) -> None:
        self._world = PhysicsWorld(gravity=(0.0, -9.81, 0.0), iterations=8)
        self._items = []

    def add(self, body, attached: bool = False) -> _StubItem:
        self._world.add_body(body)
        item = _StubItem(body)
        item.attached = bool(attached)
        self._items.append(item)
        return item

    def step(self, dt: float) -> None:
        self._world.step(dt)


class _ApplyBody:
    """Istemci apply testi icin sahte govde."""

    def __init__(self, name: str, position=(0.0, 0.0, 0.0), is_static: bool = False) -> None:
        self.name = name
        self.is_static = bool(is_static)
        self.position = tuple(position)
        self.velocity = (0.0, 0.0, 0.0)
        self.orientation = (0.0, 0.0, 0.0, 1.0)
        self.teleports = 0

    def teleport(self, position) -> None:
        self.position = tuple(position)
        self.teleports += 1

    def set_orientation(self, orientation) -> None:
        self.orientation = tuple(orientation)


class _ApplyProps:
    """Istemci apply testi icin sahte props."""

    def __init__(self, bodies) -> None:
        self._bodies = list(bodies)

    def bodies(self):
        return list(self._bodies)


def _field_with_cube(start_y: float = 3.0):
    field = _StubField()
    field.add(
        RigidBody(
            Plane.through((0.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
            is_static=True,
            friction=0.85,
            name="ground",
        )
    )
    cube = RigidBody(
        AABB.from_center((0.0, start_y, 0.0), (0.35, 0.35, 0.35)),
        mass=1.0,
        restitution=0.15,
        friction=0.7,
        name="cube",
    )
    field.add(cube)
    return field, cube


def _find(snapshot: Snapshot, name: str):
    for state in snapshot.bodies:
        if state.name == name:
            return state
    return None


def _assert_snapshots_close(left: Snapshot, right: Snapshot, tolerance: float = 1e-12) -> None:
    assert len(left.bodies) == len(right.bodies), "govde sayisi farkli"
    for a, b in zip(left.bodies, right.bodies):
        assert a.name == b.name, (a.name, b.name)
        for index in range(3):
            assert abs(a.position[index] - b.position[index]) <= tolerance
            assert abs(a.velocity[index] - b.velocity[index]) <= tolerance
        for index in range(4):
            assert abs(a.orientation[index] - b.orientation[index]) <= tolerance
        assert a.active == b.active


def test_loopback() -> None:
    loop = Loopback()
    loop.client.send(InputCommand(frame=1, move_x=0.5, dt=1.0 / 60.0))
    assert loop.server.pending == 1
    message = loop.server.poll()
    assert isinstance(message, InputCommand) and message.frame == 1
    assert loop.server.poll() is None

    loop.server.send(Snapshot(frame=2, bodies=[], attached={"cube": False}))
    messages = loop.client.drain()
    assert len(messages) == 1
    assert isinstance(messages[0], Snapshot) and messages[0].frame == 2
    assert loop.client.drain() == []

    loop.close()
    assert loop.server.closed and loop.client.closed
    try:
        loop.client.send(InputCommand())
    except RuntimeError:
        pass
    else:
        raise AssertionError("kapali loopback gonderime izin vermemeli")
    print("[ok] loopback iki yonlu mesaj tasir, drain bosaltir, close kapatir")


def test_messages_roundtrip() -> None:
    command = InputCommand(
        frame=3, move_x=0.5, move_z=-0.25, run=True, jump=True, dt=0.016
    )
    assert deserialize(serialize(command)) == command

    snapshot = Snapshot(
        frame=9,
        bodies=[
            BodyState(
                name="cube",
                position=(1.0, 2.0, 3.0),
                velocity=(0.1, 0.2, 0.3),
                orientation=(0.0, 0.0, 0.0, 1.0),
                active=True,
            )
        ],
        attached={"cube": False},
    )
    assert deserialize(serialize(snapshot)) == snapshot
    assert serialize(snapshot)["bodies"][0]["position"] == [1.0, 2.0, 3.0]
    print("[ok] InputCommand/Snapshot dict turu kayipsiz")


def test_server_gravity() -> None:
    field, _cube = _field_with_cube(start_y=3.0)
    server = GameServer(field)
    for frame in range(240):
        server.submit(InputCommand(frame=frame, dt=1.0 / 60.0))
    processed = server.step()
    assert processed == 240, processed
    assert server.tick == 240

    snapshot = server.snapshot()
    state = _find(snapshot, "cube")
    assert state is not None, "snapshot'ta cube yok"
    assert abs(state.position[1] - 0.35) <= 0.02, state.position
    assert abs(state.velocity[1]) <= 0.30, state.velocity
    assert snapshot.attached.get("cube") is False
    assert snapshot.attached.get("ground") is False
    assert state.active is True
    print("[ok] server kupu dusurup zeminde durduruyor (y=%.3f)" % state.position[1])


def test_determinism() -> None:
    snapshots = []
    for _ in range(2):
        field, _cube = _field_with_cube(start_y=2.4)
        server = GameServer(field)
        for frame in range(180):
            server.submit(
                InputCommand(
                    frame=frame,
                    move_x=math.sin(frame * 0.1),
                    move_z=0.5,
                    run=(frame % 2 == 0),
                    jump=(frame % 45 == 0),
                    dt=1.0 / 60.0,
                )
            )
        server.step()
        snapshots.append(server.snapshot())
    _assert_snapshots_close(snapshots[0], snapshots[1])
    print("[ok] ayni komut dizisi iki sunucuda ayni sonucu veriyor")


def test_client_apply() -> None:
    dynamic = _ApplyBody("dynamic")
    held = _ApplyBody("held")
    attached = _ApplyBody("attached")
    static = _ApplyBody("static", is_static=True)
    props = _ApplyProps([dynamic, held, attached, static])
    snapshot = Snapshot(
        frame=7,
        bodies=[
            BodyState(
                name="dynamic",
                position=(1.0, 2.0, 3.0),
                velocity=(0.5, 0.0, -1.0),
                orientation=(0.0, 0.0, 0.0, 1.0),
                active=True,
            ),
            BodyState(
                name="held",
                position=(9.0, 9.0, 9.0),
                velocity=(1.0, 1.0, 1.0),
                orientation=(0.0, 0.0, 0.0, 1.0),
                active=True,
            ),
            BodyState(
                name="attached",
                position=(8.0, 8.0, 8.0),
                velocity=(2.0, 2.0, 2.0),
                orientation=(0.0, 0.0, 0.0, 1.0),
                active=False,
            ),
            BodyState(
                name="static",
                position=(7.0, 7.0, 7.0),
                velocity=(3.0, 3.0, 3.0),
                orientation=(0.0, 0.0, 0.0, 1.0),
                active=True,
            ),
        ],
        attached={"dynamic": False, "held": False, "attached": True, "static": False},
    )

    client = GameClient(None)
    applied = client.apply(snapshot, props, held=held)
    assert applied == 1, applied
    assert dynamic.position == (1.0, 2.0, 3.0)
    assert dynamic.velocity == (0.5, 0.0, -1.0)
    assert dynamic.teleports == 1
    assert held.teleports == 0 and held.position == (0.0, 0.0, 0.0)
    assert attached.teleports == 0 and attached.position == (0.0, 0.0, 0.0)
    assert static.teleports == 0 and static.position == (0.0, 0.0, 0.0)
    assert client.attached["attached"] is True

    client.held = held
    assert client.apply(snapshot, props) == 1, "self.held de atlanmali"
    assert held.teleports == 0
    print("[ok] client.apply teleport eder; held/attached/statik atlar")


def test_server_run_transport() -> None:
    field, _cube = _field_with_cube(start_y=2.0)
    loop = Loopback()
    server = GameServer(field)
    server.attach_transport(loop.server)
    client = GameClient(loop.client)

    snapshots = []
    for frame in range(10):
        client.send_input(0.0, 0.0, run=False, jump=False, dt=1.0 / 60.0)
        server.run()
        snapshot = client.receive()
        assert snapshot is not None, "snapshot gelmedi"
        assert snapshot.frame == frame + 1, snapshot.frame
        snapshots.append(snapshot)

    assert client.frame == 10
    assert server.tick == 10
    assert snapshots[-1].bodies, "snapshot bos olmamali"
    cube = _find(snapshots[-1], "cube")
    assert cube is not None and cube.position[1] < 2.0, "kup dusmus olmali"
    loop.close()
    server.close()
    client.close()
    print("[ok] server.run loopback'ten komut alip snapshot yaziyor")


def main() -> None:
    tests = (
        test_loopback,
        test_messages_roundtrip,
        test_server_gravity,
        test_determinism,
        test_client_apply,
        test_server_run_transport,
    )
    failures = 0
    for test in tests:
        try:
            test()
        except Exception as exc:  # noqa: BLE001 - selftest her hatayi raporlar
            failures += 1
            print("[FAIL] %s: %s" % (test.__name__, exc))
        else:
            print("[PASS] %s" % test.__name__)
    if failures:
        print("%d TEST BASARISIZ" % failures)
        raise SystemExit(1)
    print("TUM TESTLER GECTI (%d)" % len(tests))


if __name__ == "__main__":
    main()
