"""Güncelleme akışını yöneten ince orkestratör."""

from __future__ import annotations

import logging
from typing import Optional

from ..config import UpdateConfig
from .github_client import GitHubClient
from .installer import InstallerError, PackageInstaller
from .models import UpdateError, UpdateResult, UpdateStatus
from .version_store import VersionStore


class Updater:
    def __init__(
        self,
        config: UpdateConfig,
        client: GitHubClient,
        store: VersionStore,
        installer: PackageInstaller,
    ) -> None:
        self._config = config
        self._client = client
        self._store = store
        self._installer = installer
        self._log = self._build_logger()

    def run(self) -> UpdateResult:
        local = self._store.read()
        self._log.info("yerel commit: %s", local or "(yok)")

        try:
            remote = self._client.get_remote_commit()
        except UpdateError as exc:
            self._log.warning("uzak commit alınamadı: %s", exc)
            return UpdateResult(UpdateStatus.FAILED, local, None, str(exc))

        if remote == local:
            self._log.info("güncel: %s", remote)
            return UpdateResult(UpdateStatus.UP_TO_DATE, local, remote, "güncel")

        self._log.info("güncelleme bulundu: %s -> %s", local or "(yok)", remote)
        try:
            archive = self._client.download_zipball(remote)
            changed = self._installer.apply(archive)
            self._store.write(remote)
        except (UpdateError, InstallerError, OSError) as exc:
            self._log.error("güncelleme uygulanamadı: %s", exc)
            return UpdateResult(UpdateStatus.FAILED, local, remote, str(exc))

        self._log.info("%d dosya güncellendi", len(changed))
        return UpdateResult(
            UpdateStatus.UPDATED,
            local,
            remote,
            "{0} dosya güncellendi".format(len(changed)),
            restart_required=True,
        )

    def _build_logger(self) -> logging.Logger:
        logger = logging.getLogger("anomaly.updater")
        if logger.handlers:
            return logger
        logger.setLevel(logging.INFO)
        try:
            self._config.log_file.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(str(self._config.log_file), encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            logger.addHandler(handler)
        except OSError:
            logger.addHandler(logging.NullHandler())
        return logger
