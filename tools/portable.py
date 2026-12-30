"""Build a self-contained Windows folder from local CPython and bundled wheels."""

import io
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from game.customs import PHOTOS
from game.updater import filename, members
from game.version import VERSION


def project_files():
    for name in PHOTOS:
        yield Path("assets") / f"{name}.png"
    for pattern in (
        "game/*.py",
        "tools/acceptance.py",
        "tests/*.py",
        "main.py",
        "README.md",
        "assets/*.json",
        "assets/*.mjpg",
        "assets/*.wav",
    ):
        yield from Path().glob(pattern)


def build(output):
    if sys.platform != "win32" or sys.version_info[:2] != (3, 14) or sys.maxsize < 2**32:
        raise RuntimeError("64 bit Windows Python 3.14 gerekli")
    root = Path(sys.base_prefix)
    prefix = "Dustbound/"
    runtime = prefix + "runtime/"
    lib = io.BytesIO()
    with ZipFile(lib, "w") as std:
        for path in (root / "Lib").rglob("*.py"):
            relative = path.relative_to(root / "Lib")
            if relative.parts[0] not in {
                "site-packages",
                "test",
                "tkinter",
                "ensurepip",
                "idlelib",
                "turtledemo",
                "venv",
            }:
                std.write(path, relative.as_posix())
    with ZipFile(output, "x", ZIP_DEFLATED, compresslevel=5) as z:
        for path in project_files():
            z.write(path, prefix + path.as_posix())
        for file in (
            "python.exe",
            "python314.dll",
            "python3.dll",
            "vcruntime140.dll",
            "vcruntime140_1.dll",
            "LICENSE.txt",
        ):
            z.write(root / file, runtime + file)
        for path in (root / "DLLs").iterdir():
            if path.suffix in (".dll", ".pyd") and not path.name.startswith(
                ("tcl", "_test", "_tkinter", "_ctypes_test")
            ):
                z.write(path, runtime + path.name)
        z.writestr(runtime + "python314.zip", lib.getvalue())
        z.writestr(runtime + "python314._pth", "python314.zip\n.\n..\n")
        for pattern in ("raylib-*-cp314-*.whl", "cffi-*-cp314-*.whl", "pycparser-3.12-*.whl"):
            with ZipFile(next(Path("wheels").glob(pattern))) as wheel:
                for item in wheel.namelist():
                    z.writestr(runtime + item, wheel.read(item))
        z.writestr(
            prefix + "Baslat.cmd",
            """@echo off
setlocal
cd /d "%~dp0"
if /i "%~1"=="--test" goto test
set "MODE="
if /i "%~1"=="--offline" set "MODE=--offline"
"runtime\\python.exe" -X utf8 -B main.py %MODE%
if errorlevel 1 pause
exit /b
:test
"runtime\\python.exe" -X utf8 -B -m tools.acceptance
exit /b %errorlevel%
""".replace("\n", "\r\n"),
        )

    with ZipFile(output) as package:
        members(package)
        if package.testzip():
            raise ValueError("Paket doğrulanamadı")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else filename(VERSION))
