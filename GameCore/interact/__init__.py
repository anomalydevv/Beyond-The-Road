"""Etkilesim paketi: menteseli parca, TLD tarzi surukleme ve yakit sistemi.

Uc bilesen de raylib kullanmaz; CarParts uzerinden sahneye baglanir.
"""

from .dragger import Dragger, project_drag
from .fuel import CAP_PART_ID, FuelSystem
from .hinge import HingedPart
from .provider import CompositeHingeProvider
from .push import push_hinges

__all__ = [
    "HingedPart",
    "Dragger",
    "project_drag",
    "FuelSystem",
    "CAP_PART_ID",
    "CompositeHingeProvider",
    "push_hinges",
]
