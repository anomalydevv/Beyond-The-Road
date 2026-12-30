"""Dustbound için yerel test ve paket denetimi. GitHub'a veri göndermez."""

import argparse
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from game.updater import filename, members
from game.version import VERSION
from tools.portable import project_files

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / ".dustbound-dev"
DISCOVER = ("unittest", "discover", "-s", "tests")


@dataclass(frozen=True)
class Job:
    name: str
    args: tuple[str, ...]
    cwd: Path = ROOT
    timeout: int = 180


def fingerprint(packaging):
    paths = (
        set(project_files())
        | set(Path("tools").glob("*.py"))
        | {Path("Baslat.cmd"), Path("requirements.txt")}
    )
    if packaging:
        paths.update(Path("wheels").glob("*.whl"))
    return {p: hashlib.sha256(p.read_bytes()).digest() for p in paths}


def execute(job):
    start = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix="Dustbound QA ") as home:
        env = dict(
            os.environ,
            LOCALAPPDATA=home,
            DUSTBOUND_HOME=str(Path(home) / "saves"),
            PYTHONIOENCODING="utf-8",
            PYTHONUTF8="1",
        )
        # The scripts rely on assert, including when the caller uses optimized Python.
        env.pop("PYTHONOPTIMIZE", None)
        env.pop("PYTHONPATH", None)
        exe = sys.executable
        if job.cwd != ROOT:
            exe = str(job.cwd / "runtime" / "python.exe")
            env["PATH"] = str(Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32")
        command = [exe, "-B", "-X", "utf8", "-m", *job.args]
        if job.args == ("Baslat.cmd",):
            command = ["cmd.exe", "/d", "/c", "Baslat.cmd", "--test"]
        try:
            result = subprocess.run(
                command,
                cwd=job.cwd,
                check=False,
                env=env,
                timeout=job.timeout,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
            )
            output = result.stdout.strip()
            ok = result.returncode == 0
        except subprocess.TimeoutExpired as exc:
            output = (exc.stdout or b"").decode("utf-8", "replace") + f"\n{job.timeout} saniyelik süre doldu."
            ok = False
        except (OSError, UnicodeError) as exc:
            output = str(exc)
            ok = False
    count = None
    if job.args == DISCOVER:
        match = re.search(r"^Ran (\d+) tests? in ", output, re.MULTILINE)
        count = int(match[1]) if match else 0
        if not count or "skipped=" in output:
            output += "\nTest bulunamadı veya test atlandı."
            ok = False
    return ok, time.perf_counter() - start, count, output


def stage(archive, folder):
    with ZipFile(archive) as package:
        members(package)
        names = set(package.namelist())
        for source in project_files():
            name = "Dustbound/" + source.as_posix()
            if name not in names or package.read(name) != source.read_bytes():
                raise ValueError(f"Paket kaynakla uyuşmuyor • {source}")
        # Extraction also verifies the CRC for each bundled runtime file.
        package.extractall(folder)
    return folder / "Dustbound"


def run(args, work, log):
    before = fingerprint(args.paket)
    for path in before:
        if path.suffix == ".py":
            compile(path.read_bytes(), str(path), "exec")
    workers = 1 if args.seri else min(4, max(1, (os.cpu_count() or 2) - 1))
    archive = work / filename(VERSION)
    counts = []

    def results(pending):
        ok = True
        for future in as_completed(pending):
            passed, elapsed, count, output = future.result()
            if count is not None:
                counts.append(count)
            label = "GEÇTİ" if passed else "HATA"
            note = f" • {count} test" if count is not None else ""
            line = f"{label:6} {elapsed:6.2f} sn   {pending[future]}{note}"
            log.append(line + "\n" + output)
            print(line, flush=True)
            if not passed:
                ok = False
                print("\n".join(output.splitlines()[-16:]), flush=True)
        return ok

    def submit(*jobs):
        return {pool.submit(execute, job): job.name for job in jobs}

    jobs = [
        Job("Oyun testleri", DISCOVER),
        Job("Raylib menü ve yerel ağ", ("tools.acceptance",)),
        Job("İki tamirhane rotası", ("tools.walkthrough",)),
    ]
    if args.paket:
        jobs.append(Job("Windows paketi", ("tools.portable", str(archive))))
    print(f"Dustbound {VERSION} • En fazla {workers} eşzamanlı işlem", flush=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        long_run = submit(Job("100 km sürüş", ("tools.endurance",), timeout=900)) if args.tam else {}
        ok = results(submit(*jobs))
        if args.paket and ok:
            game = stage(archive, work)
            ok = results(
                submit(Job("Paket testleri", DISCOVER, game), Job("Paket başlatıcısı", ("Baslat.cmd",), game))
            )
            if ok and counts[0] != counts[1]:
                raise ValueError("Kaynak ile paketteki test sayısı farklı.")
            if ok:
                ok = results(
                    submit(
                        Job("Videolu kurulum ve ana menü", ("tools.update_check", "--package", str(archive)))
                    )
                )
        if args.tam and ok:
            ok = results(submit(Job("Oyun görüntüleri", ("tools.road_views", "1280", str(OUT / "preview")))))
        if long_run and not next(iter(long_run)).done():
            print("100 km sürüş devam ediyor…", flush=True)
        if not results(long_run) or not ok:
            return False
        # Avoid CPU or GPU contention during frame timing.
        if args.tam:
            for title, module in (
                ("720p sürüş", "tools.benchmark"),
                ("Grafik profilleri", "tools.scene_benchmark"),
            ):
                if not results(submit(Job(title, (module,), timeout=360))):
                    return False
    if before != fingerprint(args.paket):
        raise ValueError("Çalışma sırasında dosyalar değişti. Güncel kodu tekrar denetle.")
    if args.paket:
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        target = OUT / archive.name
        archive.replace(target)
        log.append(f"{target}\nSHA256 {digest}")
        print("Doğrulanan paket", target, flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--paket", action="store_true", help="Windows paketini oluştur ve kendi Python ortamında dene"
    )
    parser.add_argument(
        "--tam", action="store_true", help="Paket, 100 km sürüş, sahne görüntüleri ve performans ölçümü"
    )
    parser.add_argument("--seri", action="store_true", help="Aynı işleri sırayla çalıştır")
    args = parser.parse_args()
    args.paket = args.paket or args.tam
    os.chdir(ROOT)
    OUT.mkdir(exist_ok=True)
    start = time.perf_counter()
    log = []
    try:
        with tempfile.TemporaryDirectory(dir=OUT) as tmp:
            ok = run(args, Path(tmp), log)
    except (OSError, ValueError, SyntaxError, BadZipFile) as exc:
        ok = False
        log.append(str(exc))
        print(exc)
    summary = ("Başarılı" if ok else "Başarısız") + f" • Toplam {time.perf_counter() - start:.2f} sn"
    report = OUT / "son.log"
    report.write_text("\n\n".join([summary, *log]) + "\n", encoding="utf-8")
    print(summary, "•", report.relative_to(ROOT))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
