"""CSG cikti mesh verisi: vertex, normal, ucgen ve grup araliklari.

MeshData raylib'den bagimsizdir; CsgModel sarmalayicisi bunu raylib
Mesh/Model'e cevirir. Grup araligi: grup adi -> (ucgen baslangic, adet, renk anahtari).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

from .clip import Vec3, add, cross, dot, normalize, rotate_vector, sub

GroupRange = Tuple[int, int, str]


@dataclass
class MeshData:
    verts: List[Vec3] = field(default_factory=list)
    normals: List[Vec3] = field(default_factory=list)
    triangles: List[Tuple[int, int, int]] = field(default_factory=list)
    groups: Dict[str, GroupRange] = field(default_factory=dict)

    @property
    def triangle_count(self) -> int:
        return len(self.triangles)

    def bounds(self) -> Tuple[Vec3, Vec3]:
        """(min, max) kose kutularini dondurur; bos mesh icin sifir kutu."""
        if not self.verts:
            return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
        minimum = list(self.verts[0])
        maximum = list(self.verts[0])
        for vertex in self.verts[1:]:
            for axis in range(3):
                if vertex[axis] < minimum[axis]:
                    minimum[axis] = vertex[axis]
                if vertex[axis] > maximum[axis]:
                    maximum[axis] = vertex[axis]
        return (
            (minimum[0], minimum[1], minimum[2]),
            (maximum[0], maximum[1], maximum[2]),
        )

    def merge(self, other: "MeshData") -> "MeshData":
        """Iki mesh'i tek MeshData'da birlestirir (yeni nesne dondurur)."""
        verts = list(self.verts) + list(other.verts)
        normals = _pad_normals(self) + _pad_normals(other)
        offset = len(self.verts)
        tagged: List[Tuple[str, str, Tuple[int, int, int]]] = []
        for tag, color_key, triangle in _tagged_triangles(self):
            tagged.append((tag, color_key, triangle))
        for tag, color_key, triangle in _tagged_triangles(other):
            tagged.append(
                (
                    tag,
                    color_key,
                    (triangle[0] + offset, triangle[1] + offset, triangle[2] + offset),
                )
            )
        merged = MeshData(verts=verts, normals=normals)
        order: List[str] = []
        by_tag: Dict[str, List[Tuple[int, int, int]]] = {}
        color_keys: Dict[str, str] = {}
        for tag, color_key, triangle in tagged:
            if tag not in by_tag:
                order.append(tag)
                by_tag[tag] = []
                color_keys[tag] = color_key
            by_tag[tag].append(triangle)
        for tag in order:
            start = len(merged.triangles)
            merged.triangles.extend(by_tag[tag])
            merged.groups[tag] = (start, len(by_tag[tag]), color_keys[tag])
        return merged

    def transform(
        self,
        translation: Sequence[float] = (0.0, 0.0, 0.0),
        rotation_deg: Sequence[float] = (0.0, 0.0, 0.0),
        scale=1.0,
    ) -> "MeshData":
        """Vertexleri olcekle/dondur/otele; normalleri ters-transpoze ile dondurur."""
        if isinstance(scale, (int, float)):
            scale_x = scale_y = scale_z = float(scale)
        else:
            scale_x = float(scale[0])
            scale_y = float(scale[1])
            scale_z = float(scale[2])
        inverse = (
            1.0 / scale_x if abs(scale_x) > 1e-9 else 0.0,
            1.0 / scale_y if abs(scale_y) > 1e-9 else 0.0,
            1.0 / scale_z if abs(scale_z) > 1e-9 else 0.0,
        )
        tx, ty, tz = float(translation[0]), float(translation[1]), float(translation[2])
        verts: List[Vec3] = []
        for vertex in self.verts:
            rotated = rotate_vector(
                (vertex[0] * scale_x, vertex[1] * scale_y, vertex[2] * scale_z),
                rotation_deg,
            )
            verts.append((rotated[0] + tx, rotated[1] + ty, rotated[2] + tz))
        normals: List[Vec3] = []
        for normal in _pad_normals(self):
            scaled = (
                normal[0] * inverse[0],
                normal[1] * inverse[1],
                normal[2] * inverse[2],
            )
            normals.append(normalize(rotate_vector(scaled, rotation_deg)))
        return MeshData(
            verts=verts,
            normals=normals,
            triangles=list(self.triangles),
            groups=dict(self.groups),
        )

    def flat_normals(self) -> "MeshData":
        """Her ucgen icin ayri vertex + yuz normali uretir (keskin gorunum)."""
        verts: List[Vec3] = []
        normals: List[Vec3] = []
        triangles: List[Tuple[int, int, int]] = []
        for triangle in self.triangles:
            normal = _face_normal(self.verts, triangle)
            base = len(verts)
            for index in triangle:
                verts.append(self.verts[index])
                normals.append(normal)
            triangles.append((base, base + 1, base + 2))
        return MeshData(
            verts=verts,
            normals=normals,
            triangles=triangles,
            groups=dict(self.groups),
        )

    def smooth_normals(self, angle_deg: float = 60.0) -> "MeshData":
        """Aci esigine gore komsu yuz normallerini yumusatir (opsiyonel)."""
        if not self.triangles:
            return MeshData(groups=dict(self.groups))
        cos_limit = math.cos(math.radians(float(angle_deg)))
        key = _position_key
        face_normals: List[Vec3] = []
        incident: Dict[Tuple[float, float, float], Dict[int, Vec3]] = {}
        for index, triangle in enumerate(self.triangles):
            normal = _face_normal(self.verts, triangle)
            face_normals.append(normal)
            for corner in triangle:
                incident.setdefault(key(self.verts[corner]), {})[index] = normal
        clusters: Dict[Tuple[float, float, float], List[Tuple[Vec3, Vec3]]] = {}
        for position_key, faces in incident.items():
            local: List[Tuple[Vec3, Vec3]] = []
            for normal in faces.values():
                for cluster_index, cluster in enumerate(local):
                    if dot(normal, cluster[0]) >= cos_limit:
                        local[cluster_index] = (cluster[0], add(cluster[1], normal))
                        break
                else:
                    local.append((normal, normal))
            clusters[position_key] = local
        verts: List[Vec3] = []
        normals: List[Vec3] = []
        triangles: List[Tuple[int, int, int]] = []
        for index, triangle in enumerate(self.triangles):
            normal = face_normals[index]
            base = len(verts)
            for corner in triangle:
                position = self.verts[corner]
                smoothed = normal
                for cluster in clusters[key(position)]:
                    if dot(normal, cluster[0]) >= cos_limit:
                        smoothed = normalize(cluster[1])
                        break
                verts.append(position)
                normals.append(smoothed)
            triangles.append((base, base + 1, base + 2))
        return MeshData(
            verts=verts,
            normals=normals,
            triangles=triangles,
            groups=dict(self.groups),
        )


def _face_normal(verts: Sequence[Vec3], triangle: Sequence[int]) -> Vec3:
    a = verts[triangle[0]]
    b = verts[triangle[1]]
    c = verts[triangle[2]]
    return normalize(cross(sub(b, a), sub(c, a)))


def _position_key(vertex: Vec3) -> Tuple[float, float, float]:
    return (round(vertex[0], 5), round(vertex[1], 5), round(vertex[2], 5))


def _pad_normals(mesh: MeshData) -> List[Vec3]:
    normals = list(mesh.normals)
    if len(normals) < len(mesh.verts):
        normals.extend([(0.0, 1.0, 0.0)] * (len(mesh.verts) - len(normals)))
    return normals[: len(mesh.verts)]


def _tagged_triangles(mesh: MeshData):
    tags: List[str] = ["default"] * len(mesh.triangles)
    color_keys: List[str] = ["default"] * len(mesh.triangles)
    for tag, (start, count, color_key) in mesh.groups.items():
        for index in range(start, min(start + count, len(tags))):
            if index >= 0:
                tags[index] = tag
                color_keys[index] = color_key
    for index, triangle in enumerate(mesh.triangles):
        yield tags[index], color_keys[index], triangle
