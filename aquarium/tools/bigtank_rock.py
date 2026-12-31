"""The big tank's rockwork, from scans of real rock (Poly Haven, CC0: coast_rocks_05, boulder_01, namaqualand_boulder_02, in assets/rocks): broken
faces, ledges and cracks that no noise makes. Each scan is stood in the sand in groups, its foot worn back so that it overhangs, and the sand is
drifted against it. The colour is the material's (bigtank_ground.hlsl); the vertices carry what the shape knows: r how open to the light, g the
scan's own light and dark, b how near the sand.

    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_rock            # the boxes the animals must keep out of, metres
    aquarium/tools/bigtank_cpu.sh python -m aquarium.tools.bigtank_rock sketch.png # the groups from above and from both windows, plainly shaded
"""
from __future__ import annotations

import json
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

from aquarium.tools import bigtank_tank as T
from aquarium.tools.common import workspace

SCANS = workspace() / "assets" / "rocks"
LUM = np.array([.2126, .7152, .0722])
FOOT, WORN = .32, .20            # the undercut: how high over the sand it reaches (m), and how much of its breadth a rock has lost right at the sand
SLAB, BLOCKS, LUMP = "coast_rocks_05", "namaqualand_boulder_02", "boulder_01"        # a broken slab on pitted bedrock; split blocks; a craggy lump
# One row a rock: group, scan, x (m, the viewer's right), z (into the water), turn (degrees), tilt (degrees, about its own x: beds lie at a slant),
# size (against the scan's own), how much of its height is under the sand. The windows look straight in at x = -2 and +2 and see the sand from 4.5 m
# in: that way lies open sand. Between them stands the largest group, 9 to 11 m in, so each window has it to one side; the others are outside, near
# and far, no two alike.
ROCKS: list[tuple] = [                 # in each group one large rock, one or two middling, and RUBBLE round their feet
    ("", SLAB, .35, -10.3, 25, 7, 1.05, .46), ("", BLOCKS, -1.05, -11.9, 20, -5, .78, .22), ("", LUMP, 1.65, -9.1, 130, 0, .50, .30),
    ("b", BLOCKS, -5.5, -7.6, 155, 9, 1.18, .24), ("b", LUMP, -7.0, -8.6, 40, 0, .85, .34), ("b", LUMP, -4.30, -6.7, 250, 0, .34, .30),
    ("c", SLAB, 6.6, -8.8, 60, -9, .86, .45), ("c", BLOCKS, 5.0, -9.7, 215, 6, .48, .24), ("c", LUMP, 5.1, -7.7, 300, 0, .38, .30),
    ("d", SLAB, -5.8, -15.6, 110, 6, 1.20, .43), ("d", LUMP, -8.3, -16.6, 300, -6, 1.05, .34), ("d", BLOCKS, -4.0, -14.4, 200, 0, .62, .22),
    ("e", BLOCKS, 8.4, -15.8, 80, -6, 1.35, .25), ("e", SLAB, 6.0, -17.0, 20, 8, .80, .42), ("e", LUMP, 4.7, -15.9, 10, 0, .55, .34),
]
# the broken pieces: group, about where (x, z), how far they lie from there (x, z), how many
RUBBLE = [("", .15, -9.35, 1.7, .55, 9), ("", 1.5, -10.3, .6, .8, 3), ("b", -4.9, -6.6, 1.1, .35, 8), ("c", 5.6, -7.7, 1.2, .5, 9),
          ("d", -5.0, -13.9, 2.2, .5, 7), ("e", 6.6, -15.2, 2.2, .6, 7)]


def pieces() -> list[tuple]:
    """RUBBLE as rows like ROCKS': most of a hand's breadth, a few of half a metre, turned and tipped anyhow."""
    rng, out = np.random.default_rng(4), []
    for g, x, z, wide, deep, n in RUBBLE:
        for _ in range(n):
            size = float(np.clip(.085 * np.exp(.55 * rng.standard_normal()), .045, .24))
            out.append((g, (LUMP, BLOCKS)[int(rng.random() < .35)], x + wide * rng.uniform(-1, 1), z + deep * rng.uniform(-1, 1), rng.uniform(0, 360),
                        rng.uniform(-25, 25), size, rng.uniform(.2, .45)))
    return out


def scan(name: str) -> dict:
    """points (y up, foot at 0, middle at x = z = 0), faces, and the scan's own light and dark at each point, 1 in the mean."""
    folder = SCANS / name
    d = json.loads((folder / f"{name}.gltf").read_text())
    blob = (folder / d["buffers"][0]["uri"]).read_bytes()
    kind = {5121: "u1", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
    prim = d["meshes"][0]["primitives"][0]

    def read(i):
        a = d["accessors"][i]
        v = d["bufferViews"][a["bufferView"]]
        n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
        at = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        t = np.dtype(kind[a["componentType"]])
        step = v.get("byteStride") or n * t.itemsize
        raw = np.frombuffer(blob, "u1", count=step * (a["count"] - 1) + n * t.itemsize, offset=at)
        rows = np.lib.stride_tricks.as_strided(raw, (a["count"], n * t.itemsize), (step, 1))
        return np.ascontiguousarray(rows).view(t).reshape(a["count"], n)

    p, uv, f = read(prim["attributes"]["POSITION"]).astype(float), read(prim["attributes"]["TEXCOORD_0"]), read(prim["indices"]).reshape(-1, 3).astype(int)
    im = np.asarray(Image.open(next((folder / "textures").glob("*_diff_2k.jpg"))).convert("RGB"), float) / 255
    light = gaussian_filter(im ** 2.2 @ LUM, 1.2)
    h, w = light.shape
    tone = map_coordinates(light, [np.mod(uv[:, 1], 1) * (h - 1), np.mod(uv[:, 0], 1) * (w - 1)], order=1)
    # one point where the scan's map has a seam: else the wear and the smoothing would open it
    key = np.round(p / 1e-5).astype(np.int64)
    _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
    back = back.ravel()
    f = back[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    p = p[first]
    p -= [(p[:, 0].min() + p[:, 0].max()) / 2, p[:, 1].min(), (p[:, 2].min() + p[:, 2].max()) / 2]
    return {"p": p, "f": f, "tone": tone[first] / tone.mean()}


def normals(p, f):
    n = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    out = np.stack([np.bincount(f.ravel(), np.repeat(n[:, k], 3), len(p)) for k in range(3)], 1)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)


def open_to_light(p, n):
    """0..1: low in cracks and under ledges. How far the rock round about, at three sizes, stands out past each point along its normal."""
    out = np.zeros(len(p))
    for size, share in ((.05, .3), (.14, .35), (.40, .35)):
        cell = np.floor(p / (size / 2)).astype(np.int64)
        _, at, count = np.unique(cell, axis=0, return_inverse=True, return_counts=True)
        at = at.ravel()
        mean = np.stack([np.bincount(at, p[:, k]) for k in range(3)], 1) / count[:, None]
        tree = cKDTree(mean)
        far, near = tree.query(p, k=24, distance_upper_bound=size)
        ok = np.isfinite(far)
        q = np.where(ok[..., None], mean[np.minimum(near, len(mean) - 1)], 0).sum(1) / np.maximum(ok.sum(1), 1)[:, None]
        out += share * np.clip(((q - p) * n).sum(1) / (size * .22), -1, 1)
    return np.clip(.62 - .62 * out, 0, 1)


def coarser(p, f, tone, cell):
    """One point for all that lie in a cell: the scans have one every 7 mm, finer than the eye makes out from 6 m."""
    _, at, count = np.unique(np.floor(p / cell).astype(np.int64), axis=0, return_inverse=True, return_counts=True)
    at = at.ravel()
    mean = lambda v: np.bincount(at, v) / count                                              # noqa: E731
    f = at[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    _, first = np.unique(np.sort(f, 1), axis=0, return_index=True)
    return np.stack([mean(p[:, k]) for k in range(3)], 1), f[np.sort(first)], mean(tone)


def build(floor: float) -> tuple[list[dict], list[dict]]:
    """The rocks in the tank's axes (y up, z negative into the water): one mesh a group, and one box a rock."""
    held, group, boxes, rng = {}, {}, [], np.random.default_rng(9)
    for at_row, (g, name, x, z, turn, tilt, size, sunk) in enumerate([*ROCKS, *pieces()]):
        small = at_row >= len(ROCKS)
        if name not in held:
            held[name] = scan(name)
        s = held[name]
        p = s["p"] * size
        a, b = np.radians(turn), np.radians(tilt)
        p = p @ np.array([[1, 0, 0], [0, np.cos(b), np.sin(b)], [0, -np.sin(b), np.cos(b)]])
        p = p @ np.array([[np.cos(a), 0, -np.sin(a)], [0, 1, 0], [np.sin(a), 0, np.cos(a)]])
        p, faces, tone = coarser(p, s["f"], s["tone"], max(.004, .0011 * (1.5 - z)))
        p[:, 1] -= sunk * p[:, 1].max()
        low = np.clip(1 - p[:, 1] / FOOT, 0, 1) * (not small)      # worn back at the foot, more on some sides than on others
        side = np.arctan2(p[:, 2], p[:, 0])
        worn = WORN * low ** 1.5 * (.75 + .5 * np.sin(2 * side + x) + .35 * np.sin(5 * side + 2 * z))
        p[:, [0, 2]] *= (1 - np.clip(worn, 0, .4))[:, None]
        keep = p[:, 1] > -.12
        f = faces[keep[faces].any(1)]
        used = np.unique(f)
        at = np.full(len(p), -1)
        at[used] = np.arange(len(used))
        p, f, tone = p[used], at[f], tone[used]
        n = normals(p, f)
        if n[p[:, 1] > .5 * p[:, 1].max(), 1].mean() < 0:
            f, n = f[:, ::-1], -n
        o = open_to_light(p, n)
        o *= .45 + .55 * np.clip(p[:, 1] / .18, 0, 1)              # the dark under the overhang
        p = p + [x, floor, z]
        group.setdefault(g, []).append((p, f, n, np.stack([o, np.clip(tone / 2, 0, 1), np.clip((p[:, 1] - floor) / .5, 0, 1), np.full(len(p), rng.random())], 1)))    # and how much pale crust this rock has
        up = p[p[:, 1] > floor]
        if up[:, 1].max() - floor > .2:                            # what lies lower than that no animal comes near
            boxes.append({"group": g, "x": [up[:, 0].min(), up[:, 0].max()], "y": [floor, up[:, 1].max()], "z": [up[:, 2].min(), up[:, 2].max()]})
    out = []
    for g, parts in group.items():
        n0 = np.cumsum([0] + [len(q[0]) for q in parts])
        out.append({"name": g, "p": np.concatenate([q[0] for q in parts]), "f": np.concatenate([q[1] + k for q, k in zip(parts, n0)]),
                    "n": np.concatenate([q[2] for q in parts]), "c": np.concatenate([q[3] for q in parts])})
    return out, boxes


def drift(X, Z, groups, floor):
    """What the rocks do to the sand at the points X, Z: a bank against each foot, higher on one side, and a shallow scour round it. Metres to add."""
    from scipy.ndimage import binary_closing, binary_fill_holes, distance_transform_edt
    step = .06
    gx, gz = np.arange(-16, 16, step), np.arange(-26, 0, step)
    foot = np.zeros((len(gz), len(gx)), bool)
    for g in groups:
        p = g["p"][(g["p"][:, 1] > floor - .02) & (g["p"][:, 1] < floor + .12)]
        foot[np.clip(np.round((p[:, 2] - gz[0]) / step).astype(int), 0, len(gz) - 1), np.clip(np.round((p[:, 0] - gx[0]) / step).astype(int), 0, len(gx) - 1)] = True
    inside = binary_fill_holes(binary_closing(foot, iterations=3))
    far = distance_transform_edt(~inside) * step
    lee = gaussian_filter(inside.astype(float), 8)
    lee = np.clip(np.roll(lee, 7, 1) - np.roll(lee, -7, 1), -1, 1)
    add = gaussian_filter(np.where(inside, .09, .10 * np.exp(-far / .25) * (1 + 1.6 * lee) - .045 * np.exp(-((far - .60) / .30) ** 2)), 1.2)
    return map_coordinates(add, [(Z - gz[0]) / step, (X - gx[0]) / step], order=1, mode="constant")


if __name__ == "__main__":
    _, floor = T.panes()
    made, boxes = build(floor)
    for b in boxes:
        print(b["group"], {k: [round(float(x), 2) for x in v] for k, v in b.items() if k != "group"}, "top %.2f m over the sand" % (b["y"][1] - floor))
    print({g["name"]: len(g["f"]) for g in made})
    if len(sys.argv) > 1:                                          # from both windows: points, plainly lit from above, nearer over farther
        rows = []
        for w in T.standing().values() if len(sys.argv) > 2 else list(T.standing().values())[:2]:
            im = np.full((540, 960), .30)
            im[372:] = .75
            for g in sorted(made, key=lambda g: g["p"][:, 2].mean()):
                order = np.argsort(g["p"][:, 2])
                p, n, c = g["p"][order], g["n"][order], g["c"][order]
                t = w["eye"][2] / (w["eye"][2] - p[:, 2])
                x = ((w["eye"][0] + (p[:, 0] - w["eye"][0]) * t - w["mid"][0]) / w["width"] + .5) * 960
                y = (.5 - (w["eye"][1] + (p[:, 1] - w["eye"][1]) * t - w["mid"][1]) / (w["width"] * 9 / 16)) * 540
                ok = (x > 1) & (x < 958) & (y > 1) & (y < 538) & (p[:, 1] > floor)
                x, y, light = x[ok].astype(int), y[ok].astype(int), (.10 + .75 * np.clip(n[ok] @ np.array([.3, .92, .25]), 0, 1)) * c[ok, 0] * c[ok, 1] ** .5 * 1.4
                for dx in (0, 1):
                    for dy in (0, 1):
                        im[y + dy, x + dx] = light
            rows.append(im)
        Image.fromarray((np.clip(np.vstack(rows), 0, 1) ** .6 * 255).astype("u1")).save(sys.argv[1])
