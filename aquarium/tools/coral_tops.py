"""What each coral looks like from straight above: how high its real mesh stands, 128 x 128 heights a shape, for animals that sit on it.

The animals' distance grid has a coral as a ball, 12.5 cm to a cell: good enough to swim round, useless to sit on. This writes
aquarium/scene/coral_tops.npz from the meshes that Unreal draws; service/world/hawkfish.py stands the maps where reef.json has each coral.
Again only when a coral's mesh changes (a new layout needs nothing).

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.coral_tops
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from aquarium.tools.common import AQ, assets

SIDE = 128
OUT = AQ / "scene" / "coral_tops.npz"


def triangles(path: Path) -> np.ndarray:
    """(n, 3, 3) metres, y up, as modelled."""
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    doc, blob, out = json.loads(b[20:20 + n]), b[28 + n:], []

    def get(i, kind, width):
        a = doc["accessors"][i]
        v = doc["bufferViews"][a["bufferView"]]
        size = np.dtype(kind).itemsize
        return np.ndarray((a["count"], width), kind, blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", size * width), size))

    for m in doc["meshes"]:
        for p in m["primitives"]:
            at = get(p["attributes"]["POSITION"], "<f4", 3)
            out.append(at[get(p["indices"], {5125: "<u4", 5123: "<u2"}[doc["accessors"][p["indices"]]["componentType"]], 1)[:, 0].reshape(-1, 3)])
    return np.concatenate(out).astype(float)


def top(t: np.ndarray, rng) -> tuple[np.ndarray, float, float]:
    """(heights as 1..255 of the tallest, 0 where there is nothing; half the map's width; the tallest), metres as modelled."""
    half, tall = 1.001 * np.abs(t[..., [0, 2]]).max(), t[..., 1].max()
    area = 0.5 * np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1)
    cell = 2 * half / SIDE
    each = np.maximum(3, np.ceil(6 * area / cell ** 2)).astype(int)         # points on every triangle, thick enough to leave no hole
    k = np.repeat(np.arange(len(t)), each)
    a, b = rng.random((2, len(k)))
    a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
    p = np.concatenate([t[k, 0] + a[:, None] * (t[k, 1] - t[k, 0]) + b[:, None] * (t[k, 2] - t[k, 0]), t.reshape(-1, 3)])
    x, z = (np.clip((p[:, c] + half) / cell, 0, SIDE - 1).astype(int) for c in (0, 2))
    h = np.full(SIDE * SIDE, -1.0)
    np.maximum.at(h, x * SIDE + z, np.maximum(p[:, 1], 0))
    return np.where(h < 0, 0, 1 + np.rint(254 * h / tall)).astype(np.uint8).reshape(SIDE, SIDE), half, tall


def main() -> None:
    rng, names, maps, size = np.random.default_rng(1), [], [], []
    kinds = {k["file"] for k in json.loads((assets() / "corals" / "index.json").read_text()).values() if "file" in k} or None
    for f in sorted((assets() / "corals").glob("*.glb")):
        if f.stem.startswith(("rubble", "anemone")) or (kinds and f"corals/{f.name}" not in kinds):
            continue
        m, half, tall = top(triangles(f), rng)
        names.append(f"corals/{f.name}"), maps.append(m), size.append((half, tall))
        print(f"  {f.stem:16s} half {half:.3f} tall {tall:.3f} covered {(m > 0).mean():.2f}", flush=True)
    np.savez_compressed(OUT, name=np.array(names), top=np.array(maps), size=np.array(size, np.float32))
    print(OUT, len(names), "shapes,", OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
