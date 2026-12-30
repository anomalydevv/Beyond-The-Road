"""One weather clock for the renderer, tyre adhesion, saved worlds and LAN."""

from functools import lru_cache
from math import cos, sin
from random import Random
from typing import NamedTuple

from .layout import biome, clamp


class Conditions(NamedTuple):
    clouds: float
    rain: float
    storm: float
    wet: float
    flash: float
    wind: float
    time: float
    drift: float
    bearing: float

    @property
    def name(self):
        if self.storm > 0.22:
            return "Fırtına"
        if self.rain > 0.035:
            return "Yağmur"
        if self.clouds > 0.38:
            return "Bulutlu"
        return "Açık"


def ease(x):
    t = clamp(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


@lru_cache(maxsize=8)
def front(seed, index):
    rng = Random(seed * 71393 + index)
    return (
        rng.uniform(92, 195),
        rng.uniform(98, 158),
        rng.uniform(0.69, 1.0),
        rng.uniform(0.62, 1.0) if index % 3 != 1 else 0.0,
        rng.choice((-1, 1)),
    )


@lru_cache(maxsize=8)
def conditions(seed, tick):
    # A front every eight minutes. The trailing wet surface dries more slowly.
    time = tick / 60.0
    index = int(time // 480)
    start, duration, strength, storminess, direction = front(seed, index)
    t = time % 480 - start
    clouds = ease((t + 42) / 48) * ease((duration + 45 - t) / 55)
    core = ease((t - 18) / 23) * ease((duration - 16 - t) / 25)
    storm = core * storminess
    rain = ease(t / 18) * ease((duration - t) / 24) * strength * (0.63 + 0.37 * storm)
    wet = ease(t / 32) * ease((duration + 71 - t) / 79) * strength
    # Short cloud illumination at sparse intervals, never a full-frame white flash.
    pulse = (t + seed % 19) % 19.7
    flash = storm * max(0.0, 1.0 - abs(pulse - 0.24) / 0.23) ** 2
    wind = direction * (1.2 + storminess * 4 + 1.1 * sin(t * 0.87))
    drift = direction * ((1.2 + storminess * 4) * t - 1.1 / 0.87 * cos(t * 0.87))
    bearing = sin((int((t + seed % 19) // 19.7) + seed % 101 + index) * 13.7) * 1.82
    return Conditions(clouds, rain, storm, wet, flash, wind * rain, time, drift, bearing)


def sheltered(x, z):
    return abs(x) < 17.95 and abs(z) < 12.95


def dust(seed, tick, x, z):
    # A dry front after the rain has passed, fading at the desert boundaries.
    t = (tick / 60) % 480 - (363 + seed % 14)
    if not 0 < t < 72 or biome(z) or sheltered(x, z):
        return 0
    edge = (160 - z) % 800
    return ease(t / 15) * ease((72 - t) / 19) * ease(min(edge, 800 - edge) / 60)
