"""CsgModel: MeshData'yi raylib Model'e cevirir, yuzey shader'i + materyalle cizer.

Motor katmani oldugu icin pyray'i dogrudan kullanabilir. Grup basina ayri
Model tutar (ev icin 5-10 grup); grup rengi cizim rengi (tint) olarak verilir,
materyal metal/puruzluluk degerlerini tasir. SurfaceShader vertex color
desteklemedigi icin bu yontem secildi.

UV: box projeksiyon - ucgen normalinin baskin eksenine gore x->(z,y),
y->(x,z), z->(x,y); UV = yerel metre (32 px/m doku yogunlugu icin 1.0 m).
Istege bagli ``albedo`` sozlugu grup adi -> doku yolu esler; eslesen gruplar
doku ile (tint beyaz), digerleri eski palet tint'i ile cizilir.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..csg.clip import cross, normalize, sub
from ..csg.mesh import MeshData
from ..logging_manager import LogManager
from ..physics.math3d import quat_rotate, quat_to_axis_angle
from ._raylib import require

_LOG = LogManager.get()

_DEFAULT_COLOR = (170, 168, 160, 255)
_UV_METRES = 1.0  # 32x32 doku 1 metreye denk gelir (32 px/m)
_WHITE = (255, 255, 255, 255)

# raylib Mesh'in CPU tarafi isaretcileri; model kopyasinda NULL'lanir ki
# unload_model Python (cffi) bellegini serbest birakmasin.
_MESH_ARRAY_FIELDS = (
    "vertices",
    "texcoords",
    "texcoords2",
    "normals",
    "tangents",
    "colors",
    "indices",
    "animVertices",
    "animNormals",
    "boneIndices",
    "boneWeights",
)


class CsgModel:
    def __init__(self, surface: Any) -> None:
        self._surface = surface
        self._groups: List[
            Tuple[str, object, Material, Tuple[int, int, int, int]]
        ] = []
        self._triangle_count = 0
        _LOG.debug("CsgModel.__init__")

    @property
    def triangle_count(self) -> int:
        return self._triangle_count

    def build(
        self,
        mesh_data: MeshData,
        palette: Dict[str, Sequence[int]],
        albedo: Optional[Dict[str, str]] = None,
    ) -> "CsgModel":
        """MeshData gruplarini (ayni renk+doku olanlari birlestirerek) Modele cevirir.

        ``albedo`` verilirse eslesen gruplar doku ile (beyaz tint) cizilir;
        eslesmeyen gruplar eski palet tint davranisini korur.
        """
        if self._groups:
            self.unload()
        palette = palette or {}
        albedo = albedo or {}
        groups = mesh_data.groups
        if not groups and mesh_data.triangles:
            groups = {"default": (0, len(mesh_data.triangles), "default")}
        # Ayni renk + doku anahtarina sahip gruplar tek Model'de birlestirilir
        # (draw call ve doku yukleme sayisini azaltir; sira korunur).
        merged: Dict[tuple, List] = {}
        order: List[tuple] = []
        for group, (start, count, color_key) in groups.items():
            if count <= 0:
                continue
            positions, normals, texcoords = _triangle_arrays(mesh_data, start, count)
            if not positions:
                continue
            albedo_path = _resolve_albedo(albedo, group, color_key)
            if albedo_path:
                color = _WHITE
            else:
                color = _normalize_color(
                    palette.get(color_key, palette.get(group, _DEFAULT_COLOR))
                )
            key = (albedo_path or "", color)
            entry = merged.get(key)
            if entry is None:
                entry = [[], [], [], [], albedo_path, color]
                merged[key] = entry
                order.append(key)
            entry[0].append(group)
            entry[1].extend(positions)
            entry[2].extend(normals)
            entry[3].extend(texcoords)
        for key in order:
            names, positions, normals, texcoords, albedo_path, color = merged[key]
            model, material = self._create_model(
                positions, normals, texcoords, albedo_path
            )
            label = "+".join(names)
            self._groups.append((label, model, material, color))
            _LOG.debug(
                "CsgModel.build grup=%s ucgen=%d renk=%s doku=%s",
                label,
                len(positions) // 9,
                color,
                Path(albedo_path).name if albedo_path else "-",
            )
        self._triangle_count = mesh_data.triangle_count
        _LOG.info(
            "CsgModel hazir: %d cizim grubu, %d ucgen",
            len(self._groups),
            self._triangle_count,
        )
        return self

    def draw(
        self,
        position: Sequence[float],
        scale=1.0,
        camera=None,
        orientation: Optional[Sequence[float]] = None,
        pivot: Sequence[float] = (0.0, 0.0, 0.0),
        tint=None,
    ) -> None:
        """Modeli konum/olcek/donus/pivot ve istege bagli tint ile cizer."""
        if not self._groups:
            return
        rl = require()
        if camera is not None:
            self._surface.update(camera)
        origin = rl.Vector3(float(position[0]), float(position[1]), float(position[2]))
        if isinstance(scale, (int, float)):
            scale_vector = (float(scale), float(scale), float(scale))
            uniform = True
        else:
            scale_vector = (float(scale[0]), float(scale[1]), float(scale[2]))
            uniform = False
        rotation = None
        if orientation is not None:
            axis, angle = quat_to_axis_angle(orientation)
            scaled_pivot = (
                float(pivot[0]) * scale_vector[0],
                float(pivot[1]) * scale_vector[1],
                float(pivot[2]) * scale_vector[2],
            )
            offset = quat_rotate(orientation, scaled_pivot)
            origin = rl.Vector3(
                float(position[0]) - offset[0],
                float(position[1]) - offset[1],
                float(position[2]) - offset[2],
            )
            rotation = (
                rl.Vector3(float(axis[0]), float(axis[1]), float(axis[2])),
                float(angle),
            )
        for group, model, material, base_color in self._groups:
            self._surface.update_material(material)
            color = _tint_color(base_color, tint, rl)
            if rotation is None and uniform:
                rl.draw_model(model, origin, scale_vector[0], color)
            else:
                if rotation is None:
                    axis = rl.Vector3(0.0, 1.0, 0.0)
                    angle = 0.0
                else:
                    axis, angle = rotation
                rl.draw_model_ex(
                    model,
                    origin,
                    axis,
                    angle,
                    rl.Vector3(*scale_vector),
                    color,
                )
        _LOG.debug("CsgModel.draw grup=%d", len(self._groups))

    def unload(self) -> None:
        """Tum grup modellerini ve materyalleri GPU'dan temizler."""
        if not self._groups:
            return
        rl = require()
        for _group, model, material, _color in self._groups:
            rl.unload_model(model)
            material.unload()
        self._groups = []
        _LOG.info("CsgModel kaldirildi")

    # -- model kurulumu ------------------------------------------------

    def _create_model(
        self,
        positions: Sequence[float],
        normals: Sequence[float],
        texcoords: Sequence[float],
        albedo_path: Optional[str] = None,
    ):
        rl = require()
        vertex_count = len(positions) // 3
        mesh = rl.Mesh()
        mesh.vertexCount = vertex_count
        mesh.triangleCount = vertex_count // 3
        # CFFI dizileri struct alaninda sadece ham isaretci olarak durur; yerel
        # referanslar upload bitene kadar yasatilir yoksa bellek erken serbest kalir.
        vertex_array = rl.ffi.new("float[]", positions)
        normal_array = rl.ffi.new("float[]", normals)
        texcoord_array = rl.ffi.new("float[]", texcoords)
        mesh.vertices = vertex_array
        mesh.normals = normal_array
        mesh.texcoords = texcoord_array
        rl.upload_mesh(mesh, False)
        model = rl.load_model_from_mesh(mesh)
        _release_mesh_arrays(rl, model)
        from ..materials import Material

        material = Material(base_color=_WHITE, albedo_path=albedo_path)
        self._surface.apply_material_to(model, material)
        return model, material


def _triangle_arrays(mesh_data: MeshData, start: int, count: int):
    """Grup araligindaki ucgenleri sirali float dizilerine (x,y,z) acar.

    UV'ler ucgen normalinin baskin eksenine gore box projeksiyonla uretilir:
    x -> (z, y), y -> (x, z), z -> (x, y); olcek 1.0 m (32 px/m).
    """
    positions: List[float] = []
    normals: List[float] = []
    texcoords: List[float] = []
    has_normals = len(mesh_data.normals) == len(mesh_data.verts)
    end = min(start + count, len(mesh_data.triangles))
    for index in range(start, end):
        triangle = mesh_data.triangles[index]
        a = mesh_data.verts[triangle[0]]
        b = mesh_data.verts[triangle[1]]
        c = mesh_data.verts[triangle[2]]
        face = normalize(cross(sub(b, a), sub(c, a)))
        axis = _dominant_axis(face)
        if has_normals:
            corner_normals = [mesh_data.normals[corner] for corner in triangle]
        else:
            corner_normals = [face, face, face]
        for corner, normal in zip(triangle, corner_normals):
            vertex = mesh_data.verts[corner]
            positions.extend((vertex[0], vertex[1], vertex[2]))
            normals.extend((normal[0], normal[1], normal[2]))
            texcoords.extend(_box_uv(vertex, axis))
    return positions, normals, texcoords


def _dominant_axis(normal: Sequence[float]) -> int:
    """Normalin mutlak degeri en buyuk eksen indeksini dondurur."""
    magnitudes = (abs(float(normal[0])), abs(float(normal[1])), abs(float(normal[2])))
    if max(magnitudes) < 1e-9:
        return 2
    return magnitudes.index(max(magnitudes))


def _box_uv(vertex: Sequence[float], axis: int) -> Tuple[float, float]:
    """Box projeksiyon UV'si: baskin eksene dik duzlem koordinatlari."""
    x = float(vertex[0]) / _UV_METRES
    y = float(vertex[1]) / _UV_METRES
    z = float(vertex[2]) / _UV_METRES
    if axis == 0:
        return (z, y)
    if axis == 1:
        return (x, z)
    return (x, y)


def _resolve_albedo(
    albedo: Dict[str, str],
    group: str,
    color_key: str,
) -> Optional[str]:
    """Grup (veya renk anahtari) icin gecerli doku yolunu dondurur."""
    path = albedo.get(group)
    if path is None:
        path = albedo.get(color_key)
    if not path:
        return None
    path = str(path)
    if not Path(path).is_file():
        _LOG.warning("CsgModel: albedo dosyasi yok, tint kullanilacak: %s", path)
        return None
    return path


def _normalize_color(color: Sequence[int]) -> Tuple[int, int, int, int]:
    values = [int(value) for value in color]
    while len(values) < 4:
        values.append(255)
    return (values[0], values[1], values[2], values[3])


def _tint_color(base: Sequence[int], tint, rl):
    if tint is None:
        return rl.Color(base[0], base[1], base[2], base[3])
    if hasattr(tint, "r"):
        tint_values = [int(tint.r), int(tint.g), int(tint.b), int(tint.a)]
    elif isinstance(tint, (tuple, list)):
        tint_values = [int(value) for value in tint]
        while len(tint_values) < 4:
            tint_values.append(255)
    else:
        return tint
    return rl.Color(
        base[0] * tint_values[0] // 255,
        base[1] * tint_values[1] // 255,
        base[2] * tint_values[2] // 255,
        base[3] * tint_values[3] // 255,
    )


def _release_mesh_arrays(rl, model) -> None:
    if model.meshCount < 1:
        return
    mesh = model.meshes[0]
    for field in _MESH_ARRAY_FIELDS:
        try:
            setattr(mesh, field, rl.ffi.NULL)
        except AttributeError:
            continue
