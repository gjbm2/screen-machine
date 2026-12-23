"""Write a glTF binary with one mesh: positions, normals, UVs, vertex colours and a PBR material.

trimesh writes either vertex colours or textures, never both, and the reef needs both: the colours carry the masks the
engine's materials read (docs/AQUARIUM.md, assets).
"""
from __future__ import annotations

import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image

FLOAT, U32, U8 = 5126, 5125, 5121


def linear_to_srgb(a: np.ndarray) -> np.ndarray:
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, 12.92 * a, 1.055 * np.power(a, 1 / 2.4) - 0.055)


def srgb_to_linear(a: np.ndarray) -> np.ndarray:
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def image(a: np.ndarray) -> Image.Image:
    return Image.fromarray(np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8))


def _encode(img: Image.Image, quality: int) -> tuple[bytes, str]:
    out = io.BytesIO()
    if img.mode == "RGBA" or quality >= 100:
        img.save(out, "PNG", compress_level=6)
        return out.getvalue(), "image/png"
    img.save(out, "JPEG", quality=quality, subsampling=0)
    return out.getvalue(), "image/jpeg"


def write_glb(path: Path, name: str, verts, faces, normals, uv, colours, *, base: Image.Image, normal: Image.Image,
              orm: Image.Image, double_sided: bool = False, quality: int = 93) -> int:
    """colours: (N, 4) 0..1, stored as they are (masks, not sRGB). orm: R occlusion, G roughness, B metallic."""
    blob, views, accessors = bytearray(), [], []

    def view(data: bytes, target: int | None = None) -> int:
        blob.extend(b"\0" * (-len(blob) % 4))
        v = {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data)}
        if target:
            v["target"] = target
        views.append(v)
        blob.extend(data)
        return len(views) - 1

    def accessor(a: np.ndarray, ctype: int, kind: str, target: int, **extra) -> int:
        accessors.append({"bufferView": view(a.tobytes(), target), "componentType": ctype, "count": len(a), "type": kind, **extra})
        return len(accessors) - 1

    v = np.asarray(verts, "<f4")
    attributes = {
        "POSITION": accessor(v, FLOAT, "VEC3", 34962, min=v.min(0).tolist(), max=v.max(0).tolist()),
        "NORMAL": accessor(np.asarray(normals, "<f4"), FLOAT, "VEC3", 34962),
        "TEXCOORD_0": accessor(np.asarray(uv, "<f4"), FLOAT, "VEC2", 34962),
        "COLOR_0": accessor(np.rint(np.clip(colours, 0, 1) * 255).astype(np.uint8), U8, "VEC4", 34962, normalized=True),
    }
    indices = accessor(np.asarray(faces, "<u4").reshape(-1), U32, "SCALAR", 34963)
    images = []
    for img in (base, normal, orm):
        data, mime = _encode(img, quality)
        images.append({"bufferView": view(data), "mimeType": mime})
    doc = {
        "asset": {"version": "2.0", "generator": "screen-machine aquarium"}, "scene": 0, "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{"attributes": attributes, "indices": indices, "material": 0}]}],
        "materials": [{"name": name, "doubleSided": double_sided, "normalTexture": {"index": 1}, "occlusionTexture": {"index": 2},
                       "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicRoughnessTexture": {"index": 2}}}],
        "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        "textures": [{"source": i, "sampler": 0} for i in range(3)],
        "images": images, "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": 0}],
    }
    blob.extend(b"\0" * (-len(blob) % 4))
    doc["buffers"][0]["byteLength"] = len(blob)
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    part.replace(path)
    return path.stat().st_size
