"""Bilesik mentese saglayicisi: birden fazla kaynagi tek arayuzde toplar.

`CompositeHingeProvider(providers)` araba (`CarParts`), ev kapilari
(`HouseDoors`) gibi kaynaklari sarar. `.hinges` birlesik sozluktur; isabet
cozumunde once ic saglayicinin `hinge_from_hit` metodu varsa o kullanilir,
yoksa saglayicinin kendi `.hinges` sozlugu uzerinden `contains_point`
taraması yapilir. Saf Python'dur; raylib kullanmaz.
"""

from __future__ import annotations

from typing import Dict, Iterable, Optional, Tuple

from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics import distance

from .hinge import HingedPart, ray_hit_ok, ray_hit_point

_LOG = LogManager.get()

_HIT_MARGIN = 0.06


class CompositeHingeProvider:
    """Mentese kaynaklarini birlestiren saglayici (Dragger ile uyumlu)."""

    def __init__(self, providers: Iterable) -> None:
        self._providers = [provider for provider in providers if provider is not None]
        self.hinges: Dict[str, HingedPart] = {}
        for provider in self._providers:
            hinges = getattr(provider, "hinges", None) or {}
            for part_id, hinge in hinges.items():
                self.hinges[str(part_id)] = hinge
        _LOG.debug(
            "CompositeHingeProvider: %d kaynak, %d mentese",
            len(self._providers),
            len(self.hinges),
        )

    @property
    def providers(self) -> Tuple:
        return tuple(self._providers)

    def hinge_from_hit(self, hit):
        """Isabeti sirayla kaynaklara sorar; ilk eslesen menteseyi dondurur."""
        if not ray_hit_ok(hit):
            return None
        for provider in self._providers:
            method = getattr(provider, "hinge_from_hit", None)
            if callable(method):
                hinge = method(hit)
                if hinge is not None:
                    return hinge
                continue
            hinge = self._scan(provider, hit)
            if hinge is not None:
                return hinge
        return None

    def hinge_id_from_hit(self, hit):
        hinge = self.hinge_from_hit(hit)
        return None if hinge is None else hinge.part_id

    def _scan(self, provider, hit) -> Optional[HingedPart]:
        """Metodu olmayan saglayici icin `.hinges` uzerinden nokta taramasi."""
        hinges = getattr(provider, "hinges", None) or {}
        point = ray_hit_point(hit)
        if point is None:
            return None
        best = None
        best_distance = float("inf")
        for hinge in hinges.values():
            if not hinge.contains_point(point, _HIT_MARGIN):
                continue
            current = distance(point, hinge.world_pivot())
            if current < best_distance:
                best_distance = current
                best = hinge
        return best
