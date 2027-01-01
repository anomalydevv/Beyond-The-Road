"""Public release selection, cancellation and atomic activation without a network or real saves."""

import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from game import updater as u


def package(version=u.VERSION, extra=None):
    content = io.BytesIO()
    with ZipFile(content, "w") as z:
        for name in sorted(u.REQUIRED):
            data = f'VERSION = "{version}"' if name == "game/version.py" else "test file"
            z.writestr("Dustbound/" + name, data)
        if extra:
            z.writestr(extra, "blocked")
    return content.getvalue()


def build(blob, version=u.VERSION):
    return u.Release(version, len(blob), hashlib.sha256(blob).hexdigest())


class Updater(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve() / "versions"
        base = patch.object(u, "BASE", self.base)
        base.start()
        self.addCleanup(base.stop)
        self.stop = Event()
        self.events = []

    def install(self, data, release=None):
        with patch.object(u, "fetch", side_effect=lambda *_: io.BytesIO(data)):
            return u.install(release or build(data), self.events.append, self.stop)

    def test_newer_stable_asset_only(self):
        r = build(b"zip", "0.10.0")
        asset = dict(
            name=u.filename(r.version),
            state="uploaded",
            size=r.size,
            digest="sha256:" + r.digest,
            browser_download_url=r.url,
        )
        info = dict(tag_name="v0.10.0", assets=[asset])
        self.assertEqual(u.parse_release(info, "0.9.9"), r)
        for installed in ("0.10.0", "0.11.0", "1.0.0"):
            self.assertIsNone(u.parse_release(info, installed))
        for flag in ("draft", "prerelease"):
            self.assertIsNone(u.parse_release({**info, flag: True}, "0.9.9"))
        for bad in (
            {"digest": None},
            {"size": u.MAX_ARCHIVE + 1},
            {"state": "open"},
            {"name": "other.zip"},
            {"browser_download_url": "https://example.org/update.zip"},
        ):
            with self.assertRaises(u.UpdateError):
                u.parse_release(dict(info, assets=[dict(asset, **bad)]), "0.9.9")

    def test_offline_and_no_release(self):
        with patch.object(u, "fetch", side_effect=OSError("offline")):
            release, message = u.check()
            self.assertIsNone(release)
            self.assertIn("Mevcut", message)
        with patch.object(u, "fetch", side_effect=HTTPError(u.LATEST, 404, "missing", {}, None)):
            self.assertEqual(u.check(), (None, ""))

    def test_shared_api_quota_uses_release_manifest(self):
        release = build(b"zip", "0.10.0")
        data = dict(tag_name="v0.10.0", assets=[dict(
            name=u.filename(release.version), state="uploaded", size=release.size,
            digest="sha256:" + release.digest, browser_download_url=release.url)])
        denied = HTTPError(u.LATEST, 403, "quota", {}, None)
        with patch.object(u, "fetch", side_effect=[denied, io.BytesIO(json.dumps(data).encode())]) as fetch:
            self.assertEqual(u.check("0.8.0"), (release, ""))
            self.assertEqual(fetch.call_args.args[0], u.MIRROR)

    def test_partial_download_restarts_from_empty_file(self):
        blob = package()
        with patch.object(u, "fetch", side_effect=[io.BytesIO(blob[:100]), io.BytesIO(blob)]):
            folder = u.install(build(blob), self.events.append, self.stop)
        self.assertTrue(u.valid_build(folder, u.VERSION))
        self.assertIsNone(u.installed("0.0.1"))

    def test_broken_saved_launch_still_checks_for_update(self):
        with (patch.object(u, "installed", return_value=self.base),
              patch.object(u, "start", side_effect=OSError),
              patch.object(u, "check", return_value=(None, "")) as check,
              patch.object(u.os, "name", "nt")):
            started, notice = u.launch()
            check.assert_called_once()
            self.assertFalse(started)
            self.assertIn("açılamadı", notice)

    def test_installed_only_after_first_frame(self):
        folder = self.install(package())
        self.assertTrue(folder.is_dir())
        self.assertIsNone(u.installed("0.0.1"))
        self.assertFalse((folder / ".ready").exists())
        fractions = [e.fraction for e in self.events]
        self.assertEqual(fractions, sorted(fractions))
        u.confirm_start(folder)
        self.assertTrue((folder / ".ready").exists())
        self.assertEqual(u.installed("0.0.1"), folder)
        self.assertIsNone(u.installed(u.VERSION))
        (folder / "main.py").unlink()
        self.assertIsNone(u.installed("0.0.1"))

    def test_invalid_or_truncated_download_keeps_previous_build(self):
        previous = self.install(package())
        u.confirm_start(previous)
        blob = package()
        for bad in (blob[:-8], blob + b"junk", blob[:-1] + b"X"):
            with self.assertRaises(u.UpdateError):
                self.install(bad, build(blob))
        with self.assertRaises(u.UpdateError):
            self.install(package("0.0.1"))
        self.assertEqual(u.installed("0.0.1"), previous)
        self.assertFalse(list(self.base.glob(".stage-*")))

    def test_untrusted_paths_and_redirects(self):
        for filename in (
            "Dustbound/../../other",
            "Dustbound/C:/temp/other",
            "other/file",
            "Dustbound/..\\b",
            "Dustbound/aux.txt",
            "Dustbound/game/UI.py",
        ):
            with self.assertRaises(u.UpdateError):
                self.install(package(extra=filename))
        for url in ("http://github.com/file", "https://github.com.example.org/file"):
            with self.assertRaises(u.UpdateError):
                u.GithubRedirect().redirect_request(None, None, 302, "", {}, url)
        self.assertFalse(list(self.base.iterdir()))

    def test_cancel_and_disk_full_leave_no_active_build(self):
        self.stop.set()
        with self.assertRaises(u.Cancelled):
            self.install(package())
        self.stop.clear()
        with patch("game.updater.shutil.disk_usage") as usage:
            usage.return_value.free = 0
            with self.assertRaises(u.UpdateError):
                self.install(package())
        self.assertFalse(list(self.base.iterdir()))

    def test_start_uses_new_python_and_folder(self):
        folder = self.install(package())
        with patch("game.updater.subprocess.Popen") as popen:
            u.start(folder, first=True)
            args = popen.call_args.args[0]
            self.assertEqual(args[0], str(folder / "runtime/python.exe"))
            self.assertEqual(args[-2:], ["main.py", "--after-update"])
            self.assertEqual(popen.call_args.kwargs["cwd"], folder)
