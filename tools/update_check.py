"""Exercise the actual update window and packaged main menu in a temporary profile."""

import argparse
import hashlib
import os
import subprocess
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import pyray as r

from game import update_window, updater
from game.version import VERSION

# Both windows use a real OpenGL context. Only visibility and exit timing are
# overridden so the packaged entry point can run unattended in a clean profile.
CHILD = """
import pyray as r
import runpy
import sys
flags=r.set_config_flags
r.set_config_flags=lambda value:flags(value|r.FLAG_WINDOW_HIDDEN)
r.window_should_close=lambda:r.get_time()>2.5
sys.argv=sys.argv[1:]
runpy.run_path('main.py',run_name='__main__')
"""


def run(live, package=None):
    flags = r.set_config_flags
    popen = subprocess.Popen
    children = []
    frames = set()
    progress = []
    draw = update_window.draw

    def capture(ui, version, status, error, remaining):
        if error:
            raise RuntimeError(error)
        action = draw(ui, version, status, error, remaining)
        progress.append(status.fraction)
        frames.add(ui.film.idx)
        return action

    def spawn(args, **kwargs):
        assert args[-2:] == ["main.py", "--after-update"]
        proc = popen([*args[:-2], "-c", CHILD, *args[-2:]], **kwargs)
        children.append(proc)
        return proc

    with tempfile.TemporaryDirectory(prefix="Dustbound QA ") as tmp, ExitStack() as stack:
        profile = Path(tmp).resolve()
        stack.enter_context(
            patch.dict(os.environ, LOCALAPPDATA=str(profile), DUSTBOUND_HOME=str(profile / "saves"))
        )
        stack.enter_context(patch.object(updater, "BASE", profile / "Dustbound" / "versions"))
        stack.enter_context(
            patch.object(r, "set_config_flags", lambda value: flags(value | r.FLAG_WINDOW_HIDDEN))
        )
        stack.enter_context(patch.object(subprocess, "Popen", spawn))
        stack.enter_context(patch.object(update_window, "draw", capture))
        if live:
            release = updater.latest("0.0.0")
            if not release or release.version != VERSION:
                raise RuntimeError("GitHub sürümü bu kaynakla eşleşmiyor")
        else:
            package = package or Path(updater.filename(VERSION))
            digest = hashlib.sha256(package.read_bytes()).hexdigest()
            release = updater.Release(VERSION, package.stat().st_size, digest)
            stack.enter_context(patch.object(updater, "fetch", lambda url, timeout: package.open("rb")))
        stack.enter_context(patch.object(update_window, "VERSION", "0.0.0"))
        try:
            assert update_window.show(release) == (True, "")
        finally:
            for proc in children:
                try:
                    proc.wait(timeout=20)
                except subprocess.TimeoutExpired:
                    proc.terminate()
                    proc.wait()
                    raise
        assert len(children) == 1 and children[0].returncode == 0
        assert updater.installed("0.0.0") and updater.installed(VERSION) is None
        assert max(progress) == 1 and len(frames) > 1 and -1 not in frames
        print(f"OK {VERSION}, {release.size} bytes, {len(frames)} video frames, menu started")
        print("SHA256", release.digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--package", type=Path)
    args = parser.parse_args()
    run(args.live, args.package)
