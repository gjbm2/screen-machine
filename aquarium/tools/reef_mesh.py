"""The reef's framework as meshes: rock and sand in 3 m tiles, rubble sticks and coral recruits, and the distance grid.

    nice -n 19 taskset -c 14-19 ~/.venvs/sm-aquarium/bin/python -m aquarium.tools.reef_mesh [--quick] [--tiles=1,-1 ...]

Writes <workspace>/assets/framework/*.glb (world metres, so every tile sits at the origin), index.json, and surface.npz,
which layout.py plants on. Vertex colours, linear:
  rock   R turf, G coralline crust, B open to the light 1 .. deep 0, A dust of sand on ledges (what is left is dark film)
  sand   R ripple 0 trough .. 1 crest, G rubble and shell grit, B open 1 .. deep 0, A 1
  rubble and recruits   as corals: R sway 0, G pale growing edge or pink crust, B open 1 .. deep 0, A 1
"""
from __future__ import annotations

import argparse
import json
import math
import struct
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from scipy import ndimage

from aquarium.tools import noise as N
from aquarium.tools.common import assets, draft
from aquarium.tools.reef_shape import BAND, MARGIN, Rock, Sand, beside, load_spec, sun_dir, windows

TILE = 3.0
WORKERS = 4
Y0, Y1 = -1.55, 1.75
X_TILES, Z_TILES = range(-5, 5), range(-9, 0)
SOLID = 0.0625                                    # the grid everything downstream measures distance on
SOLID_LO, SOLID_HI = np.array([-14.5, -2.0, -26.5]), np.array([14.5, 3.25, 0.75])


def cell_size(ix: int, iz: int, quick: bool) -> float:
    """Finest where a window looks at it from near; coarse where none does. Each divides a tile, so that equal neighbours share their edge."""
    d = max(0.0, -(iz + 1) * TILE)
    g = np.stack(np.meshgrid(np.linspace(ix, ix + 1, 7), [0.0], np.linspace(iz, iz + 1, 7), indexing="ij"), -1).reshape(-1, 3) * TILE
    if not (beside(np.minimum(g, [99, 99, -0.05]), windows()) < MARGIN).any():
        c = 0.1
    else:
        c = 0.02 if d < 3 else 0.03 if d < 8 else 0.05 if d < 11 else 0.1
    return c * 2 if quick else c


# ---- implicit surfaces to triangles

def surface_nets(d: np.ndarray, lo: np.ndarray, cell: float) -> tuple[np.ndarray, np.ndarray]:
    """The zero surface of a sampled distance: one vertex per crossed cell, at the mean of its edge crossings."""
    inside = d < 0
    corners = sum(inside[i:d.shape[0] - 1 + i, j:d.shape[1] - 1 + j, k:d.shape[2] - 1 + k].astype(np.int8)
                  for i in (0, 1) for j in (0, 1) for k in (0, 1))
    cells = np.argwhere((corners > 0) & (corners < 8))
    index = np.full(np.array(d.shape) - 1, -1, np.int64)
    index[tuple(cells.T)] = np.arange(len(cells))
    total, count = np.zeros((len(cells), 3)), np.zeros(len(cells))
    for ax in range(3):
        o1, o2 = [a for a in range(3) if a != ax]
        for u in (0, 1):
            for v in (0, 1):
                a = cells.copy(); a[:, o1] += u; a[:, o2] += v
                b = a.copy(); b[:, ax] += 1
                da, db = d[tuple(a.T)], d[tuple(b.T)]
                hit = (da < 0) != (db < 0)
                t = np.where(hit, da / np.where(hit, da - db, 1), 0)
                pt = (a - cells).astype(float); pt[:, ax] += t
                total += pt * hit[:, None]; count += hit
    verts = lo + (cells + total / count[:, None]) * cell
    faces = []
    for ax in range(3):
        o1, o2 = (ax + 1) % 3, (ax + 2) % 3
        lo_s = [slice(None)] * 3; lo_s[ax] = slice(0, -1)
        hi_s = [slice(None)] * 3; hi_s[ax] = slice(1, None)
        e = np.argwhere(inside[tuple(lo_s)] != inside[tuple(hi_s)])
        ok = (e[:, o1] > 0) & (e[:, o2] > 0) & (e[:, o1] < d.shape[o1] - 1) & (e[:, o2] < d.shape[o2] - 1)
        e = e[ok]
        out = inside[tuple(e.T)]                              # solid below, open above: the face looks along +ax

        def at(u, v):
            c = e.copy(); c[:, o1] -= u; c[:, o2] -= v
            return index[tuple(c.T)]
        q = np.stack([at(1, 1), at(0, 1), at(0, 0), at(1, 0)], -1)
        q[~out] = q[~out][:, ::-1]
        faces += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    return verts, np.concatenate(faces)


def gradient_normals(d: np.ndarray, lo: np.ndarray, cell: float, v: np.ndarray) -> np.ndarray:
    at = ((v - lo) / cell).T
    g = np.stack([ndimage.map_coordinates(d, at + 0.6 * np.eye(3)[k][:, None], order=1)
                  - ndimage.map_coordinates(d, at - 0.6 * np.eye(3)[k][:, None], order=1) for k in range(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-9)


def compact(v, f, *attrs):
    used = np.unique(f)
    back = np.full(len(v), -1); back[used] = np.arange(len(used))
    return (v[used], back[f]) + tuple(a[used] for a in attrs)


# ---- glb

def write_glb(path: Path, v, f, n, rgba, name: str) -> None:
    """One mesh with normals, a plan-view UV in metres and linear vertex colours."""
    uv = np.stack([v[:, 0], -v[:, 2]], -1).astype("<f4")
    col = np.clip(np.rint(np.asarray(rgba) * 255), 0, 255).astype("u1")
    v, n, f = v.astype("<f4"), n.astype("<f4"), f.astype("<u4")
    blobs, views, acc = [], [], []
    for data, ctype, kind, target, extra in ((v, 5126, "VEC3", 34962, {"min": v.min(0).tolist(), "max": v.max(0).tolist()}),
                                             (n, 5126, "VEC3", 34962, {}), (uv, 5126, "VEC2", 34962, {}),
                                             (col, 5121, "VEC4", 34962, {"normalized": True}),
                                             (f.reshape(-1), 5125, "SCALAR", 34963, {})):
        b = data.tobytes()
        views.append({"buffer": 0, "byteOffset": sum(map(len, blobs)), "byteLength": len(b), "target": target})
        acc.append({"bufferView": len(views) - 1, "componentType": ctype, "count": len(data), "type": kind, **extra})
        blobs.append(b)
    body = b"".join(blobs)
    js = json.dumps({"asset": {"version": "2.0", "generator": "aquarium/tools/reef_mesh.py"}, "scene": 0, "scenes": [{"nodes": [0]}],
                     "nodes": [{"mesh": 0, "name": name}],
                     "materials": [{"name": name.split("_")[0], "pbrMetallicRoughness": {"metallicFactor": 0, "roughnessFactor": 1}}],
                     "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "TEXCOORD_0": 2, "COLOR_0": 3},
                                                               "indices": 4, "material": 0}]}],
                     "accessors": acc, "bufferViews": views, "buffers": [{"byteLength": len(body)}]}).encode()
    js += b" " * (-len(js) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(body)) + struct.pack("<I4s", len(js), b"JSON") + js
                     + struct.pack("<I4s", len(body), b"BIN\0") + body)


# ---- the rock

_rock: Rock | None = None


def rock_tile(job):
    """One tile's surface, and what of the coarse grid it fills."""
    ix, iz, cell, overlap = job
    x0, z0 = ix * TILE, iz * TILE
    pad = 2
    n = [round(TILE / cell) + 2 * pad + 1, round((Y1 - Y0) / cell) + 1, round(TILE / cell) + 2 * pad + 1]
    lo = np.array([x0 - pad * cell, Y0, z0 - pad * cell])
    ax = [lo[k] + cell * np.arange(n[k]) for k in range(3)]
    p = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    d = np.empty(len(p), np.float32)
    for a in range(0, len(p), 1_500_000):
        d[a:a + 1_500_000] = _rock.field(p[a:a + 1_500_000])
    d = d.reshape(n)
    solid = d < 0
    lab, k = ndimage.label(solid)                             # crumbs the holes cut loose
    if k > 1:
        rim = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, :, 0].ravel(), lab[:, :, -1].ravel()]))
        big = np.flatnonzero(np.bincount(lab.ravel()) * cell ** 3 > 0.004)          # a boulder on the sand stands by itself
        crumb = solid & ~np.isin(lab, np.concatenate([rim, big]))
        d[crumb] = 0.5 * cell
    v, f = surface_nets(d, lo, cell)
    if not len(f):
        return ix, iz, None
    normal = gradient_normals(d, lo, cell, v)
    c = v[f].mean(1)
    # Equal cells meet exactly; next to a tile of another size, one cell more covers the crack.
    f = f[(c[:, 0] >= x0 - overlap) & (c[:, 0] < x0 + TILE + overlap) & (c[:, 2] >= z0 - overlap) & (c[:, 2] < z0 + TILE + overlap)]
    return (ix, iz, compact(v, f, normal)) if len(f) else (ix, iz, None)


def solid_part(part: tuple[slice, slice]) -> np.ndarray:
    """The rock's field on a stretch of the grid, x and z."""
    n = np.round((SOLID_HI - SOLID_LO) / SOLID).astype(int) + 1
    ax = [SOLID_LO[k] + SOLID * np.arange(n[k]) for k in range(3)]
    p = np.stack(np.meshgrid(ax[0][part[0]], ax[1], ax[2][part[1]], indexing="ij"), -1)
    return _rock.field(p.reshape(-1, 3), fine=False).reshape(p.shape[:3]).astype(np.float32)


def solid_grid(pool) -> np.ndarray:
    n = round((SOLID_HI[0] - SOLID_LO[0]) / SOLID) + 1
    return np.concatenate(pool.map(solid_part, [(slice(i, i + 16), slice(None)) for i in range(0, n, 16)], chunksize=1))


def solid_again(pool, old: np.ndarray, tiles: set) -> np.ndarray:
    """The grid of an earlier run (only its signs count) with the field worked out again in these tiles."""
    def reach(i, k):
        lo = int((i * TILE - SOLID_LO[k]) / SOLID)
        return slice(max(lo - 1, 0), lo + round(TILE / SOLID) + 3)
    parts = [(reach(ix, 0), reach(iz, 2)) for ix, iz in tiles]
    out = np.where(old > 0, 1, -1).astype(np.float32)
    for (x, z), got in zip(parts, pool.map(solid_part, parts, chunksize=1)):
        out[x, :, z] = got
    return out


class Distance:
    """Metres to the nearest rock, negative inside, from the coarse grid."""

    def __init__(self, d: np.ndarray):
        self.d = d

    @classmethod
    def of(cls, field: np.ndarray) -> "Distance":
        out = ndimage.distance_transform_edt(field > 0, sampling=SOLID) - SOLID / 2
        inn = ndimage.distance_transform_edt(field <= 0, sampling=SOLID) - SOLID / 2
        return cls(np.where(field > 0, out, -inn).astype(np.float32))

    def __call__(self, p):
        return ndimage.map_coordinates(self.d, ((p - SOLID_LO) / SOLID).T, order=1, mode="nearest")


def openness(dist: Distance, p, n) -> np.ndarray:
    """1 in the open, towards 0 in a crevice: how much room there is above the surface, at growing distances."""
    shut = np.zeros(len(p))
    for h, w in ((0.10, 0.30), (0.22, 0.28), (0.45, 0.24), (0.9, 0.18)):
        shut += w * np.clip(1 - dist(p + h * n) / h, 0, 1.3)
    return np.clip(1 - 1.25 * shut, 0, 1)


def sunlit(dist: Distance, p, n, sun) -> np.ndarray:
    lit = np.ones(len(p))
    t = 0.10
    while t < 4.0:
        lit = np.minimum(lit, np.clip(dist(p + 0.06 * n + t * sun) / (0.10 * t + 0.03) + 0.4, 0, 1))
        t *= 1.35
    return lit


# ---- small pieces

def implicit(fn, lo, hi, cell):
    lo, hi = np.array(lo, float) - 2 * cell, np.array(hi, float) + 2 * cell
    n = np.ceil((hi - lo) / cell).astype(int) + 1
    p = np.stack(np.meshgrid(*[lo[k] + cell * np.arange(n[k]) for k in range(3)], indexing="ij"), -1)
    d = fn(p)
    v, f = surface_nets(d, lo, cell)
    return v, f, gradient_normals(d, lo, cell, v)


def capsule(p, a, b, ra, rb):
    ab = b - a
    t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * ab, axis=-1) - (ra + t * (rb - ra))


def rubble_piece(i: int):
    """A broken staghorn stick, or a lump of one, about 8 cm long and lying down."""
    rng = np.random.default_rng(900 + i)
    L = rng.uniform(0.05, 0.10)
    r = rng.uniform(0.007, 0.012) if i < 6 else rng.uniform(0.016, 0.026)
    if i >= 6:
        L *= 0.45
    bones = [(np.array([-L / 2, 0, 0]), np.array([L / 2, rng.uniform(-.1, .1) * L, rng.uniform(-.2, .2) * L]), r, r * rng.uniform(.6, .95))]
    for _ in range(rng.integers(0, 4) if i < 6 else 1):
        a = bones[0][0] + (bones[0][1] - bones[0][0]) * rng.uniform(0.2, 0.9)
        dirn = rng.normal(size=3) * [0.6, 0.5, 1]
        bones.append((a, a + dirn / np.linalg.norm(dirn) * rng.uniform(0.2, 0.5) * L, r * 0.8, r * 0.55))

    def fn(p):
        d = np.minimum.reduce([capsule(p, *b) for b in bones])
        return d + 0.0035 * N.perlin(p / 0.009, 5 + i) + 0.0016 * N.perlin(p / 0.0035, 6 + i)
    v, f, n = implicit(fn, [-L * .8, -.05, -L * .7], [L * .8, .05, L * .7], 0.0025)
    v[:, 1] -= np.quantile(v[:, 1], 0.25)
    pink = N.smoothstep(0.05, 0.3, N.perlin(v / 0.03, 40 + i))
    return v, f, n, np.stack([0 * pink, pink, 0.55 + 0.45 * np.clip(n[:, 1] * 0.5 + 0.5, 0, 1), 0 * pink + 1], -1)


def recruit_piece(i: int):
    """A coral a year or three old, about 3 cm across: a button, a cup, or a few first fingers."""
    rng = np.random.default_rng(700 + i)
    kind = i % 3
    fingers = [(rng.uniform(-1, 1, 2) * 0.008, rng.uniform(-1, 1, 2) * 0.016, rng.uniform(0.010, 0.022)) for _ in range(7)]

    def fn(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        rad = np.hypot(x, z) * (1 + 0.25 * N.perlin(p * [40, 0, 40], 3 + i))
        if kind == 0:
            d = np.hypot(rad, y * 1.7) - 0.016
        elif kind == 1:
            d = np.maximum(np.abs(y - 0.004 - 0.35 * rad) - 0.0026, rad - 0.017)
        else:
            d = np.minimum.reduce([capsule(p, np.array([a[0], 0, a[1]]), np.array([b[0], h, b[1]]), 0.0045, 0.0028) for a, b, h in fingers])
        return d + 0.0010 * N.perlin(p / 0.0032, 8 + i)
    v, f, n = implicit(fn, [-.024, -.006, -.024], [.024, .028, .024], 0.0013)
    edge = N.smoothstep(0.010, 0.018, np.hypot(v[:, 0], v[:, 2])) if kind < 2 else N.smoothstep(0.008, 0.02, v[:, 1])
    return v, f, n, np.stack([0 * edge, edge, 0.5 + 0.5 * np.clip(v[:, 1] / 0.012, 0, 1), 0 * edge + 1], -1)


def main() -> None:
    global _rock
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="cells twice as big: seconds, for composing")
    ap.add_argument("--tiles", action="append", help="only these, as 'x,z' in 3 m steps (-2,-1 is x -6 .. -3, z -3 .. 0), after a change that stays inside them: "
                                               "the rest is kept from the last run")
    a = ap.parse_args()
    only = {tuple(int(v) for v in t.split(",")) for t in a.tiles or []}
    t0 = time.time()
    out = assets() / draft("framework")
    out.mkdir(parents=True, exist_ok=True)
    spec = load_spec()
    sun = sun_dir(spec)
    _rock = Rock(spec)
    with Pool(WORKERS) as pool:                                # the masses first: every process takes them along when it splits off
        _rock._grid = np.concatenate(pool.map(_rock.masses, range(0, _rock.size()[0], 8), chunksize=1))
    with Pool(WORKERS) as pool:
        if only:
            with np.load(out / "surface.npz") as z:
                before, grid = z["plant"], z["distance"]
            dist = Distance.of(solid_again(pool, grid, only))
        else:
            dist = Distance.of(solid_grid(pool))
    print(f"grid {time.time() - t0:.0f}s", flush=True)
    index, plant = {}, []
    if only:
        at = np.stack([np.floor(before[:, 0] / TILE), np.floor(before[:, 2] / TILE)], -1).astype(int)
        plant = [before[~np.array([tuple(t) in only for t in at])]]
        index = {k: e for k, e in json.loads((out / "index.json").read_text()).items()
                 if k not in {f"{kind}_{ix + 5}_{-iz - 1}" for ix, iz in only for kind in ("rock", "sand")}}

    jobs = []
    for iz in reversed(Z_TILES):
        for ix in X_TILES:
            if only and (ix, iz) not in only:
                continue
            c = cell_size(ix, iz, a.quick)
            same = all(cell_size(ix + dx, iz + dz, a.quick) == c for dx in (-1, 0, 1) for dz in (-1, 0, 1) if iz + dz < 0)
            jobs.append((ix, iz, c, 0.0 if same else c))
    sand = Sand(spec, dist)
    with Pool(WORKERS) as pool:
        for ix, iz, got in pool.imap(rock_tile, jobs, chunksize=1):
            if got is None:
                continue
            v, f, n = got
            top = sand.height(v[:, 0], v[:, 2])[0]
            f = f[(v[f, 1] > top[f] - 0.12).any(1)]             # under the sand
            if not len(f):
                continue
            v, f, n, top = compact(v, f, n, top)
            ao, lit = openness(dist, v, n), sunlit(dist, v, n, sun)
            up = n[:, 1]
            patch = N.fbm(v / 0.35, 3, 91)
            bright = lit * np.clip(n @ sun + 0.25, 0, 1)
            turf = N.smoothstep(0.15, 0.6, bright * 0.8 + 0.35 * up + 0.8 * patch) * (0.4 + 0.6 * ao)
            crust = (1 - turf) * N.smoothstep(-0.12, 0.12, N.fbm(v / 0.22, 3, 92) + 0.25 * (0.5 - up)) * N.smoothstep(0.1, 0.4, ao)
            dust = N.smoothstep(0.75, 0.95, up) * N.smoothstep(0.0, 0.35, N.fbm(v / 0.3, 2, 93)) + 0.9 * (1 - N.smoothstep(0.0, 0.07, v[:, 1] - top))
            name = f"rock_{ix + 5}_{-iz - 1}"
            write_glb(out / f"{name}.glb", v, f, n, np.stack([turf, crust, ao, np.clip(dust, 0, 1)], -1), name)
            index[name] = {"file": f"{out.name}/{name}.glb", "role": "rock", "faces": len(f)}
            tri = v[f]
            cr = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            fn = n[f].mean(1)
            plant.append(np.column_stack([tri.mean(1), fn / np.linalg.norm(fn, axis=1, keepdims=True), np.linalg.norm(cr, axis=1) / 2,
                                          lit[f].mean(1) * np.clip(fn @ sun, 0, 1), ao[f].mean(1), (v[:, 1] - top)[f].mean(1)]).astype(np.float32))
    print(f"rock {time.time() - t0:.0f}s, {sum(i['faces'] for i in index.values()):,} faces in {len(index)} tiles", flush=True)

    for iz in Z_TILES:
        for ix in X_TILES:
            if only and (ix, iz) not in only:
                continue
            c = min(cell_size(ix, iz, a.quick), 0.06)
            k = round(TILE / c)
            g = np.linspace(0, TILE, k + 1)
            X, Z = np.meshgrid(ix * TILE + g, iz * TILE + g + (0.6 * g / TILE if iz == -1 else 0), indexing="ij")
            h, gap, ripple = sand.height(X.ravel(), Z.ravel())
            v = np.stack([X.ravel(), h, Z.ravel()], -1)
            q = np.arange((k + 1) ** 2).reshape(k + 1, k + 1)
            A, B, C_, D = q[:-1, :-1].ravel(), q[1:, :-1].ravel(), q[1:, 1:].ravel(), q[:-1, 1:].ravel()
            f = np.concatenate([np.stack([A, D, C_], -1), np.stack([A, C_, B], -1)])
            f = f[(dist(v)[f] > -0.18).any(1)]
            if not len(f):
                continue
            H = h.reshape(k + 1, k + 1)
            gx, gz = np.gradient(H, X[:, 0], axis=0), np.gradient(H, Z[0], axis=1)
            n = np.stack([-gx.ravel(), np.ones(len(v)), -gz.ravel()], -1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            grit = np.clip(np.exp(-gap / 0.35) + 0.35 * N.smoothstep(0.1, 0.4, N.fbm(v / 0.5, 2, 95)), 0, 1)
            rgba = np.stack([ripple, grit, openness(dist, v, n), np.ones(len(v))], -1)
            v, f, n, rgba = compact(v, f, n, rgba)
            name = f"sand_{ix + 5}_{-iz - 1}"
            write_glb(out / f"{name}.glb", v, f, n, rgba, name)
            index[name] = {"file": f"{out.name}/{name}.glb", "role": "sand", "faces": len(f)}
    # One wide plate under everything: the sand goes on past the haze, and light never leaks up from below.
    s, y = 60.0, spec["sand"]["y"] - 0.35
    v = np.array([[-s, y, 5], [s, y, 5], [s, y, -2 * s], [-s, y, -2 * s]], float)
    write_glb(out / "sand_outer.glb", v, np.array([[0, 1, 2], [0, 2, 3]]), np.tile([0., 1, 0], (4, 1)), np.tile([0.5, 0.2, 1, 1], (4, 1)), "sand_outer")
    index["sand_outer"] = {"file": f"{out.name}/sand_outer.glb", "role": "sand", "faces": 2}

    for kind, make, count in (("rubble", rubble_piece, 9), ("recruit", recruit_piece, 6)):
        for i in range(count):
            v, f, n, rgba = make(i)
            name = f"{'stick' if kind == 'rubble' else kind}_{i + 1}"      # the scans have a rubble_1 too, and Unreal goes by the name
            write_glb(out / f"{name}.glb", v, f, n, rgba, name)
            index[name] = {"file": f"{out.name}/{name}.glb", "role": kind, "faces": len(f),
                           "radius_m": round(float(np.hypot(v[:, 0], v[:, 2]).max()), 4), "height_m": round(float(v[:, 1].max()), 4)}
    for old in out.glob("*.glb"):                             # tiles an earlier shape had and this one has not
        if old.stem not in index:
            old.unlink()
    (out / "index.json").write_text(json.dumps(index, indent=1))
    np.savez(out / "surface.npz", plant=np.concatenate(plant), distance=dist.d)
    print(f"done {time.time() - t0:.0f}s, {sum(i['faces'] for i in index.values()):,} faces", flush=True)


if __name__ == "__main__":
    main()
