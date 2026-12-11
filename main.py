"""Beyond The Road — launcher.

Akış: güncelleme kontrolü/uygulaması -> (gerekirse yeniden başlat) -> oyun iskeleti.
Güncelleme raylib import edilmeden çalışır; ağ hatasında mevcut sürümle devam eder.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from AnomalyEngine.config import UpdateConfig  # noqa: E402
from AnomalyEngine.update.models import UpdateStatus  # noqa: E402
from AnomalyEngine.update.updater import Updater  # noqa: E402
from AnomalyEngine.update.github_client import GitHubClient  # noqa: E402
from AnomalyEngine.update.installer import PackageInstaller  # noqa: E402
from AnomalyEngine.update.version_store import VersionStore  # noqa: E402


def _run_update() -> None:
    config = UpdateConfig.default(ROOT)
    updater = Updater(
        config=config,
        client=GitHubClient(config),
        store=VersionStore(config.version_file),
        installer=PackageInstaller(config),
    )
    result = updater.run()
    if result.status is UpdateStatus.UPDATED and result.restart_required:
        print("[updater] güncellendi. Yeniden başlatılıyor...")
        os.execv(sys.executable, [sys.executable, str(ROOT / "main.py"), "--skip-update"])


def main(argv) -> int:
    skip_update = "--skip-update" in argv or "--no-update" in argv
    if not skip_update:
        try:
            _run_update()
        except Exception as exc:  # güncelleme asla oyunu bloklamaz
            print("[updater] atlandı: {0}".format(exc))

    from AnomalyEngine import bootstrap

    return bootstrap.run()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
