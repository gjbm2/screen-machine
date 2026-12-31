"""Where a fish's mouth meets a coral: a few dozen points on the outside of every stony coral's mesh, for the world service.

    python -m aquarium.tools.coral_mouths            # reads <workspace>/assets/corals, writes aquarium/scene/coral_mouths.json

The world knows a coral by its height and radius, and the distance grid by a ball. A 13 cm fish that picks at "the surface" of either picks at the water
beside a branching coral. So: from inside each mesh, out in even directions, the outermost surface that way, and which way it faces. Mesh units and axes.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np

from aquarium.tools.common import assets

KINDS = "staghorn", "bushy", "pocillopora", "table", "plate", "finger"
OUT = Path(__file__).resolve().parents[1] / "scene" / "coral_mouths.json"


def triangles(path: Path) -> np.ndarray:
    raw = path.read_bytes()
    n = struct.unpack("<I", raw[12:16])[0]
    doc, rest, out = json.loads(raw[20:20 + n]), raw[28 + n:], []

    def read(i, width):
        a = doc["accessors"][i]
        v, kind = doc["bufferViews"][a["bufferView"]], np.dtype({5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]])
        return np.ndarray((a["count"], width), kind, rest, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", kind.itemsize * width), kind.itemsize))
    for m in doc["meshes"]:
        for p in m["primitives"]:
            out.append(read(p["attributes"]["POSITION"], 3)[read(p["indices"], 1)[:, 0].reshape(-1, 3)])
    return np.concatenate(out).astype(float)


def mouths(t: np.ndarray, many: int = 90) -> np.ndarray:
    """(n, 6): points on the outside and the way out there."""
    rng = np.random.default_rng(1)
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(n, axis=1)
    k = rng.choice(len(t), 60000, p=area / area.sum())
    a, b = rng.random((2, len(k), 1))
    a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
    p = t[k, 0] + a * (t[k, 1] - t[k, 0]) + b * (t[k, 2] - t[k, 0])
    high = np.percentile(p[:, 1], 97)
    middle = np.array([np.median(p[:, 0]), 0.35 * high, np.median(p[:, 2])])
    off = p - middle
    far = np.linalg.norm(off, axis=1)
    way = off / far[:, None]
    i = np.arange(many) + 0.5                                       # evenly over the sky, and a little below level
    y = 1 - 1.15 * i / many
    around = np.pi * (1 + 5 ** 0.5) * i
    rows = []
    for d in np.stack([np.sqrt(1 - y * y) * np.cos(around), y, np.sqrt(1 - y * y) * np.sin(around)], -1):
        near = np.flatnonzero(way @ d > 0.975)
        if len(near) < 12:
            continue
        m = near[np.argsort(far[near])[int(0.93 * len(near))]]
        if p[m, 1] < 0.12 * high:
            continue
        out = way[near].mean(0) + [0, 0.35, 0]                      # polyps are picked from outside and rather from above
        rows.append(np.r_[p[m], out / np.linalg.norm(out)])
    return np.array(rows)


def main() -> None:
    table = {}
    for kind in KINDS:
        for f in sorted((assets() / "corals").glob(f"{kind}_*.glb")):
            m = mouths(triangles(f))
            table[f"corals/{f.name}"] = m.round(4).tolist()
            print(f.name, len(m), "reach", np.linalg.norm(m[:, [0, 2]], axis=1).max().round(3), "high", m[:, 1].max().round(3), flush=True)
    OUT.write_text(json.dumps(table, separators=(",", ":")) + "\n")
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
