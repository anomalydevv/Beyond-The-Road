"""Statik XZ collider listesi: daire-kutu itmesi (raylib'siz).

Karakter gibi dairesel bir govdenin XZ duzleminde statik AABB duvarlardan
itilmesini saglar. Kutular 3B min/max olarak saklanir; `resolve_circle`
yalnizca X/Z eksenlerini kullanir, cunku zemin yuksekligini cagiran taraf
(`ground_y`) yonetir.

Kullanim:
    colliders = StaticColliders()
    colliders.add_box((-1.0, 0.0, -5.0), (1.0, 3.0, 5.0))
    x, z = colliders.resolve_circle(x, z, radius=0.30)

Saf Python'dur; pyray/raylib import etmez.
"""

from __future__ import annotations

import math
from typing import List, Tuple

from AnomalyEngine.logging_manager import LogManager

_LOG = LogManager.get()

Vec3 = Tuple[float, float, float]
Box = Tuple[Vec3, Vec3]

#: Daire itmesi birden fazla kutuda oturana kadar kac kez tekrarlanir.
_RESOLVE_ITERATIONS = 3


def _vec3(value) -> Vec3:
    """Dizi/vektor benzeri degeri float ucluye cevirir."""
    return (float(value[0]), float(value[1]), float(value[2]))


def _normalized_box(minimum, maximum) -> Box:
    low = _vec3(minimum)
    high = _vec3(maximum)
    return (
        (min(low[0], high[0]), min(low[1], high[1]), min(low[2], high[2])),
        (max(low[0], high[0]), max(low[1], high[1]), max(low[2], high[2])),
    )


class _ExcludingColliders:
    """Ana listeye canli bagli, bazi kutulari atlayan resolve_circle gorunumu."""

    def __init__(self, parent: "StaticColliders", skip) -> None:
        self._parent = parent
        self._skip = frozenset(int(index) for index in skip)

    def resolve_circle(
        self,
        x: float,
        z: float,
        radius: float = 0.30,
        y: float = None,
        height: float = 1.72,
    ) -> Tuple[float, float]:
        return self._parent._resolve_circle(
            x, z, radius, y, height, self._skip
        )


class StaticColliders:
    """Eksen hizali statik kutulardan olusan XZ carpisma listesi."""

    def __init__(self) -> None:
        self._boxes: List[Box] = []

    # -- erisim --------------------------------------------------------

    @property
    def boxes(self) -> Tuple[Box, ...]:
        """Kayitli kutularin ((min_x, min_y, min_z), (max...)) kopyasi."""
        return tuple(self._boxes)

    @property
    def count(self) -> int:
        """Kayitli kutu sayisi."""
        return len(self._boxes)

    # -- kutu ekleme ---------------------------------------------------

    def add_box(self, minimum, maximum) -> int:
        """Eksen hizali kutuyu ekler; min/max sirasi karissa duzeltir.

        Eklenen kutunun indeksini dondurur (`update_box`/`without` icin).
        """
        self._boxes.append(_normalized_box(minimum, maximum))
        return len(self._boxes) - 1

    def update_box(self, index: int, minimum, maximum) -> None:
        """Var olan kutunun sinirlarini yerinde gunceller (hareketli govde)."""
        self._boxes[int(index)] = _normalized_box(minimum, maximum)

    def without(self, skip_indices):
        """Verilen indeksleri atlayan canli cozumleyici gorunumu dondurur."""
        return _ExcludingColliders(self, skip_indices)

    def add_yawed_box(self, origin, size, yaw_deg: float) -> None:
        """Merkezi `origin`, boyutu `size` olan yaw'li kutunun AABB'sini ekler.

        Kutu Y ekseni etrafinda `yaw_deg` kadar doner; donmus kutunun eksen
        hizali kapsayicisi (AABB) hesaplanir. Bu bilincli bir yaklasimdir:
        carpisma daire-AABB uzerinden yapilir.
        """
        center = _vec3(origin)
        half_x = abs(float(size[0])) * 0.5
        half_y = abs(float(size[1])) * 0.5
        half_z = abs(float(size[2])) * 0.5
        angle = math.radians(float(yaw_deg))
        cos_a = abs(math.cos(angle))
        sin_a = abs(math.sin(angle))
        extent_x = cos_a * half_x + sin_a * half_z
        extent_z = sin_a * half_x + cos_a * half_z
        self.add_box(
            (center[0] - extent_x, center[1] - half_y, center[2] - extent_z),
            (center[0] + extent_x, center[1] + half_y, center[2] + extent_z),
        )

    def clear(self) -> None:
        """Tum kutulari siler."""
        removed = len(self._boxes)
        self._boxes.clear()
        _LOG.debug("StaticColliders temizlendi (%d kutu)", removed)

    # -- cozumleme -----------------------------------------------------

    def resolve_circle(
        self,
        x: float,
        z: float,
        radius: float = 0.30,
        y: float = None,
        height: float = 1.72,
    ) -> Tuple[float, float]:
        """XZ duzleminde daireyi kutularin disina iter ve yeni merkezi doner.

        `y` verilirse yalnizca karakterin dikey araligiyla ([y, y+height])
        kesisen kutular dikkate alinir; boylece kapi ustu lentolar, pencere
        ustleri ve tavan kirisleri gecisi kapatmaz. `y=None` eski davranis
        (tum kutular) demektir.

        Daire merkezi kutunun disindaysa en yakin noktaya gore (kose
        durumunda daire-merkez yonunde), icindeyse en kucuk ortusme ekseni
        boyunca itilir. Birden fazla kutu icin birkac tur tekrarlanir.
        """
        return self._resolve_circle(x, z, radius, y, height, frozenset())

    def _resolve_circle(
        self,
        x: float,
        z: float,
        radius: float,
        y,
        height: float,
        skip,
    ) -> Tuple[float, float]:
        center_x = float(x)
        center_z = float(z)
        circle_radius = max(0.0, float(radius))
        if circle_radius <= 0.0 or not self._boxes:
            return (center_x, center_z)
        if y is None:
            vertical_low = None
            vertical_high = None
        else:
            vertical_low = float(y) + 0.10
            vertical_high = float(y) + max(0.5, float(height))

        for _ in range(_RESOLVE_ITERATIONS):
            moved = False
            for box_index, (low, high) in enumerate(self._boxes):
                if box_index in skip:
                    continue
                if vertical_low is not None and (
                    high[1] <= vertical_low or low[1] >= vertical_high
                ):
                    continue
                closest_x = min(max(center_x, low[0]), high[0])
                closest_z = min(max(center_z, low[2]), high[2])
                delta_x = center_x - closest_x
                delta_z = center_z - closest_z
                distance_sq = delta_x * delta_x + delta_z * delta_z

                if distance_sq > 1e-12:
                    if distance_sq >= circle_radius * circle_radius:
                        continue
                    distance = math.sqrt(distance_sq)
                    push = (circle_radius - distance) / distance
                    center_x += delta_x * push
                    center_z += delta_z * push
                    moved = True
                    continue

                # Merkez kutunun icinde (ya da tam kenarinda): en kucuk
                # ortusme eksenini sec ve daireyi o yone tamamen cikar.
                push_left = center_x - low[0] + circle_radius
                push_right = high[0] - center_x + circle_radius
                push_back = center_z - low[2] + circle_radius
                push_front = high[2] - center_z + circle_radius
                smallest = min(push_left, push_right, push_back, push_front)
                if smallest == push_left:
                    center_x -= push_left
                elif smallest == push_right:
                    center_x += push_right
                elif smallest == push_back:
                    center_z -= push_back
                else:
                    center_z += push_front
                moved = True

            if not moved:
                break

        return (center_x, center_z)
