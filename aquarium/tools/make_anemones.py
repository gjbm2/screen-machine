"""The anemones' meshes: <assets>/fish/anemone_<sort>/anemone_<sort>.glb. A vertex says what it is, not only where: UV0 (ring, turn), UV1 (along,
round), colour the tentacle's four random numbers. It stands where the shader puts it open in still water (anemone_shape.py).

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.make_anemones
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

from aquarium.tools import anemone_shape as A
from aquarium.tools.common import assets


def glb(path: Path, name: str, p, n, f, uv0, uv1, colour) -> None:
    blob, views, acc = bytearray(), [], []

    def add(a, ctype, kind, target, **extra):
        blob.extend(b"\0" * (-len(blob) % 4))
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": a.nbytes, "target": target})
        blob.extend(a.tobytes())
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(a), "type": kind, **extra})
        return len(acc) - 1

    p = np.asarray(p, "<f4")
    at = {"POSITION": add(p, 5126, "VEC3", 34962, min=p.min(0).tolist(), max=p.max(0).tolist()), "NORMAL": add(np.asarray(n, "<f4"), 5126, "VEC3", 34962),
          "TEXCOORD_0": add(np.asarray(uv0, "<f4"), 5126, "VEC2", 34962), "TEXCOORD_1": add(np.asarray(uv1, "<f4"), 5126, "VEC2", 34962),
          "COLOR_0": add(np.rint(np.clip(colour, 0, 1) * 255).astype("u1"), 5121, "VEC4", 34962, normalized=True)}
    i = add(np.asarray(f, "<u4").reshape(-1), 5125, "SCALAR", 34963)
    blob.extend(b"\0" * (-len(blob) % 4))
    js = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0, "name": name}],
                     "meshes": [{"name": name, "primitives": [{"attributes": at, "indices": i, "material": 0}]}], "materials": [{"name": name}],
                     "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}).encode()
    js += b" " * (-len(js) % 4)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))
    part.replace(path)


def make(sort: str, out: Path) -> Path:
    v, f = A.names(sort)
    v[:, 4:] = np.rint(v[:, 4:] * 255) / 255                    # as the colour will carry them
    p, n, _ = A.pose(sort, v)
    f = f[np.linalg.norm(np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]]), axis=1) > 1e-7]
    turn = lambda a: np.stack([a[:, 1], a[:, 2], -a[:, 0]], -1)  # noqa: E731    Unreal X Y Z -> glTF (docs/AQUARIUM.md section 2)
    p, n = turn(p) * 0.01, turn(n)
    face = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    inward = (face * n[f].sum(1)).sum(1) < 0
    f[inward] = f[inward][:, [0, 2, 1]]
    path = out / f"anemone_{sort}" / f"anemone_{sort}.glb"
    glb(path, path.stem, p, n, f, np.c_[v[:, 0], v[:, 1] / (2 * math.pi)], np.c_[v[:, 2], v[:, 3] / (2 * math.pi)], v[:, 4:])
    print(f"  {path.stem:22s} {len(f):6d} faces  {path.stat().st_size / 1e6:.1f} MB  {path}")
    return path


if __name__ == "__main__":
    for s in A.KINDS:
        make(s, assets() / "fish")
