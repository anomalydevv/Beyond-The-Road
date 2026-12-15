"""GLB dosyalarindan 'glass' materyalli primitifleri ayri <ad>_glass.glb dosyasina cikarir.

Kullanim: python tools/split_glass.py
Cikti: assets/models/car/*_glass.glb (semi-transparent camlar icin oyun kodu
tarafindan ayri saydam materyalle cizilir).
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAR_DIR = ROOT / "assets" / "models" / "car"

_COMPONENT_SIZE = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
_TYPE_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}

SOURCES = (
    ("windshield.glb", "windshield_glass.glb"),
    ("rear_glass.glb", "rear_glass_glass.glb"),
    ("door_left.glb", "door_left_glass.glb"),
    ("door_right.glb", "door_right_glass.glb"),
)


def _read_glb(path: Path):
    data = path.read_bytes()
    magic, _version, _total = struct.unpack_from("<III", data, 0)
    if magic != 0x46546C67:
        raise ValueError("GLB imzasi gecersiz: %s" % path)
    json_len, json_type = struct.unpack_from("<II", data, 12)
    if json_type != 0x4E4F534A:
        raise ValueError("JSON chunk yok: %s" % path)
    document = json.loads(data[20:20 + json_len].decode("utf-8"))
    bin_start = 20 + json_len
    bin_len, bin_type = struct.unpack_from("<II", data, bin_start)
    if bin_type != 0x004E4942:
        raise ValueError("BIN chunk yok: %s" % path)
    binary = data[bin_start + 8:bin_start + 8 + bin_len]
    return document, binary


def _accessor_bytes(document, binary, accessor_index):
    accessor = document["accessors"][accessor_index]
    view = document["bufferViews"][accessor["bufferView"]]
    component_size = _COMPONENT_SIZE[accessor["componentType"]]
    element_size = component_size * _TYPE_COUNT[accessor["type"]]
    count = int(accessor["count"])
    offset = int(view.get("byteOffset", 0)) + int(accessor.get("byteOffset", 0))
    stride = int(view.get("byteStride", element_size) or element_size)
    if stride == element_size:
        return binary[offset:offset + count * element_size], element_size
    chunks = []
    for index in range(count):
        start = offset + index * stride
        chunks.append(binary[start:start + element_size])
    return b"".join(chunks), element_size


def _build_glass_glb(source: Path, target: Path) -> None:
    document, binary = _read_glb(source)
    glass_material = None
    for index, material in enumerate(document.get("materials", [])):
        if str(material.get("name", "")).lower() == "glass":
            glass_material = index
            break
    if glass_material is None:
        raise RuntimeError("glass materyali yok: %s" % source)

    out_buffer = bytearray()
    out_views = []
    out_accessors = []
    primitives = []

    def add_accessor(old_index: int) -> int:
        old = document["accessors"][old_index]
        raw, _element = _accessor_bytes(document, binary, old_index)
        while len(out_buffer) % 4 != 0:
            out_buffer.append(0)
        view_offset = len(out_buffer)
        out_buffer.extend(raw)
        view = {
            "buffer": 0,
            "byteOffset": view_offset,
            "byteLength": len(raw),
        }
        target_value = document["bufferViews"][old["bufferView"]].get("target")
        if target_value in (34962, 34963):
            view["target"] = int(target_value)
        out_views.append(view)
        new_accessor = {
            "bufferView": len(out_views) - 1,
            "componentType": old["componentType"],
            "count": old["count"],
            "type": old["type"],
        }
        for key in ("min", "max", "normalized"):
            if key in old:
                new_accessor[key] = old[key]
        out_accessors.append(new_accessor)
        return len(out_accessors) - 1

    for mesh in document.get("meshes", []):
        for primitive in mesh.get("primitives", []):
            if primitive.get("material") != glass_material:
                continue
            new_primitive = {
                "attributes": {
                    name: add_accessor(index)
                    for name, index in primitive.get("attributes", {}).items()
                },
                "material": 0,
                "mode": primitive.get("mode", 4),
            }
            if "indices" in primitive:
                new_primitive["indices"] = add_accessor(primitive["indices"])
            primitives.append(new_primitive)

    if not primitives:
        raise RuntimeError("glass primitifi yok: %s" % source)

    name = target.stem
    out_doc = {
        "asset": {"version": "2.0", "generator": "btr-split-glass"},
        "scene": 0,
        "scenes": [{"name": "Scene", "nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "materials": [
            {
                "name": "glass",
                "doubleSided": True,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [0.72, 0.86, 0.94, 1.0],
                    "metallicFactor": 0.25,
                    "roughnessFactor": 0.06,
                },
            }
        ],
        "meshes": [{"name": name, "primitives": primitives}],
        "accessors": out_accessors,
        "bufferViews": out_views,
        "buffers": [{"byteLength": len(out_buffer)}],
    }
    while len(out_buffer) % 4 != 0:
        out_buffer.append(0)
    out_doc["buffers"][0]["byteLength"] = len(out_buffer)
    json_bytes = json.dumps(out_doc, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "
    total = 12 + 8 + len(json_bytes) + 8 + len(out_buffer)
    with target.open("wb") as handle:
        handle.write(struct.pack("<III", 0x46546C67, 2, total))
        handle.write(struct.pack("<II", len(json_bytes), 0x4E4F534A))
        handle.write(json_bytes)
        handle.write(struct.pack("<II", len(out_buffer), 0x004E4942))
        handle.write(bytes(out_buffer))
    print("yazildi: %s (%d primitif, %d bayt)" % (target.name, len(primitives), total))


def main() -> None:
    for source_name, target_name in SOURCES:
        source = CAR_DIR / source_name
        if not source.exists():
            raise FileNotFoundError(source)
        _build_glass_glb(source, CAR_DIR / target_name)


if __name__ == "__main__":
    main()
