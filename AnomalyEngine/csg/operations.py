"""Konveks brush'lardan sirali duzlem kirpma ile union/subtract/intersect.

BSP agaci yok: her poligon diger brush'in duzlemleriyle sirayla kirpilir.
Karmasiklik brush sayisi x poligon sayisi x duzlem sayisi ile sinirlidir;
ev olceginde (20-40 brush) birkac saniyede biter. Cikti MeshData'dir.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from ..logging_manager import LogManager
from .brush import Brush
from .clip import (
    BACK,
    COPLANAR,
    EPS,
    FRONT,
    Plane,
    Vec3,
    classify_polygon,
    clean_polygon,
    clip_polygon,
    dot,
    flip_polygon,
    neg,
    polygon_centroid,
    split_polygon,
)
from .mesh import MeshData

_LOG = LogManager.get()


@dataclass
class _Poly:
    verts: List[Vec3]
    normal: Vec3
    tag: str


def union(a: Brush, b: Brush) -> MeshData:
    """Iki konveks brush'in birlesimi; ic yuzeyler atilir."""
    return build(
        [(a, getattr(a, "group", "default")), (b, getattr(b, "group", "default"))],
        [],
    )


def subtract(a: Brush, b: Brush) -> MeshData:
    """a'dan b'yi cikarir; kesim yuzeyleri ters normalle eklenir."""
    return build([(a, getattr(a, "group", "default"))], [b])


def intersect(a: Brush, b: Brush) -> MeshData:
    """Iki konveks brush'in kesisimi."""
    result: List[_Poly] = []
    tag_a = getattr(a, "group", "default")
    tag_b = getattr(b, "group", "default")
    for verts, normal in a.polygons():
        pieces = _clip_inside([_Poly(list(verts), normal, tag_a)], b)
        result.extend(pieces)
    for verts, normal in b.polygons():
        pieces = _clip_inside([_Poly(list(verts), normal, tag_b)], a)
        # Es yuzeylerin a tarafindan bir kopyasi zaten tutuldu; b kopyasini at.
        result.extend(_drop_boundary(pieces, a.planes))
    if not result:
        _LOG.debug("csg.intersect bos sonuc")
    return _mesh_from_polys(result)


def build(
    positive: Sequence[Tuple[Brush, str]],
    cutters: Sequence[Brush],
) -> MeshData:
    """Pozitif brush'lari birlestirir, kesicileri cikarir; grup etiketlerini korur."""
    started = time.perf_counter()
    items = [(brush, str(tag or "default")) for brush, tag in positive]
    cuts = list(cutters)
    polys = _union_polys(items)
    if cuts:
        polys = _cut_polys(polys, items, cuts)
    mesh = _mesh_from_polys(polys)
    elapsed = time.perf_counter() - started
    _LOG.info(
        "csg.build: %d brush, %d kesici -> %d ucgen, %d grup (%.2f s)",
        len(items),
        len(cuts),
        mesh.triangle_count,
        len(mesh.groups),
        elapsed,
    )
    return mesh


# -- ana akis ----------------------------------------------------------


def _union_polys(items: Sequence[Tuple[Brush, str]]) -> List[_Poly]:
    result: List[_Poly] = []
    for index, (brush, tag) in enumerate(items):
        for verts, normal in brush.polygons():
            fragments = [_Poly(list(verts), normal, tag)]
            for other_index, (other, _other_tag) in enumerate(items):
                if other_index == index:
                    continue
                overlapping, kept = _partition_overlap(fragments, other.bounds())
                fragments = kept
                if overlapping:
                    fragments.extend(
                        _clip_outside(overlapping, other, index, other_index)
                    )
                if not fragments:
                    break
            result.extend(fragments)
    return result


def _cut_polys(
    polys: Sequence[_Poly],
    items: Sequence[Tuple[Brush, str]],
    cutters: Sequence[Brush],
) -> List[_Poly]:
    result: List[_Poly] = []
    for poly in polys:
        fragments = [poly]
        for cutter_index, cutter in enumerate(cutters):
            overlapping, kept = _partition_overlap(fragments, cutter.bounds())
            fragments = kept
            if overlapping:
                fragments.extend(
                    _clip_outside(
                        overlapping, cutter, None, cutter_index, cutter=True
                    )
                )
            if not fragments:
                break
        result.extend(fragments)
    for cutter_index, cutter in enumerate(cutters):
        for verts, normal in cutter.polygons():
            inverted = _Poly(flip_polygon(verts), neg(normal), "")
            for item_index, (brush, tag) in enumerate(items):
                if not _boxes_overlap(_poly_bounds(inverted), brush.bounds()):
                    continue
                pieces = _clip_inside([inverted], brush)
                if not pieces:
                    continue
                pieces = _drop_boundary(pieces, brush.planes)
                for earlier in range(item_index):
                    if not pieces:
                        break
                    overlapping, kept = _partition_overlap(
                        pieces, items[earlier][0].bounds()
                    )
                    pieces = kept
                    if overlapping:
                        pieces.extend(
                            _clip_outside(
                                overlapping, items[earlier][0], None, earlier
                            )
                        )
                for other_index, other_cutter in enumerate(cutters):
                    if other_index == cutter_index or not pieces:
                        continue
                    overlapping, kept = _partition_overlap(
                        pieces, other_cutter.bounds()
                    )
                    pieces = kept
                    if overlapping:
                        pieces.extend(
                            _clip_outside(
                                overlapping, other_cutter, None, other_index
                            )
                        )
                for piece in pieces:
                    result.append(_Poly(piece.verts, piece.normal, tag))
    return result


# -- kirpma ------------------------------------------------------------


def _clip_outside(
    fragments: Sequence[_Poly],
    brush: Brush,
    my_index: Optional[int],
    other_index: Optional[int],
    cutter: bool = False,
) -> List[_Poly]:
    """Poligonlari konveks brush'in disina kirpar; ic kisimlar atilir.

    Coplanar yuzlerde sahiplik kurali: ayni yone bakan es duzlemlerde kucuk
    indeksli brush yuzeyi tutar (cift z-fighting yok). Karsit yonlu temas
    yuzeyleri iki taraftan da atilir. Kesici gecisinde (cutter=True) karsit
    yonlu coplanar yuz korunur: kesici disaridan dokunuyorsa kesim yoktur.
    """
    result: List[_Poly] = []
    for poly in fragments:
        queue: List[_Poly] = [poly]
        for plane in brush.planes:
            if not queue:
                break
            next_queue: List[_Poly] = []
            for item in queue:
                kind = classify_polygon(item.verts, plane)
                if kind == FRONT:
                    result.append(item)
                elif kind == BACK:
                    next_queue.append(item)
                elif kind == COPLANAR:
                    same_direction = dot(item.normal, plane.normal) > 0.0
                    if cutter:
                        if same_direction:
                            next_queue.append(item)
                        else:
                            result.append(item)
                        continue
                    owns = (
                        same_direction
                        and my_index is not None
                        and other_index is not None
                        and my_index < other_index
                    )
                    if owns:
                        result.append(item)
                    else:
                        next_queue.append(item)
                else:  # SPANNING
                    front, back = split_polygon(item.verts, plane)
                    front = clean_polygon(front)
                    back = clean_polygon(back)
                    if len(front) >= 3:
                        result.append(_Poly(front, item.normal, item.tag))
                    if len(back) >= 3:
                        next_queue.append(_Poly(back, item.normal, item.tag))
            queue = next_queue
        # Kalan parcalar butun duzlemlerin icinde: brush'in ic yuzeyi, atilir.
    return result


def _clip_inside(fragments: Sequence[_Poly], brush: Brush) -> List[_Poly]:
    result: List[_Poly] = []
    for poly in fragments:
        points = list(poly.verts)
        for plane in brush.planes:
            points = clip_polygon(points, plane, keep_front=False)
            if len(points) < 3:
                points = []
                break
        if points:
            result.append(_Poly(points, poly.normal, poly.tag))
    return result


def _drop_boundary(pieces: Sequence[_Poly], planes: Sequence[Plane]) -> List[_Poly]:
    """Brush yuzeyiyle cakisan dejenere (sifir kalinlik) parcalari atar."""
    result: List[_Poly] = []
    for piece in pieces:
        center = polygon_centroid(piece.verts)
        on_surface = False
        for plane in planes:
            if abs(plane.distance(center)) <= EPS * 10.0:
                on_surface = True
                break
        if not on_surface:
            result.append(piece)
    return result


# -- yardimcilar -------------------------------------------------------


def _poly_bounds(poly: _Poly) -> Tuple[Vec3, Vec3]:
    points = poly.verts
    minimum = [points[0][0], points[0][1], points[0][2]]
    maximum = list(minimum)
    for point in points[1:]:
        for axis in range(3):
            if point[axis] < minimum[axis]:
                minimum[axis] = point[axis]
            if point[axis] > maximum[axis]:
                maximum[axis] = point[axis]
    return (minimum[0], minimum[1], minimum[2]), (maximum[0], maximum[1], maximum[2])


def _boxes_overlap(
    a: Tuple[Vec3, Vec3],
    b: Tuple[Vec3, Vec3],
    eps: float = EPS,
) -> bool:
    for axis in range(3):
        if a[1][axis] < b[0][axis] - eps or a[0][axis] > b[1][axis] + eps:
            return False
    return True


def _partition_overlap(
    fragments: Sequence[_Poly],
    bounds: Tuple[Vec3, Vec3],
) -> Tuple[List[_Poly], List[_Poly]]:
    """(brush sinirina giren, girmeyen) parcalar; girmeyenler aynen korunur."""
    overlapping: List[_Poly] = []
    separate: List[_Poly] = []
    for fragment in fragments:
        if _boxes_overlap(_poly_bounds(fragment), bounds):
            overlapping.append(fragment)
        else:
            separate.append(fragment)
    return overlapping, separate


def _mesh_from_polys(polys: Sequence[_Poly]) -> MeshData:
    mesh = MeshData()
    order: List[str] = []
    by_tag: Dict[str, List[_Poly]] = {}
    for poly in polys:
        tag = poly.tag or "default"
        if tag not in by_tag:
            order.append(tag)
            by_tag[tag] = []
        by_tag[tag].append(poly)
    for tag in order:
        start = len(mesh.triangles)
        for poly in by_tag[tag]:
            count = len(poly.verts)
            if count < 3:
                continue
            base = len(mesh.verts)
            for vertex in poly.verts:
                mesh.verts.append(vertex)
                mesh.normals.append(poly.normal)
            for index in range(1, count - 1):
                mesh.triangles.append((base, base + index, base + index + 1))
        triangle_count = len(mesh.triangles) - start
        if triangle_count:
            mesh.groups[tag] = (start, triangle_count, tag)
    return mesh
