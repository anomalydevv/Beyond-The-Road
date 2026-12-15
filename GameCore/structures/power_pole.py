"""CSG ahsap elektrik diregi prefabi (tek mesh, yamukluk draw'da).

Sozlesme:
    field = PowerPoleField(surface)
    field.load()
    field.draw([(x, y, z, yaw_deg, tilt_x_deg, tilt_z_deg), ...], camera)
    field.unload()

Direk ~9 m, hafif konik. Iki capraz kiris ve izolatorler; direklerin
%40'inda trafo kutusu (CSG kesimle kapak cizgisi) bulunur. Trafo secimi
konumdan deterministik turetilir; her direk tek bir cache mesh'inden cizilir.
Izolator tepeleri dunya tel baglanti noktasiyla ayni: yerel (+/-0.55, 6.2, 0).
"""

from __future__ import annotations

from typing import List

from AnomalyEngine.csg import CsgBuilder, MeshData
from AnomalyEngine.logging_manager import LogManager
from AnomalyEngine.physics.math3d import quat_from_euler
from AnomalyEngine.wrappers.csg_model import CsgModel

from ._shapes import tapered_cylinder

_LOG = LogManager.get()

PALETTE = {
    "pole": (112, 84, 58),
    "crossarm": (94, 70, 48),
    "metal": (86, 86, 82),
    "insulator": (198, 190, 170),
}

POLE_HEIGHT = 9.0
WIRE_HEIGHT = 6.2
WIRE_SPACING = 0.55


def _build_pole_mesh(transformer: bool) -> MeshData:
    """Direk mesh'i; transformer=True ise trafo kutusu ve kapak cizgisi eklenir."""
    builder = CsgBuilder()
    builder.add_brush(
        tapered_cylinder(
            (0.0, POLE_HEIGHT * 0.5, 0.0),
            0.19,
            0.11,
            POLE_HEIGHT,
            8,
            "pole",
        )
    )

    # Alt capraz kiris: izolator tepeleri tam WIRE_HEIGHT'a oturur.
    builder.add_box((0.0, 5.96, 0.0), (1.70, 0.14, 0.14), group="crossarm")
    builder.add_cylinder(
        (-WIRE_SPACING, WIRE_HEIGHT - 0.08, 0.0), 0.075, 0.16, group="insulator", segments=6
    )
    builder.add_cylinder(
        (WIRE_SPACING, WIRE_HEIGHT - 0.08, 0.0), 0.075, 0.16, group="insulator", segments=6
    )

    # Ust capraz kiris (dekoratif ikinci tel seviyesi).
    builder.add_box((0.0, 7.18, 0.0), (1.40, 0.12, 0.12), group="crossarm")
    builder.add_cylinder((-0.45, 7.32, 0.0), 0.06, 0.14, group="insulator", segments=6)
    builder.add_cylinder((0.45, 7.32, 0.0), 0.06, 0.14, group="insulator", segments=6)

    # Alt kirisin altindaki iki capraz destek (direkten kiris ucuna).
    builder.add_box(
        (-0.39, 5.75, 0.0), (0.92, 0.07, 0.07), group="crossarm", rotation_deg=(0.0, 0.0, 147.0)
    )
    builder.add_box(
        (0.39, 5.75, 0.0), (0.92, 0.07, 0.07), group="crossarm", rotation_deg=(0.0, 0.0, -147.0)
    )

    if transformer:
        builder.add_box((0.44, 6.55, 0.0), (0.52, 0.80, 0.44), group="metal")
        builder.add_box((0.22, 6.55, 0.0), (0.16, 0.50, 0.50), group="metal")
        # On yuzde ince yatay kapak cizgisi; direk ve kirislere degmez.
        builder.cut_box((0.44, 6.55, 0.17), (0.54, 0.05, 0.14))
    return builder.build()


def _transformer_variant(x: float, z: float) -> int:
    """Konumdan deterministik trafo secimi (direklerin yaklasik %40'i)."""
    mixed = int(abs(float(x)) * 73856093.0 + abs(float(z)) * 19349663.0)
    return 1 if mixed % 5 < 2 else 0


class PowerPoleField:
    """Elektrik direklerini iki cache mesh'inden ornek olarak cizer."""

    def __init__(self, surface) -> None:
        self._surface = surface
        self._models: List[CsgModel] = []

    def load(self) -> None:
        """Duz ve trafo kutusu varyantlarini bir kez uretir."""
        if self._models:
            return
        self._models = [
            CsgModel(self._surface).build(_build_pole_mesh(False), PALETTE),
            CsgModel(self._surface).build(_build_pole_mesh(True), PALETTE),
        ]
        _LOG.info(
            "PowerPoleField yuklendi: 2 varyant, %d ucgen",
            sum(model.triangle_count for model in self._models),
        )

    def unload(self) -> None:
        """Cache'lenen direk modellerini bosaltir."""
        for model in self._models:
            model.unload()
        self._models = []
        _LOG.info("PowerPoleField kaldirildi")

    def draw(self, poles, camera) -> None:
        """[(x, y, z, yaw_deg, tilt_x_deg, tilt_z_deg)] listesini cizer."""
        if not self._models or camera is None:
            return
        for pole in poles:
            x, y, z, yaw, tilt_x, tilt_z = pole
            variant = _transformer_variant(x, z)
            orientation = quat_from_euler(float(yaw), float(tilt_x), float(tilt_z))
            self._models[variant].draw(
                (float(x), float(y), float(z)),
                1.0,
                camera,
                orientation=orientation,
            )
        _LOG.debug("PowerPoleField.draw %d direk", len(poles))
