"""The true surface of the boulder corals, for animals that sit on them: aquarium/scene/boulder_skins.npz.

The animals' distance grid knows a coral as a ball in 12 cm cells, and an ellipsoid is centimetres out: a worm of two centimetres needs the mesh.
For every massive, brain and encrusting coral in <assets>/corals: points spread evenly over it, the way out of it there (smoothed over the
polyps), and whether the water is open before it. The world puts them where reef.json says each colony stands. Run again when those meshes change.

    ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.boulder_skins [--out <file>]
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

from aquarium.tools.common import assets

POINTS = 4000
KINDS = "massive", "brain", "encrusting"
HERE = Path(__file__).resolve().parents[1] / "scene" / "boulder_skins.npz"


def triangles(path: Path) -> np.ndarray:
    b = path.read_bytes()
    n = struct.unpack("<I", b[12:16])[0]
    js, blob = json.loads(b[20:20 + n]), b[28 + n:]

    def read(i, kind, width):
        a = js["accessors"][i]
        v = js["bufferViews"][a["bufferView"]]
        size = np.dtype(kind).itemsize
        return np.ndarray((a["count"], width), kind, blob, v.get("byteOffset", 0) + a.get("byteOffset", 0), (v.get("byteStride", size * width), size))

    out = []
    for m in js["meshes"]:
        for p in m["primitives"]:
            v = read(p["attributes"]["POSITION"], "<f4", 3)
            i = read(p["indices"], {5125: "<u4", 5123: "<u2"}[js["accessors"][p["indices"]]["componentType"]], 1)[:, 0].reshape(-1, 3)
            out.append(v[i])
    return np.concatenate(out).astype(float)


def skin(t: np.ndarray, rng) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    area = np.linalg.norm(n, axis=1)
    n /= np.maximum(area, 1e-15)[:, None]
    m = 30000
    k = np.searchsorted(np.cumsum(area) / area.sum(), rng.random(m)).clip(0, len(t) - 1)
    a, b = rng.random((2, m))
    a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
    p = t[k, 0] + a[:, None] * (t[k, 1] - t[k, 0]) + b[:, None] * (t[k, 2] - t[k, 0])
    size = float(np.linalg.norm(np.ptp(p, axis=0)[[0, 2]]) / 2)                       # about its radius, corner to corner
    tree = cKDTree(p)
    soft = np.array([n[k[j]].sum(0) for j in tree.query_ball_point(p[:POINTS], 0.10 * size)])
    way = soft / np.maximum(np.linalg.norm(soft, axis=1), 1e-9)[:, None]
    flat = np.array([len(j) for j in tree.query_ball_point(p[:POINTS], 0.10 * size)])
    even = np.linalg.norm(soft, axis=1) / flat                                          # 1: a smooth face; less: an edge, a hole, a crevice
    q = p[:POINTS]
    free = np.ones(POINTS, bool)
    for far in np.linspace(0.12, 0.7, 9):                                               # straight out of it there is only water
        free &= tree.query(q + way * far * size)[0] > min(0.6 * far, 0.14) * size
    return q, way, free & (even > 0.45)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE)
    a = ap.parse_args()
    index = json.loads((assets() / "corals" / "index.json").read_text())
    rng, out = np.random.default_rng(1), {}
    for name, e in index.items():
        if e["kind"] in KINDS:
            p, n, free = skin(triangles(assets() / e["file"]), rng)
            out[f"{name}.at"], out[f"{name}.way"], out[f"{name}.free"] = p.astype(np.float16), np.rint(n * 127).astype(np.int8), free
            print(f"  {name:14s} radius {e['radius_m']:.3f} height {e['height_m']:.3f}  box {np.round(p.min(0), 3)} {np.round(p.max(0), 3)}  open {free.mean():.2f}", flush=True)
    np.savez_compressed(a.out, **out)
    print(a.out, round(a.out.stat().st_size / 1e3), "kB")


if __name__ == "__main__":
    main()
