"""CSG avlu prop'lari: cit, su deposu, benzin varilleri, lastik ve tabela.

Sozlesme:
    props = YardProps(surface)
    props.load()
    props.draw((x, y, z), yaw_deg, camera)
    props.unload()

Yerel koken tabandadir (y=0). Citin birkac parcasi egik/kirik; su deposu
ayaklar uzerinde; variller metal cemberli; eski tabela hafif yamuk.
"""

from __future__ import annotations

from typing import Optional

from AnomalyEngine.csg import CsgBuilder, MeshData
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics.math3d import quat_from_euler
from AnomalyEngine.wrappers.csg_model import CsgModel

_LOG = LogManager.get()

PALETTE = {
    "wood": (112, 88, 60),
    "tank": (132, 116, 96),
    "metal": (90, 90, 86),
    "barrel": (136, 72, 50),
    "barrel2": (74, 96, 108),
    "rubber": (44, 44, 46),
    "sign": (190, 178, 152),
}

FENCE_Z = 4.6
TANK_CENTER = (-3.0, -2.0)
TANK_RADIUS = 0.90
TANK_BOTTOM = 1.20
TANK_HEIGHT = 1.70
BARREL_RADIUS = 0.30
BARREL_HEIGHT = 0.90


def _add_fence_segment(
    builder: CsgBuilder,
    center_x: float,
    lean_deg: float = 0.0,
    top_rail: bool = True,
    bottom_rail: bool = True,
) -> None:
    """Iki direk + istege bagli iki yatay kiris; lean_deg tum parcayi egir."""
    for offset in (-0.9, 0.9):
        builder.add_box(
            (center_x + offset, 0.55, FENCE_Z),
            (0.10, 1.10, 0.10),
            group="wood",
            rotation_deg=(0.0, 0.0, lean_deg),
        )
    if bottom_rail:
        builder.add_box(
            (center_x, 0.42, FENCE_Z),
            (1.90, 0.12, 0.06),
            group="wood",
            rotation_deg=(0.0, 0.0, lean_deg),
        )
    if top_rail:
        builder.add_box(
            (center_x, 0.82, FENCE_Z),
            (1.90, 0.12, 0.06),
            group="wood",
            rotation_deg=(0.0, 0.0, lean_deg),
        )


def _add_barrel(builder: CsgBuilder, x: float, z: float, group: str) -> None:
    """Dik varil + iki metal cember."""
    builder.add_cylinder(
        (x, BARREL_HEIGHT * 0.5, z), BARREL_RADIUS, BARREL_HEIGHT, group=group, segments=10
    )
    for rim_y in (0.25, 0.65):
        builder.add_cylinder(
            (x, rim_y, z), BARREL_RADIUS + 0.02, 0.06, group="metal", segments=10
        )


def _build_yard_mesh() -> MeshData:
    """Avlunun tum CSG prop'larini tek mesh'te uretir."""
    builder = CsgBuilder()

    # Cit: 4 parca; biri egik, birinde alt kiris yok, biri yere devrik.
    _add_fence_segment(builder, -3.0)
    _add_fence_segment(builder, -1.0, lean_deg=7.0)
    _add_fence_segment(builder, 1.0, lean_deg=-4.0, bottom_rail=False)
    _add_fence_segment(builder, 3.0, top_rail=True, bottom_rail=False)
    builder.add_box(
        (3.2, 0.06, 5.15),
        (1.80, 0.06, 0.25),
        group="wood",
        rotation_deg=(0.0, 25.0, 0.0),
    )

    # Su deposu: 4 ayak, silindir govde, konik kapak, cember ve musluk.
    tank_x, tank_z = TANK_CENTER
    for dx in (-0.55, 0.55):
        for dz in (-0.55, 0.55):
            builder.add_box((tank_x + dx, 0.60, tank_z + dz), (0.12, 1.20, 0.12), group="metal")
    tank_center_y = TANK_BOTTOM + TANK_HEIGHT * 0.5
    builder.add_cylinder(
        (tank_x, tank_center_y, tank_z),
        TANK_RADIUS,
        TANK_HEIGHT,
        group="tank",
        segments=14,
    )
    builder.add_cone(
        (tank_x, TANK_BOTTOM + TANK_HEIGHT + 0.175, tank_z),
        TANK_RADIUS + 0.05,
        0.35,
        group="tank",
        segments=14,
    )
    builder.add_cylinder(
        (tank_x, TANK_BOTTOM + TANK_HEIGHT, tank_z),
        TANK_RADIUS + 0.02,
        0.08,
        group="metal",
        segments=14,
    )
    builder.add_cylinder(
        (tank_x + TANK_RADIUS - 0.02, 1.45, tank_z),
        0.05,
        0.25,
        group="metal",
        segments=6,
        axis="x",
    )

    # Uc benzin varili (biri mavi).
    _add_barrel(builder, 2.7, -2.6, "barrel")
    _add_barrel(builder, 3.4, -1.9, "barrel2")
    _add_barrel(builder, 2.8, -1.2, "barrel")

    # Yere yatik 4 lastik; sirayla farkli yaricap, tek silindir kesimi.
    for index, center_y in enumerate((0.12, 0.36, 0.60, 0.84)):
        radius = 0.50 if index % 2 == 0 else 0.44
        builder.add_cylinder((-2.6, center_y, 2.4), radius, 0.24, group="rubber", segments=12)
    builder.cut_cylinder((-2.6, 0.50, 2.4), 0.30, 1.02, segments=10)

    # Eski tabela: egik direk + iki pano.
    builder.add_box((3.6, 1.10, 0.8), (0.09, 2.20, 0.09), group="wood", rotation_deg=(0.0, 0.0, 5.0))
    builder.add_box(
        (3.6, 2.00, 0.8),
        (1.30, 0.55, 0.07),
        group="sign",
        rotation_deg=(0.0, -18.0, 5.0),
    )
    builder.add_box(
        (3.6, 1.50, 0.8),
        (0.95, 0.32, 0.06),
        group="sign",
        rotation_deg=(0.0, -18.0, 5.0),
    )

    return builder.build()


class YardProps:
    """Avlu prop'larini tek CSG mesh'inden cache'leyip cizen prefab."""

    def __init__(self, surface) -> None:
        self._surface = surface
        self._model: Optional[CsgModel] = None

    def load(self) -> None:
        """Avlu mesh'ini bir kez uretir ve GPU modelini cache'ler."""
        if self._model is not None:
            return
        self._model = CsgModel(self._surface).build(_build_yard_mesh(), PALETTE)
        _LOG.info("YardProps yuklendi: %d ucgen", self._model.triangle_count)

    def unload(self) -> None:
        """Avlu modelini GPU'dan temizler."""
        if self._model is not None:
            self._model.unload()
            self._model = None
        _LOG.info("YardProps kaldirildi")

    def draw(self, origin, yaw_deg: float, camera) -> None:
        """Avluyu taban kokeni etrafinda yaw kadar dondurerek cizer."""
        if self._model is None or camera is None:
            return
        orientation = quat_from_euler(float(yaw_deg), 0.0, 0.0)
        self._model.draw(
            (float(origin[0]), float(origin[1]), float(origin[2])),
            1.0,
            camera,
            orientation=orientation,
        )
