"""Install stable Windows builds side by side, outside the source tree and saves."""

import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import tempfile
import time
from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Thread
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zipfile import BadZipFile, ZipFile
from zlib import error as ZlibError

from .version import VERSION

REPO = "anomalydevv/Beyond-The-Road"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
MIRROR = f"https://github.com/{REPO}/releases/latest/download/Dustbound-update.json"
DOWNLOAD = f"https://github.com/{REPO}/releases/download"
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Dustbound" / "versions"
MAX_ARCHIVE = 160 * 1024 * 1024
MAX_CONTENTS = 480 * 1024 * 1024
CHUNK = 128 * 1024
NUMBER = r"(?:0|[1-9][0-9]{0,5})"
SEMVER = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
INSTALL_NAME = rf"({SEMVER})-[0-9a-f]{{16}}"
REQUIRED = {
    "main.py",
    "runtime/python.exe",
    "game/version.py",
    "game/network.py",
    "game/sim.py",
    "game/physics.py",
    "game/ui.py",
    "game/updater.py",
    "game/update_window.py",
    "assets/desert.mjpg",
}
NETWORK_ERRORS = (OSError, HTTPException, ValueError, RecursionError)
INSTALL_ERRORS = (*NETWORK_ERRORS, BadZipFile, ZlibError, EOFError, NotImplementedError)


class UpdateError(ValueError):
    pass


class IncompleteDownload(UpdateError):
    pass


class Cancelled(Exception):
    pass


@dataclass(frozen=True)
class Release:
    version: str
    size: int
    digest: str

    @property
    def url(self):
        return f"{DOWNLOAD}/v{self.version}/{filename(self.version)}"


@dataclass(frozen=True)
class Progress:
    stage: str
    fraction: float
    detail: str


def filename(version):
    return f"Dustbound-{version}-Okul-Windows.zip"


def version_key(version):
    if not isinstance(version, str) or not re.fullmatch(SEMVER, version):
        raise UpdateError("Beklenmeyen sürüm numarası.")
    return tuple(map(int, version.split(".")))


class GithubRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urlsplit(newurl)
        allowed = {
            "github.com",
            "release-assets.githubusercontent.com",
            "objects.githubusercontent.com",
            "github-releases.githubusercontent.com",
        }
        if target.scheme != "https" or target.netloc not in allowed:
            raise UpdateError("İndirme adresi doğrulanamadı.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, timeout):
    req = Request(
        url,
        headers={
            "User-Agent": f"Dustbound/{VERSION}",
            "Accept": "application/vnd.github+json" if url == LATEST else "application/octet-stream",
        },
    )
    return build_opener(GithubRedirect()).open(req, timeout=timeout)


def parse_release(data, current):
    if not isinstance(data, dict):
        raise UpdateError("Sürüm bilgisi okunamadı.")
    if data.get("draft") or data.get("prerelease"):
        return None
    tag = data.get("tag_name")
    if not isinstance(tag, str) or not tag.startswith("v"):
        raise UpdateError("Sürüm bilgisi geçersiz.")
    version = tag[1:]
    if version_key(version) <= version_key(current):
        return None
    assets = data.get("assets")
    if isinstance(assets, list):
        for asset in assets:
            if not isinstance(asset, dict) or asset.get("name") != filename(version):
                continue
            size = asset.get("size")
            digest = asset.get("digest")
            if (
                asset.get("state") == "uploaded"
                and type(size) is int
                and 0 < size <= MAX_ARCHIVE
                and isinstance(digest, str)
                and re.fullmatch("sha256:[0-9a-f]{64}", digest)
            ):
                # Never use an executable or a URL supplied by release notes.
                release = Release(version, size, digest[7:])
                if asset.get("browser_download_url") == release.url:
                    return release
    raise UpdateError("Windows paketi henüz hazır değil.")


def latest(current=VERSION):
    # Shared networks can exhaust the public GitHub API quota. The release
    # also carries a small manifest with the same, strictly validated fields.
    try:
        with fetch(LATEST, 4) as response:
            raw = response.read(512 * 1024 + 1)
    except (OSError, HTTPException) as exc:
        if isinstance(exc, HTTPError):
            exc.close()
        try:
            with fetch(MIRROR, 4) as response:
                raw = response.read(512 * 1024 + 1)
        except HTTPError as fallback:
            fallback.close()
            if fallback.code == 404 and isinstance(exc, HTTPError) and exc.code == 404:
                return None
            raise
    if len(raw) > 512 * 1024:
        raise UpdateError("Sürüm bilgisi çok büyük.")
    return parse_release(json.loads(raw), current)


def check(current=VERSION):
    # Limit startup latency even when Windows DNS or a proxy is unresponsive.
    result = SimpleQueue()

    def worker():
        try:
            result.put((latest(current), ""))
        except UpdateError as exc:
            result.put((None, str(exc)))
        except NETWORK_ERRORS:
            result.put((None, "Güncelleme denetlenemedi. Mevcut sürüm açıldı."))

    Thread(target=worker, daemon=True).start()
    try:
        return result.get(timeout=8.5)
    except Empty:
        return None, "Bağlantı yavaş. Mevcut sürüm açıldı."


def ensure_active(cancel):
    if cancel.is_set():
        raise Cancelled


def download(release, target, report, cancel):
    sha = hashlib.sha256()
    total = 0
    start = time.monotonic()
    with fetch(release.url, 10) as src, target.open("xb") as dest:
        while True:
            ensure_active(cancel)
            chunk = src.read(CHUNK)
            if not chunk:
                break
            total += len(chunk)
            if total > release.size:
                raise UpdateError("Paket boyutu beklenenden büyük.")
            dest.write(chunk)
            sha.update(chunk)
            elapsed = max(time.monotonic() - start, 0.1)
            detail = (
                f"{total / 1e6:.1f} / {release.size / 1e6:.1f} MB    •    {total / 1e6 / elapsed:.1f} MB/sn"
            )
            report(Progress("Paket indiriliyor", 0.83 * total / release.size, detail))
    if total != release.size:
        raise IncompleteDownload("İndirme yarıda kesildi.")
    if sha.hexdigest() != release.digest:
        raise UpdateError("İndirilen paket doğrulanamadı.")


def members(archive):
    files = {}
    total = 0
    for info in archive.infolist():
        parts = info.filename.split("/")
        if (
            len(parts) < 2
            or parts[0] != "Dustbound"
            or info.orig_filename != info.filename
            or info.flag_bits & 1
            or info.is_dir()
            or stat.S_ISLNK(info.external_attr >> 16)
            or len(parts) > 16
            or any(
                not re.fullmatch(r"[a-zA-Z0-9_.+-]+", part)
                or part.endswith(".")
                or re.fullmatch(r"(?i)(con|nul|aux|prn|com[0-9]|lpt[0-9])", part.split(".")[0])
                for part in parts[1:]
            )
        ):
            raise UpdateError("Paket geçersiz bir dosya yolu içeriyor.")
        relative = "/".join(parts[1:])
        total += info.file_size
        if total > MAX_CONTENTS or len(files) >= 5000 or relative.lower() in files:
            raise UpdateError("Paketin içeriği geçersiz.")
        files[relative.lower()] = (relative, info)
    if not REQUIRED.issubset(files) or not total:
        raise UpdateError("Gerekli oyun dosyaları eksik.")
    return list(files.values()), total


def install(release, report, cancel):
    BASE.mkdir(exist_ok=True, parents=True)
    report(Progress("GitHub’a bağlanılıyor", 0, "Paket hazırlanıyor"))
    with tempfile.TemporaryDirectory(dir=BASE, prefix=".stage-") as tmp:
        directory = Path(tmp)
        package = directory / "build.zip"
        ensure_active(cancel)
        if shutil.disk_usage(BASE).free < release.size:
            raise UpdateError("İndirme için diskte yer yok.")
        for attempt in range(2):
            try:
                download(release, package, report, cancel)
                break
            except (TimeoutError, ConnectionError, HTTPException, HTTPError, IncompleteDownload) as exc:
                if isinstance(exc, HTTPError):
                    exc.close()
                    if exc.code not in (408, 429, 500, 502, 503, 504):
                        raise
                if attempt:
                    raise
                package.unlink(missing_ok=True)
                report(Progress("Bağlantı kesildi", 0, "İndirme yeniden deneniyor"))
                if cancel.wait(1):
                    raise Cancelled
        ensure_active(cancel)
        report(Progress("Dosyalar doğrulanıyor", 0.84, "İndirme tamamlandı"))
        game = directory / "game-build"
        with ZipFile(package) as archive:
            files, total = members(archive)
            if shutil.disk_usage(BASE).free < total + 1024 * 1024:
                raise UpdateError("Kurulum için diskte yer yok.")
            written = 0
            for relative, info in files:
                ensure_active(cancel)
                dest = game / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as inp, dest.open("xb") as out:
                    while block := inp.read(CHUNK):
                        ensure_active(cancel)
                        out.write(block)
                        written += len(block)
                report(
                    Progress(
                        "Yeni sürüm kuruluyor", 0.85 + 0.14 * written / max(1, total), "Kayıtların korunuyor"
                    )
                )
        if not valid_build(game, release.version):
            raise UpdateError("Paketteki sürüm numarası uyuşmuyor.")
        ensure_active(cancel)
        final = BASE / f"{release.version}-{secrets.token_hex(8)}"
        game.rename(final)
        return final


def valid_build(folder, version):
    if any(not (folder / name).is_file() for name in REQUIRED):
        return False
    source = (folder / "game/version.py").read_text(encoding="utf-8")
    return f'VERSION = "{version}"' in source.splitlines()


def installed(current=VERSION):
    try:
        name = (BASE / "current.txt").read_text("ascii").strip()
        match = re.fullmatch(INSTALL_NAME, name)
        if match and version_key(match[1]) > version_key(current):
            folder = BASE / name
            if folder.resolve().parent == BASE.resolve() and valid_build(folder, match[1]):
                return folder
    except (OSError, UnicodeError, RuntimeError):
        return None
    return None


def confirm_start(folder):
    # Called by the new build only after the main menu has actually rendered.
    match = re.fullmatch(INSTALL_NAME, folder.name)
    if not match or match[1] != VERSION or folder.parent != BASE.resolve():
        return
    if installed() is None:
        marker = BASE / f".active-{secrets.token_hex(8)}"
        marker.write_text(folder.name, encoding="ascii")
        marker.replace(BASE / "current.txt")
    (folder / ".ready").touch()


def start(folder, first=False):
    args = [str(folder / "runtime/python.exe"), "-X", "utf8", "-B", "main.py"]
    if first:
        args.append("--after-update")
    return subprocess.Popen(args, cwd=folder, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def launch():
    if os.name != "nt":
        return False, ""
    launch_error = ""
    saved = installed()
    if saved:
        try:
            start(saved)
            return True, ""
        except OSError:
            launch_error = "Kurulu güncelleme açılamadı. Yerel sürüm açıldı."
    release, message = check()
    if release is None:
        return False, launch_error or message
    from .update_window import show

    return show(release)
