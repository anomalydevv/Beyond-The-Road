"""Render a short 720p drive and synchronize the GPU at regular intervals."""

import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter

import pyray as r

from game import storage
from game.physics import vehicle
from main import Game


def run():
    game = Game()
    try:
        game.begin("new")
        for _ in range(8):
            r.begin_drawing()
            game.frame(1 / 60)
            r.end_drawing()
        assert game.mode == "game"
        game.w["seed"] = 44
        game.w["cars"]["0"] = vehicle("sedan", 0, 0, -36, True)
        game.w["cars"]["0"].update(running=True, speed=10.0, gear=2)
        game.w["people"]["0"].update(car="0", seat="seat_0")
        game.third = True
        game.expiry = 0
        samples = []
        for i in range(13):
            start = perf_counter()
            for _ in range(30):
                r.begin_drawing()
                game.frame(1 / 60)
                r.end_drawing()
            image = r.load_image_from_screen()
            r.unload_image(image)
            if i:
                samples.append(30 / (perf_counter() - start))
        print("720p medium, hidden, 12 x 30 frames, GPU readback each batch")
        print("FPS median", round(median(samples), 1), "minimum batch", round(min(samples), 1))
    finally:
        game.shutdown()
        game.ui.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        storage.ROOT = Path(tmp)
        r.set_config_flags(r.FLAG_WINDOW_HIDDEN | r.FLAG_MSAA_4X_HINT)
        r.init_window(1280, 720, "Dustbound benchmark")
        run()
        r.close_window()
