"""Rebuild Dustbound's non-musical sound effects from filtered noise."""

import wave
from array import array
from math import exp, sin, tau, tanh
from pathlib import Path
from random import Random

RATE = 24000


def synth(name, seconds, seed):
    rng = Random(seed)
    raw = array("h")
    low = mid = high = 0.0
    for i in range(round(seconds * RATE)):
        t = i / RATE
        n = rng.uniform(-1, 1)
        low += 0.027 * (n - low)
        mid += 0.14 * (n - mid)
        high += 0.48 * (n - high)
        if name == "gust":
            gust = 0.72 + 0.17 * sin(tau * t / seconds) + 0.09 * sin(tau * 2.1 * t)
            sample = (low * 2.75 + (mid-low) * 0.43 + 0.12 * high) * gust
        elif name == "flow":
            splash = 0.75 + 0.23 * sin(36*t + 3*sin(18*t))
            sample = (mid + 0.32 * high) * splash
            phase = t % 0.237
            sample += 0.28 * sin(tau * (285 + 2300 * phase) * phase) * exp(-32 * phase)
        else:
            sample = n * exp(-105*t) + mid * 1.4 * exp(-29*t) + low * 3.8 * exp(-11*t)
            sample += 0.86 * exp(-36*t) * sin(tau * (163*t - 480*t*t))
            if t > 0.103:
                sample += 0.21 * mid * exp(-12 * (t-0.103))
        fade = min(1, t * (7000 if name == "shot" else 25), (seconds-t)*25)
        raw.append(round(31000 * tanh(sample) * fade))
    with wave.open(str(Path(__file__).resolve().parents[1] / "assets" / f"{name}.wav"), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(raw.tobytes())


if __name__ == "__main__":
    synth("shot", 0.56, 491)
    synth("gust", 5, 409)
    synth("flow", 2.37, 167)
