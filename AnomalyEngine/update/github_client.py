"""GitHub API erişimi: son commit SHA'sı ve zipball indirme."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from ..config import UpdateConfig
from .models import UpdateError

_API_ACCEPT = "application/vnd.github+json"


class GitHubClient:
    def __init__(self, config: UpdateConfig) -> None:
        self._config = config
        self._token = os.environ.get("GITHUB_TOKEN", "").strip()

    def _headers(self) -> dict:
        headers = {"User-Agent": "BeyondTheRoad-Updater", "Accept": _API_ACCEPT}
        if self._token:
            headers["Authorization"] = "Bearer " + self._token
        return headers

    def _open(self, url: str):
        request = urllib.request.Request(url, headers=self._headers())
        return urllib.request.urlopen(request, timeout=self._config.timeout)

    def get_remote_commit(self) -> str:
        config = self._config
        url = "{base}/repos/{owner}/{repo}/commits/{branch}".format(
            base=config.api_base,
            owner=config.owner,
            repo=config.repo,
            branch=config.branch,
        )
        try:
            with self._open(url) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise UpdateError("commit sorgusu başarısız: {0}".format(exc)) from exc
        sha = payload.get("sha") if isinstance(payload, dict) else None
        if not sha:
            raise UpdateError("yanıtta commit SHA bulunamadı")
        return sha

    def download_zipball(self, sha: str) -> Path:
        config = self._config
        url = "{base}/repos/{owner}/{repo}/zipball/{sha}".format(
            base=config.api_base, owner=config.owner, repo=config.repo, sha=sha
        )
        config.cache_dir.mkdir(parents=True, exist_ok=True)
        destination = config.cache_dir / "source-{0}.zip".format(sha[:12])
        total = 0
        try:
            with self._open(url) as response, open(destination, "wb") as handle:
                while True:
                    chunk = response.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > config.max_download_bytes:
                        raise UpdateError("indirme boyut sınırı aşıldı")
                    handle.write(chunk)
        except UpdateError:
            self._safe_unlink(destination)
            raise
        except (urllib.error.URLError, OSError) as exc:
            self._safe_unlink(destination)
            raise UpdateError("zipball indirilemedi: {0}".format(exc)) from exc
        if total == 0:
            self._safe_unlink(destination)
            raise UpdateError("indirilen arşiv boş")
        return destination

    @staticmethod
    def _safe_unlink(path: Path) -> None:
        try:
            path.unlink()
        except OSError:
            pass
