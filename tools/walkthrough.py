"""Play the collection route using movement keys, with no position overrides."""

from collections import deque
from math import atan2, hypot

from game.interaction import anchor
from game.layout import FLUIDS, SLOTS, dist
from game.sim import action, aim, blocked, new_world, player, tick


def walk(seed, limit):
    w = new_world(seed, limit)
    p = w["people"]["0"] = player("QA")
    car = w["cars"]["0"]
    turns = 0

    def advance(keys):
        nonlocal turns
        tick(w, {"0": keys})
        turns += 1

    def go(x, z):
        start = round(p["x"] * 2), round(p["z"] * 2)
        goal = (x * 2, z * 2)
        queue = deque([start])
        prev = {start: None}
        while queue:
            a, b = queue.popleft()
            if (a, b) == goal:
                break
            for q in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if q in prev or q in walls or abs(q[0]) > 35 or not -40 <= q[1] <= 25:
                    continue
                prev[q] = (a, b)
                queue.append(q)
        path = []
        node = goal
        while node != start:
            path.append(node)
            node = prev[node]
        for a, b in reversed(path):
            for _ in range(18):
                dx, dz = a / 2 - p["x"], b / 2 - p["z"]
                if hypot(dx, dz) < 0.065:
                    break
                p["a"] = atan2(dx, -dz)
                advance(["gas"])
            else:
                raise AssertionError(("blocked", p, a, b))

    def face(x, y, z):
        p["a"] = atan2(x - p["x"], p["z"] - z)
        p["look"] = atan2(y - 1.65, hypot(x - p["x"], z - p["z"]))

    def walkable():
        return {
            (a, b)
            for a in range(-35, 36)
            for b in range(-40, 26)
            if blocked(w, a / 2, b / 2)
            or blocked(w, a / 2 + 0.045, b / 2 + 0.045)
            or blocked(w, a / 2 - 0.045, b / 2 - 0.045)
        }

    action(w, p, "take")
    action(w, p, "release")
    for _ in range(50):
        advance([])
    walls = walkable()
    for x in (-12, 12):
        go(x, 4)
        face(x, 1.35, 7)
        action(w, p, "take")
        action(w, p, "release")
        for _ in range(52):
            advance([])
    for x in (-2, 2):
        go(x, -10)
        face(x, 1.35, -13)
        action(w, p, "take")
        action(w, p, "release")
        for _ in range(112):
            advance([])
    assert w["doors"]["left"] == w["doors"]["right"] == 1
    walls = walkable()
    for i, o in sorted(w["items"].items(), key=lambda pair: pair[1]["slot"] == "hood"):
        if o["slot"] == "sandpaper":
            continue
        x, z = o["x"], o["z"]
        choices = [
            (x + dx, z + dz)
            for dx, dz in [
                (2, 0),
                (-2, 0),
                (0, 2),
                (0, -2),
                (1.5, 1.5),
                (-1.5, 1.5),
                (1.5, -1.5),
                (-1.5, -1.5),
            ]
        ]
        for a, b in sorted(choices, key=lambda q: hypot(*q)):
            if (2 * a, 2 * b) in walls or abs(a) > 17.5 or b > 12.5:
                continue
            go(a, b)
            face(x, o["y"] + 0.36, z)
            if aim(w, p) == ("item", i, o["slot"]):
                break
        else:
            raise AssertionError(("unreachable", o))
        action(w, p, "use")
        assert p["hold"] == i
        tx, ty, tz = anchor(car, o["slot"])
        go(2.5 if tx >= 0 else -2.5, round(tz * 2) / 2)
        face(tx, ty, tz)
        action(w, p, "use")
        if o["slot"] in FLUIDS:
            for _ in range(500):
                if not p.get("pour"):
                    break
                advance(["flow"])
            assert not p.get("pour")
            if p["hold"]:
                action(w, p, "drop")
        if p["hold"]:
            raise AssertionError((p, o))
    assert set(car["parts"]) == set(SLOTS[car["model"]])
    assert car["cylinders"] == 4 and car["health"] == 78
    initial_health = car["health"]
    action(w, p, "enter")
    action(w, p, "ignition")
    action(w, p, "up")
    for _ in range(360):
        advance(["gas"])
    assert car["z"] < -24 and car["health"] == initial_health and dist(p, car) < 1
    print(
        "Walkthrough:",
        seed,
        car["model"],
        len(car["parts"]),
        "parts,",
        turns,
        "physics steps,",
        round(car["km"] * 1000),
        "metres driven",
    )


if __name__ == "__main__":
    walk(4872, 1)
    walk(370, 8)
