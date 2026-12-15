"""Konveks CSG brush'lari: kutu, silindir, kure, koni, kama, prizma.

Her brush vertex listesi, yuz indeksleri ve disa bakan plane'lerden olusur.
Boyutlar metre, rotasyon derecesi (X, Y, Z sirasi) ve merkez dunya uzayindadir.
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from ..logging_manager import LogManager
from .clip import (
    Plane,
    Vec3,
    cross,
    dot,
    length_sq,
    neg,
    normalize,
    polygon_centroid,
    polygon_normal,
    rotate_vector,
    sub,
)

_LOG = LogManager.get()


class Brush:
    """Konveks polyhedron verisi: vertices + faces + disa bakan plane'ler."""

    def __init__(
        self,
        vertices: Sequence[Sequence[float]],
        faces: Sequence[Sequence[int]],
        group: str = "default",
    ) -> None:
        if len(vertices) < 4 or len(faces) < 4:
            raise ValueError("Brush icin en az 4 vertex ve 4 yuz gerekli")
        self.vertices: List[Vec3] = [
            (float(vertex[0]), float(vertex[1]), float(vertex[2])) for vertex in vertices
        ]
        self.faces: List[Tuple[int, ...]] = [
            tuple(int(index) for index in face) for face in faces
        ]
        self.group = str(group)
        self.normals: List[Vec3] = []
        self.planes: List[Plane] = []
        self._orient_faces()
        self._bounds = self._compute_bounds()

    # -- kurulum -------------------------------------------------------

    def _center(self) -> Vec3:
        count = len(self.vertices)
        x = sum(vertex[0] for vertex in self.vertices) / count
        y = sum(vertex[1] for vertex in self.vertices) / count
        z = sum(vertex[2] for vertex in self.vertices) / count
        return (x, y, z)

    def _orient_faces(self) -> None:
        """Yuz normallerini disa bakan yone cevirir ve plane listesini kurar."""
        center = self._center()
        outward_faces: List[Tuple[int, ...]] = []
        self.normals = []
        self.planes = []
        for face in self.faces:
            points = [self.vertices[index] for index in face]
            normal = polygon_normal(points)
            if length_sq(normal) < 1e-18:
                continue
            face_center = polygon_centroid(points)
            if dot(normal, sub(face_center, center)) < 0.0:
                face = tuple(reversed(face))
                points.reverse()
                normal = neg(normal)
            normal = normalize(normal)
            outward_faces.append(face)
            self.normals.append(normal)
            self.planes.append(Plane(normal, dot(normal, points[0])))
        if len(outward_faces) < 4:
            raise ValueError("Brush yuzleri gecersiz (dejenere)")
        self.faces = outward_faces

    def _compute_bounds(self) -> Tuple[Vec3, Vec3]:
        minimum = list(self.vertices[0])
        maximum = list(self.vertices[0])
        for vertex in self.vertices[1:]:
            for axis in range(3):
                if vertex[axis] < minimum[axis]:
                    minimum[axis] = vertex[axis]
                if vertex[axis] > maximum[axis]:
                    maximum[axis] = vertex[axis]
        return (
            (minimum[0], minimum[1], minimum[2]),
            (maximum[0], maximum[1], maximum[2]),
        )

    # -- disa acilan veri ---------------------------------------------

    def polygons(self) -> List[Tuple[List[Vec3], Vec3]]:
        """Yuz poligonlarini (nokta listesi, normal) ciftleri olarak dondurur."""
        result: List[Tuple[List[Vec3], Vec3]] = []
        for face, normal in zip(self.faces, self.normals):
            result.append(([self.vertices[index] for index in face], normal))
        return result

    def bounds(self) -> Tuple[Vec3, Vec3]:
        return self._bounds

    def __repr__(self) -> str:
        return "Brush(vertices={0}, faces={1}, group={2})".format(
            len(self.vertices), len(self.faces), self.group
        )


# -- yardimcilar -------------------------------------------------------


def _axis_frame(axis: str) -> Tuple[Vec3, Vec3, Vec3]:
    """Verilen eksen icin dik (u, v, w) cercevesi dondurur."""
    key = str(axis).lower()
    if key not in ("x", "y", "z"):
        raise ValueError("Gecersiz eksen: {0!r} (x, y veya z olmali)".format(axis))
    if key == "x":
        normal = (1.0, 0.0, 0.0)
    elif key == "z":
        normal = (0.0, 0.0, 1.0)
    else:
        normal = (0.0, 1.0, 0.0)
    reference = (1.0, 0.0, 0.0) if key == "y" else (0.0, 1.0, 0.0)
    u = normalize(cross(reference, normal))
    v = normalize(cross(normal, u))
    return u, v, normal


def _place(
    vertices: Sequence[Vec3],
    center: Sequence[float],
    rotation_deg: Sequence[float],
) -> List[Vec3]:
    cx, cy, cz = float(center[0]), float(center[1]), float(center[2])
    placed: List[Vec3] = []
    for vertex in vertices:
        rotated = rotate_vector(vertex, rotation_deg)
        placed.append((rotated[0] + cx, rotated[1] + cy, rotated[2] + cz))
    return placed


# -- kurucular ---------------------------------------------------------


def box(
    center: Sequence[float],
    size: Sequence[float],
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    group: str = "default",
) -> Brush:
    """Merkezli dikdortgenler prizmasi."""
    half_x = float(size[0]) * 0.5
    half_y = float(size[1]) * 0.5
    half_z = float(size[2]) * 0.5
    vertices = [
        (-half_x, -half_y, -half_z),
        (half_x, -half_y, -half_z),
        (half_x, -half_y, half_z),
        (-half_x, -half_y, half_z),
        (-half_x, half_y, -half_z),
        (half_x, half_y, -half_z),
        (half_x, half_y, half_z),
        (-half_x, half_y, half_z),
    ]
    faces = [
        (0, 3, 2, 1),  # alt
        (4, 5, 6, 7),  # ust
        (0, 1, 5, 4),  # on (-z)
        (1, 2, 6, 5),  # sag (+x)
        (2, 3, 7, 6),  # arka (+z)
        (3, 0, 4, 7),  # sol (-x)
    ]
    _LOG.debug("csg.box(center=%s, size=%s, rot=%s)", center, size, rotation_deg)
    return Brush(_place(vertices, center, rotation_deg), faces, group)


def cylinder(
    center: Sequence[float],
    radius: float,
    height: float,
    segments: int = 16,
    axis: str = "y",
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    group: str = "default",
) -> Brush:
    """Eksen boyunca uzanan duzgun n-gen silindir."""
    segments = max(3, int(segments))
    radius = float(radius)
    height = float(height)
    u, v, w = _axis_frame(axis)
    half = height * 0.5
    vertices: List[Vec3] = []
    for side in (-half, half):
        for index in range(segments):
            angle = 2.0 * math.pi * index / segments
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            vertices.append(
                (
                    (u[0] * cos_a + v[0] * sin_a) * radius + w[0] * side,
                    (u[1] * cos_a + v[1] * sin_a) * radius + w[1] * side,
                    (u[2] * cos_a + v[2] * sin_a) * radius + w[2] * side,
                )
            )
    faces: List[Tuple[int, ...]] = [
        tuple(range(segments)),
        tuple(range(segments, segments * 2)),
    ]
    for index in range(segments):
        following = (index + 1) % segments
        faces.append((index, following, segments + following, segments + index))
    _LOG.debug(
        "csg.cylinder(center=%s, r=%s, h=%s, segments=%s, axis=%s)",
        center,
        radius,
        height,
        segments,
        axis,
    )
    return Brush(_place(vertices, center, rotation_deg), faces, group)


def sphere(
    center: Sequence[float],
    radius: float,
    segments: int = 16,
    rings: int = 8,
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    group: str = "default",
) -> Brush:
    """Enlem-boylam duzgun kure (poles dahil konveks)."""
    segments = max(3, int(segments))
    rings = max(2, int(rings))
    radius = float(radius)
    vertices: List[Vec3] = [(0.0, radius, 0.0)]
    row_starts: List[int] = []
    for row in range(1, rings):
        latitude = math.pi * 0.5 - math.pi * row / rings
        ring_radius = radius * math.cos(latitude)
        y = radius * math.sin(latitude)
        row_starts.append(len(vertices))
        for index in range(segments):
            angle = 2.0 * math.pi * index / segments
            vertices.append((ring_radius * math.cos(angle), y, ring_radius * math.sin(angle)))
    bottom = len(vertices)
    vertices.append((0.0, -radius, 0.0))
    faces: List[Tuple[int, ...]] = []
    first_row = row_starts[0]
    for index in range(segments):
        following = (index + 1) % segments
        faces.append((0, first_row + index, first_row + following))
    for row in range(len(row_starts) - 1):
        lower = row_starts[row]
        upper = row_starts[row + 1]
        for index in range(segments):
            following = (index + 1) % segments
            faces.append((lower + index, upper + index, upper + following, lower + following))
    last_row = row_starts[-1]
    for index in range(segments):
        following = (index + 1) % segments
        faces.append((bottom, last_row + following, last_row + index))
    _LOG.debug(
        "csg.sphere(center=%s, r=%s, segments=%s, rings=%s)",
        center,
        radius,
        segments,
        rings,
    )
    return Brush(_place(vertices, center, rotation_deg), faces, group)


def cone(
    center: Sequence[float],
    radius: float,
    height: float,
    segments: int = 16,
    axis: str = "y",
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    group: str = "default",
) -> Brush:
    """Taban capi + tepe noktasi olan dik koni."""
    segments = max(3, int(segments))
    radius = float(radius)
    height = float(height)
    u, v, w = _axis_frame(axis)
    half = height * 0.5
    vertices: List[Vec3] = []
    for index in range(segments):
        angle = 2.0 * math.pi * index / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        vertices.append(
            (
                (u[0] * cos_a + v[0] * sin_a) * radius - w[0] * half,
                (u[1] * cos_a + v[1] * sin_a) * radius - w[1] * half,
                (u[2] * cos_a + v[2] * sin_a) * radius - w[2] * half,
            )
        )
    apex = len(vertices)
    vertices.append((w[0] * half, w[1] * half, w[2] * half))
    faces: List[Tuple[int, ...]] = [tuple(range(segments))]
    for index in range(segments):
        following = (index + 1) % segments
        faces.append((index, following, apex))
    _LOG.debug(
        "csg.cone(center=%s, r=%s, h=%s, segments=%s, axis=%s)",
        center,
        radius,
        height,
        segments,
        axis,
    )
    return Brush(_place(vertices, center, rotation_deg), faces, group)


def wedge(
    center: Sequence[float],
    size: Sequence[float],
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    group: str = "default",
) -> Brush:
    """Egik ust yuzlu kama (ucgen kesit z boyunca uzar)."""
    half_x = float(size[0]) * 0.5
    half_y = float(size[1]) * 0.5
    half_z = float(size[2]) * 0.5
    vertices = [
        (-half_x, -half_y, -half_z),
        (half_x, -half_y, -half_z),
        (-half_x, half_y, -half_z),
        (-half_x, -half_y, half_z),
        (half_x, -half_y, half_z),
        (-half_x, half_y, half_z),
    ]
    faces = [
        (0, 1, 2),  # on ucgen
        (3, 4, 5),  # arka ucgen
        (0, 1, 4, 3),  # taban
        (0, 3, 5, 2),  # sol dikey
        (1, 2, 5, 4),  # egik ust
    ]
    _LOG.debug("csg.wedge(center=%s, size=%s, rot=%s)", center, size, rotation_deg)
    return Brush(_place(vertices, center, rotation_deg), faces, group)


def prism(
    center: Sequence[float],
    size: Sequence[float],
    sides: int,
    height: float,
    rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
    group: str = "default",
) -> Brush:
    """Duzgun n-gen prizma; size (genislik, derinlik) taban olcusudur."""
    sides = max(3, int(sides))
    radius_x = float(size[0]) * 0.5
    radius_z = float(size[1]) * 0.5 if len(size) > 1 else radius_x
    half = float(height) * 0.5
    vertices: List[Vec3] = []
    for side in (-half, half):
        for index in range(sides):
            angle = 2.0 * math.pi * index / sides
            vertices.append(
                (radius_x * math.cos(angle), side, radius_z * math.sin(angle))
            )
    faces: List[Tuple[int, ...]] = [
        tuple(range(sides)),
        tuple(range(sides, sides * 2)),
    ]
    for index in range(sides):
        following = (index + 1) % sides
        faces.append((index, following, sides + following, sides + index))
    _LOG.debug(
        "csg.prism(center=%s, size=%s, sides=%s, h=%s)",
        center,
        size,
        sides,
        height,
    )
    return Brush(_place(vertices, center, rotation_deg), faces, group)
