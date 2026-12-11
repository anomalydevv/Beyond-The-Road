"""Beyond The Road — launcher.

Akış: günlük oturumu başlat -> güncelleme -> (gerekirse yeniden başlat) -> oyun iskeleti
-> günlük oturumunu kapat. Güncelleme raylib import edilmeden çalışır; hata oyunu bloklamaz.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from AnomalyEngine import __version__  # noqa: E402
from AnomalyEngine.config import UpdateConfig  # noqa: E402
from AnomalyEngine.logging_manager import LogManager  # noqa: E402
from AnomalyEngine.settings import Settings  # noqa: E402
from AnomalyEngine.update.github_client import GitHubClient  # noqa: E402
from AnomalyEngine.update.installer import PackageInstaller  # noqa: E402
from AnomalyEngine.update.models import UpdateStatus  # noqa: E402
from AnomalyEngine.update.updater import Updater  # noqa: E402
from AnomalyEngine.update.version_store import VersionStore  # noqa: E402


def _run_update(log: LogManager) -> bool:
    config = UpdateConfig.default(ROOT)
    updater = Updater(
        config=config,
        client=GitHubClient(config),
        store=VersionStore(config.version_file),
        installer=PackageInstaller(config),
    )
    result = updater.run()
    log.info("guncelleme durumu: %s (%s)", result.status.value, result.message)
    if result.status is UpdateStatus.UPDATED and result.restart_required:
        log.info("yeniden baslatilacak (yeni surum)")
        print("[updater] güncellendi. Yeniden başlatılıyor...")
        return True
    return False


def main(argv) -> int:
    log = LogManager.get()
    log.session_start(__version__, argv)

    exit_code = 1
    try:
        settings = Settings.load(ROOT)
        selftest = "--selftest" in argv
        skip_update = (
            selftest
            or not settings.auto_update
            or "--skip-update" in argv
            or "--no-update" in argv
        )
        if not settings.auto_update and not selftest:
            log.info("auto_update kapali (settings.json); guncelleme atlandi")
        restart = False
        if not skip_update:
            try:
                restart = _run_update(log)
            except Exception as exc:  # güncelleme asla oyunu bloklamaz
                log.warning("guncelleme atlandi: %s", exc)

        if restart:
            # os.execv Windows'ta bosluklu yolu bozar; subprocess list ile guvenli.
            exit_code = subprocess.call(
                [sys.executable, str(ROOT / "main.py"), "--skip-update"], cwd=str(ROOT)
            )
            return exit_code

        from AnomalyEngine import bootstrap

        exit_code = bootstrap.selftest() if selftest else bootstrap.run()
        return exit_code
    except Exception as exc:
        log.error("kritik hata: %s", exc)
        raise
    finally:
        log.session_end(exit_code)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
