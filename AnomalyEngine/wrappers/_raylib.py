"""pyray'ı sessizce içe aktarır; kurulu değilse anlamlı hata üretir."""

from __future__ import annotations

import contextlib
import io

_IMPORT_ERROR = None
rl = None

try:
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        import pyray as rl  # noqa: F401
except ImportError as exc:  # raylib kurulu değil
    _IMPORT_ERROR = exc


def require():
    if rl is None:
        raise RuntimeError(
            "pyray/raylib kurulu degil. Kurmak icin: pip install raylib ({0})".format(
                _IMPORT_ERROR
            )
        )
    return rl
