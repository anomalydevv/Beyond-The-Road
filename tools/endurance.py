"""Drive the standard fixed-step vehicle with digital controls for 100 km."""

from math import atan2

from game.layout import road
from game.physics import vehicle
from game.sim import new_world, player, tick
from game.survival import consume


def drive(target=100):
    w = new_world(44)
    c = w["cars"]["0"] = vehicle("sedan", 0, 0, -30, True)
    p = w["people"]["0"] = player("QA")
    p.update(car="0", seat="seat_0")
    c.update(running=True, fuel=55, gear=1)
    cmds = {"0": set()}
    worst = 0
    meals = 0
    for i in range(int(target * 7500)):
        k = cmds["0"]
        # Feed the simulated driver from the generated provisions. The run
        # measures vehicle stability without simulating stops to collect food.
        if p["food"] < 40:
            p["hold"] = next(key for key, o in w["items"].items() if o["slot"] == "food")
            consume(w, p, w["items"][p["hold"]])
            meals += 1
        if not i % 3:
            k.clear()
            k.add("auto")
            z = c["z"]
            offset = road(z, 44) - c["x"]
            worst = max(worst, abs(offset))
            angle = atan2(road(z - 16, 44) - c["x"], 16) - c["a"]
            if abs(angle) > 0.014:
                k.add("right" if angle > 0 else "left")
            if c["speed"] < 17:
                k.add("gas")
            if c["speed"] > 19:
                k.add("brake")
            if abs(offset) > 4.6 or not c["running"] or (i > 500 and c["speed"] < 1):
                raise AssertionError((i, c, offset))
        tick(w, cmds)
        if c["km"] >= target:
            print(
                "km:",
                round(c["km"], 3),
                "frames:",
                i + 1,
                "max lane error:",
                round(worst, 2),
                "meals:",
                meals,
                "stops:",
                len(w["visited"]),
            )
            return
    raise AssertionError("distance not reached")


if __name__ == "__main__":
    drive()
